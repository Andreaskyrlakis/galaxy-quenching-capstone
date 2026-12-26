"""Galaxy game: render the films, stills and 3D extracts of the game galaxies (TNG JupyterLab only).

For each galaxy of data/game/game_galaxies.csv, the SubLink main branch is followed from
snapshot 72 to 84. At every snapshot the gas and stars of the galaxy's group are read,
centred on the galaxy and turned so that the disc is seen face-on (stellar angular momentum
at snapshot 78, kept fixed for the whole film). Then:

  * renders: a wide gas view (projected gas density, 1280 x 720) and a small stars view
    (stellar light in three bands, 320 x 320), one pair for every frame of the film, with
    fixed colour ranges for all galaxies (a gas-poor galaxy really looks empty);
  * films: past.mp4 (72 -> 78) and future.mp4 (78 -> 84), 30 frames per second. The camera
    orbits slowly; between two real snapshots the frames blend from one render to the next
    (particles are never interpolated). Live labels: time, log M*, SFR, scale bar;
  * stills: face-on and edge-on maps at every snapshot (float maps and PNG), for the report;
  * 3D extracts: all particles in view at 78 and 84, and a thinned copy (about 30,000
    particles) at every snapshot for the three.js view;
  * quantities.csv: catalogue values per snapshot plus the black-hole energy, read from the
    black-hole particles at every snapshot.

Stellar light: mini snapshots (73-77, 79-83) carry no photometry, so the g, r, i light of a
star particle comes from a table of light per initial mass against age and metallicity,
built from the photometry of the full snapshot 78 (the TNG values themselves).

Usage, from the repository root inside the TNG JupyterLab:
    python -m src.tng_game_render --calibrate              # colour ranges from stills at 78
    python -m src.tng_game_render --pilot                  # one galaxy, everything
    nohup python -m src.tng_game_render --full --worker 0 --workers 2 > game_render_0.log 2>&1 &
    python -m src.tng_game_render --compose                # films again from the saved renders
    python -m src.tng_game_render --pack                   # zips of the finished galaxies for the PC
Each galaxy is saved as soon as it is done (DONE marker), so a stopped run resumes.
"""
import argparse
import json
import os
import subprocess
import time
from pathlib import Path

import numpy as np

from src.config import load_config, repo_path
from src.tng_extraction import lab_paths, load_rownum
from src.tng_history import _check_row, main_branch_rows
from src.tng_lab04 import forward_path

# Block map of this file. It is long, so some kinds of block come back, in the order the code needs them;
# the number always keeps its meaning (1 data, 2 processing, 3 rendering, 4 writing, 5 running):
#   0. SETTINGS                    snapshots, image sizes, kernels, colour ranges, timeline, fields to read
#   2. DATA PROCESSING             Clock, blend_weight(), schedule(), camera_angle(): cosmic time and the film's frames
#   3. RENDERING                   splat(), projected_cubic_spline(), splat_spline(), view(), gas_surface_density(),
#                                  star_maps(), gas_to_uint8(), stars_to_rgb(): particles -> images
#   1. DATA                        light_table(), stellar_light(), open_tree(), branch(), face_on_rotation(),
#                                  periodic(), read_snapshot(): the light of stars and the particles of one galaxy
#   3. RENDERING (continued)       save_png(), thin(), views_of(), nice_bar(), render_galaxy(): stills, extracts
#                                  and frame renders of one galaxy
#   3. RENDERING (continued)       magma_lut(), sharp_gas_lut(), compose_films(): the films with their labels
#   3. RENDERING (continued)       recompose(), thin_with_sizes(), timeline(): later jobs (films again, 3D clouds)
#   2. DATA PROCESSING (continued) host_distance(), star_forming_gas(): extra facts at every snapshot
#   4. WRITING THE FILES           pack(): zips of the finished galaxies for the PC
#   5. RUNNING THE SCRIPT          galaxies(), run(), main(): the list of galaxies and the command-line modes

# =====================================================================
# 0. SETTINGS
# =====================================================================
# Every fixed choice of the films: the snapshots, the image sizes, how wide each particle
# is spread, the colour ranges (the same for all galaxies), the timeline and the fields read.
FIRST, DECISION, LAST = 72, 78, 84  # the film runs from 72 to 84; the bet is at 78
FPS = 30  # frames per second
GAS_SHAPE = (1080, 1920)                # rows, columns of the wide gas view (16:9, full HD)
STAR_SHAPE = (480, 480)                 # the stars inset
STILL_SHAPE = (1080, 1080)  # square stills for the report
RENDER_DIR = "game_render_hd"           # the first run (1280 x 720, softer kernels) stays in game_render/
GAS_KERNEL = 0.65                       # Gaussian width = 0.65 x the cell radius (sharper than the first run's 1.0)
STAR_KERNEL = 0.4                       # Gaussian width = 0.4 x the adaptive stellar smoothing length StellarHsml

# Sharpness preview (environment variable GAME_STYLE=sharp), for a few galaxies only: framing from the galaxy's
# size, SPH cubic-spline kernels at the true cell size, and the stellar light as the main view with the gas
# as a soft glow. Everything is written to its own folder, so the main run is untouched.
SHARP = os.environ.get("GAME_STYLE", "film") == "sharp"
SPLINE_SUPPORT_GAS = 2.5                # support radius = 2.5 x the cell radius
SPLINE_SUPPORT_STARS = 0.6              # support radius = 0.6 x StellarHsml
if SHARP:
    RENDER_DIR = "game_render_sharp"
    STAR_SHAPE = GAS_SHAPE                  # the stars are the main view, same frame as the gas
GAS_STORE = (3.0, 9.5)                  # log10 gas surface density [Msun/kpc^2] stored as 0..255
GAS_SHOW = (5.6, 8.8)                   # range shown in the films (black -> white of the colour map)
STAR_I0 = 3.0e6                         # stellar light scale [Lsun/kpc^2 in r]: asinh softening
STAR_IMAX = 3.0e9                       # light that saturates to white
PAST_FRAMES, FUTURE_FRAMES = 40, 48     # frames per interval between two snapshots
HOLD_START, HOLD_78, HOLD_84 = 15, 20, 30  # frames held still at the start, at 78 and at the end
BLEND_START = 0.25                      # first quarter of each interval shows the real snapshot only
# GAME_BLEND=linear: the blend runs at a steady pace over the whole interval (no pause on each snapshot, no
# ease-in-out), so a galaxy that changes a lot between snapshots flows instead of pulsing. Used for the
# showcase galaxies; the missing renders are added and the films rebuilt with: --full --ids ... after removing DONE.
LINEAR_BLEND = os.environ.get("GAME_BLEND", "smooth") == "linear"
N_THIN = 15000                          # particles of each kind in the thinned 3D extracts
SUN_ABS_MAG = {"g": 5.11, "r": 4.65, "i": 4.53}  # absolute magnitude of the Sun in each band
BAND_INDEX = {"g": 4, "r": 5, "i": 6}   # U, B, V, K, g, r, i, z in GFM_StellarPhotometrics
# the fields read for gas, stars, black holes, and from the merger tree
GAS_FIELDS = ["Coordinates", "Masses", "Density", "StarFormationRate"]
STAR_FIELDS = ["Coordinates", "Masses", "GFM_InitialMass", "GFM_Metallicity", "GFM_StellarFormationTime",
               "StellarHsml"]
BH_FIELDS = ["BH_Mass", "BH_Mdot", "BH_CumEgyInjection_RM", "BH_CumEgyInjection_QM",
             "BH_CumMassGrowth_RM", "BH_CumMassGrowth_QM"]
TREE_FIELDS = ["SubhaloID", "DescendantID", "FirstProgenitorID", "NextProgenitorID", "SnapNum", "SubfindID",
               "SubhaloGrNr", "SubhaloPos", "SubhaloHalfmassRadType", "SubhaloMassType", "SubhaloSFR",
               "SubhaloSFRinRad", "SubhaloBHMass", "SubhaloBHMdot", "Group_M_Crit200", "FirstSubhaloInFOFGroupID"]


# =====================================================================
# 2. DATA PROCESSING: cosmic time and the film's frames
# =====================================================================
# I convert scale factors into ages and lookback times, and I list every frame of the two
# films: which two snapshots it sits between, and how far (u) and how blended (w) it is.
class Clock:
    """Cosmic time and lookback time (Gyr) from the scale factor, for the simulation's cosmology."""

    def __init__(self, header):
        from astropy.cosmology import FlatLambdaCDM
        self.h = header["HubbleParam"]
        # (the "if False" branch is never used: the plain FlatLambdaCDM below is built)
        self.cosmo = FlatLambdaCDM(H0=100 * self.h, Om0=header["Omega0"], Tcb0=0) if False else \
            FlatLambdaCDM(H0=100 * self.h, Om0=header["Omega0"])
        grid_a = np.linspace(0.005, 1.0, 4000)  # a table of scale factors, to interpolate the age quickly
        self.grid_a = grid_a
        self.grid_t = self.cosmo.age(1 / grid_a - 1).value  # age of the universe at each scale factor (Gyr)
        self.now = float(self.cosmo.age(0).value)  # age today

    def age(self, a):
        """Age of the universe (Gyr) at scale factor a."""
        return np.interp(a, self.grid_a, self.grid_t)

    def lookback(self, a):
        """Time before today (Gyr) at scale factor a."""
        return self.now - self.age(a)


def blend_weight(u):
    """0 during the first quarter of an interval (real snapshot only), then a smooth step to 1."""
    if LINEAR_BLEND:
        return float(u)
    x = np.clip((u - BLEND_START) / (1 - BLEND_START), 0, 1)
    return x * x * (3 - 2 * x)  # smooth step


def schedule():
    """The frames of both clips: (clip, snapshot a, snapshot b, u, w). Frame number = position in the list."""
    frames = [("past", FIRST, FIRST, 0.0, 0.0)] * HOLD_START  # the first snapshot held still
    for s in range(FIRST, DECISION):
        # PAST_FRAMES frames between each pair of snapshots
        frames += [("past", s, s + 1, i / PAST_FRAMES, blend_weight(i / PAST_FRAMES)) for i in range(PAST_FRAMES)]
    frames += [("past", DECISION, DECISION, 0.0, 0.0)] * HOLD_78  # the bet at 78 held still
    for s in range(DECISION, LAST):
        frames += [("future", s, s + 1, i / FUTURE_FRAMES, blend_weight(i / FUTURE_FRAMES))
                   for i in range(FUTURE_FRAMES)]
    frames += [("future", LAST, LAST, 0.0, 0.0)] * HOLD_84  # the end at 84 held still
    return frames


def camera_angle(frame, n_frames):
    """One slow turn about the disc's x axis over the whole film: face-on, edge-on, face-on from below..."""
    return 2 * np.pi * frame / n_frames


# =====================================================================
# 3. RENDERING: particles -> images
# =====================================================================
# I spread each particle on a pixel grid (a Gaussian, or the SPH cubic spline), turn the
# sums into surface densities, and map them to 8-bit gas levels and star colours.
def splat(x, y, sigma, weights, extent, shape, max_down=16):
    """Project particles onto a grid with Gaussian kernels of per-particle width.

    x, y, sigma in kpc; extent = (width, height) of the view centred on 0; weights: (k, N).
    Particles are grouped by kernel width; wide kernels are deposited on a coarser grid,
    blurred, then enlarged, which keeps the cost low. Returns (k, rows, cols) sums per pixel.
    """
    rows, cols = shape
    width, height = extent
    px = width / cols  # kpc per pixel
    k = len(weights)
    out = np.zeros((k, rows, cols))
    if len(x) == 0:
        return out
    from scipy.ndimage import gaussian_filter, zoom
    s = sigma / px  # kernel width in pixels
    edges = [0, 0.6, 1.2, 2.4, 4.8, 9.6, 19.2, 38.4, 76.8, np.inf]  # groups of widths, each twice the last
    for lo, hi in zip(edges[:-1], edges[1:]):
        sel = (s >= lo) & (s < hi)
        if not sel.any():
            continue
        rep = float(np.median(s[sel]))  # a typical width for the group
        # wide kernels: a grid d times coarser, so the blur stays small and fast
        d = 1
        while rep / d > 2.4 and d < max_down and rows % (2 * d) == 0 and cols % (2 * d) == 0:
            d *= 2
        r, c = rows // d, cols // d
        ix = np.clip(((x[sel] + width / 2) / (width / c)).astype(np.int64), 0, c - 1)
        iy = np.clip(((y[sel] + height / 2) / (height / r)).astype(np.int64), 0, r - 1)
        idx = iy * c + ix  # one flat pixel index per particle
        for j in range(k):
            # sum of the weights in each pixel
            grid = np.bincount(idx, weights=weights[j][sel], minlength=r * c).reshape(r, c)
            if rep / d > 0.3:  # blur only when wider than 0.3 px
                grid = gaussian_filter(grid, rep / d, mode="constant", truncate=3.0)
            if d > 1:
                # back to the full grid; dividing by d*d keeps the total the same
                grid = zoom(grid, d, order=1, grid_mode=True, mode="nearest") / (d * d)
            out[j] += grid
    return out


def projected_cubic_spline(n=256):
    """2D kernel of the 3D cubic spline (support 1) projected along the line of sight: table over R in [0, 1]."""
    R = np.linspace(0, 1, n)
    z = np.linspace(0, 1, 400)
    r = np.sqrt(R[:, None] ** 2 + z[None, :] ** 2)  # 3D distance for each point along the line of sight
    # the cubic spline kernel (support 1)
    w = np.where(r < 0.5, 1 - 6 * r ** 2 + 6 * r ** 3, np.where(r < 1, 2 * (1 - r) ** 3, 0.0))
    # I integrate along the line of sight (x2 for both sides); np.trapezoid, or np.trapz on old numpy
    return R, 2 * getattr(np, "trapezoid", getattr(np, "trapz", None))(w, z, axis=1)


def splat_spline(x, y, support, weights, extent, shape):
    """Like splat, but each particle is spread by the projected cubic spline of its support radius (kpc)."""
    from scipy.ndimage import zoom
    from scipy.signal import fftconvolve
    rows, cols = shape
    width, height = extent
    out = np.zeros((len(weights), rows, cols))
    if len(x) == 0:
        return out
    R, F = projected_cubic_spline()
    s = support / (width / cols)  # support in pixels
    edges = [0, 1, 2, 4, 8, 16, 32, 64, 128, np.inf]
    for lo, hi in zip(edges[:-1], edges[1:]):
        sel = (s >= lo) & (s < hi)
        if not sel.any():
            continue
        rep_ = float(np.median(s[sel]))
        # large kernels: a grid d times coarser
        d = 1
        while rep_ / d > 8 and rows % (2 * d) == 0 and cols % (2 * d) == 0:
            d *= 2
        r_, c_ = rows // d, cols // d
        ix = np.clip(((x[sel] + width / 2) / (width / c_)).astype(np.int64), 0, c_ - 1)
        iy = np.clip(((y[sel] + height / 2) / (height / r_)).astype(np.int64), 0, r_ - 1)
        idx = iy * c_ + ix
        h, kernel = rep_ / d, None
        # the kernel as a small image, normalised to 1
        if h >= 1:
            n = int(np.ceil(h))
            gx, gy = np.meshgrid(np.arange(-n, n + 1), np.arange(-n, n + 1))
            kernel = np.interp(np.sqrt(gx ** 2 + gy ** 2) / h, R, F, right=0.0)
            kernel /= kernel.sum()
        for j in range(len(weights)):
            # sum of the weights in each pixel
            grid = np.bincount(idx, weights=weights[j][sel], minlength=r_ * c_).reshape(r_, c_)
            if kernel is not None:
                grid = fftconvolve(grid, kernel, mode="same")  # spread with the kernel
            if d > 1:
                # back to the full grid, keeping the total
                grid = zoom(grid, d, order=1, grid_mode=True, mode="nearest") / (d * d)
            out[j] += grid
    return out


def view(points, angle, extent, depth):
    """Rotate disc-frame positions about the x axis by `angle` and keep what falls inside the view box."""
    c, s = np.cos(angle), np.sin(angle)
    x = points[:, 0]
    # rotation about the x axis
    y = points[:, 1] * c - points[:, 2] * s
    z = points[:, 1] * s + points[:, 2] * c
    # inside the frame, and within depth/2 along the line of sight
    keep = (np.abs(x) < extent[0] / 2) & (np.abs(y) < extent[1] / 2) & (np.abs(z) < depth / 2)
    return x[keep], y[keep], keep


def gas_surface_density(gas, angle, extent, shape):
    """Gas surface density map (Msun/kpc^2) seen at this camera angle."""
    x, y, keep = view(gas["pos"], angle, extent, extent[0])
    if SHARP:
        # sharp style: spline kernels at the true cell size
        sums = splat_spline(x, y, gas["sigma"][keep] * SPLINE_SUPPORT_GAS / GAS_KERNEL, [gas["mass"][keep]], extent, shape)[0]
    else:
        sums = splat(x, y, gas["sigma"][keep], [gas["mass"][keep]], extent, shape)[0]
    pixel_area = (extent[0] / shape[1]) * (extent[1] / shape[0])  # area of one pixel, in kpc^2
    return np.flipud(sums / pixel_area)                                 # Msun / kpc^2, +y up


def star_maps(stars, angle, extent, shape):
    """Surface brightness in g, r, i [Lsun/kpc^2] and stellar surface density [Msun/kpc^2]."""
    x, y, keep = view(stars["pos"], angle, extent, extent[0])
    w = [stars["L_g"][keep], stars["L_r"][keep], stars["L_i"][keep], stars["mass"][keep]]
    if SHARP:
        sums = splat_spline(x, y, stars["sigma"][keep] * SPLINE_SUPPORT_STARS / STAR_KERNEL, w, extent, shape)
    else:
        sums = splat(x, y, stars["sigma"][keep], w, extent, shape)
    pixel_area = (extent[0] / shape[1]) * (extent[1] / shape[0])
    return np.flip(sums / pixel_area, axis=1)  # per kpc^2, +y up


def gas_to_uint8(sigma_gas):
    """Log gas surface density -> 0..255 over the fixed range GAS_STORE (the same for all galaxies)."""
    lo, hi = GAS_STORE
    # position in the stored range; the floor avoids log10(0)
    v = (np.log10(np.maximum(sigma_gas, 10 ** (lo - 1))) - lo) / (hi - lo)
    return np.round(np.clip(v, 0, 1) * 255).astype(np.uint8)


def stars_to_rgb(maps):
    """g, r, i light -> RGB (i red, r green, g blue) with an asinh stretch fixed for all galaxies."""
    g, r, i = maps[0], maps[1], maps[2]
    total = (g + r + i) / 3  # the mean light of the three bands
    # asinh stretch with the same scale for every galaxy
    scale = np.arcsinh(total / STAR_I0) / np.arcsinh(STAR_IMAX / STAR_I0)
    with np.errstate(invalid="ignore", divide="ignore"):
        factor = np.where(total > 0, scale / total, 0.0)  # how much each pixel is brightened
    rgb = np.stack([i * factor, r * factor, g * factor], axis=-1)
    peak = rgb.max(axis=-1, keepdims=True)
    rgb = np.where(peak > 1, rgb / peak, rgb)                         # keep the colour when it saturates
    return np.round(np.clip(rgb, 0, 1) * 255).astype(np.uint8)


# =====================================================================
# 1. DATA: the light of the stars and the particles of one galaxy
# =====================================================================
# The light table comes from the photometry of snapshot 78 (the mini snapshots have none).
# Then for one galaxy: its tree rows, its face-on rotation, its gas, stars and black holes.
def light_table(cfg, clock, work):
    """Median log10(L / initial mass) in g, r, i against log age and log metallicity, from snapshot 78."""
    # built once and saved; later calls just read the file
    path = work / "game_light_table.npz"
    if path.exists():
        return dict(np.load(path))
    import h5py
    base = lab_paths(cfg)["base"]
    a78 = 1 / (1 + cfg["simulation"]["initial_redshift"])  # scale factor at snapshot 78
    h = cfg["simulation"]["hubble_h"]
    ages, metal, light = [], [], []
    for chunk in range(4):                                            # a few million stars is plenty
            # the raw snapshot file, chunk by chunk
        with h5py.File(f"{base}/snapdir_078/snap_078.{chunk}.hdf5", "r") as f:
            if "PartType4" not in f:
                continue
            p = f["PartType4"]
            born = p["GFM_StellarFormationTime"][:]
            ok = born > 0  # real stars only (wind particles have a formation time <= 0)
            # log age in years, at least 10^5
            ages.append(np.log10(np.maximum((clock.age(a78) - clock.age(born[ok])) * 1e9, 1e5)))
            metal.append(np.log10(np.maximum(p["GFM_Metallicity"][:][ok], 1e-5)))
            m0 = p["GFM_InitialMass"][:][ok] * 1e10 / h
            mags = p["GFM_StellarPhotometrics"][:][ok]
            # log10(light / initial mass) in Lsun per Msun, from the absolute magnitudes
            light.append(np.stack([-0.4 * (mags[:, BAND_INDEX[b]] - SUN_ABS_MAG[b]) - np.log10(m0)
                                   for b in "gri"], axis=1))
    ages, metal, light = np.concatenate(ages), np.concatenate(metal), np.concatenate(light)
    age_edges = np.linspace(5.0, 10.2, 53)  # age bins: 10^5 to 10^10.2 years
    z_edges = np.linspace(-4.0, -1.2, 15)  # log metallicity bins
    ia = np.clip(np.digitize(ages, age_edges) - 1, 0, len(age_edges) - 2)  # the bins of each star
    iz = np.clip(np.digitize(metal, z_edges) - 1, 0, len(z_edges) - 2)
    table = np.full((3, len(age_edges) - 1, len(z_edges) - 1), np.nan)
    cell = ia * (len(z_edges) - 1) + iz  # one cell number per (age, metallicity) bin
    # I sort the stars by cell, so each cell's stars are one slice
    order = np.argsort(cell)
    cell_sorted = cell[order]
    starts = np.searchsorted(cell_sorted, np.arange(table[0].size))
    ends = np.searchsorted(cell_sorted, np.arange(table[0].size), side="right")
    for c in range(table[0].size):
        if ends[c] - starts[c] >= 5:  # a median only when the cell has at least 5 stars
            rows = order[starts[c]:ends[c]]
            table[:, c // (len(z_edges) - 1), c % (len(z_edges) - 1)] = np.median(light[rows], axis=0)
    # empty cells: nearest filled cell
    from scipy.ndimage import distance_transform_edt
    for b in range(3):
        empty = np.isnan(table[b])
        if empty.any() and (~empty).any():
            _, (ii, jj) = distance_transform_edt(empty, return_indices=True)
            table[b] = table[b][ii, jj]
    out = {"table": table, "age_edges": age_edges, "z_edges": z_edges, "n_stars": np.array(len(ages))}
    np.savez(path, **out)  # saved for the next runs
    return out


def stellar_light(table, log_age, log_z, initial_mass):
    """g, r, i light (Lsun) of stars from the table: their age and metallicity bin, times the initial mass."""
    ia = np.clip(np.digitize(log_age, table["age_edges"]) - 1, 0, len(table["age_edges"]) - 2)
    iz = np.clip(np.digitize(log_z, table["z_edges"]) - 1, 0, len(table["z_edges"]) - 2)
    return [10 ** table["table"][b][ia, iz] * initial_mass for b in range(3)]


def open_tree(cfg):
    """Open the merger tree file; return it with the fields the film needs."""
    import h5py
    f = h5py.File(lab_paths(cfg)["tree"], "r")
    return f, {name: f[name] for name in TREE_FIELDS}


def branch(cfg, tree, start_row):
    """{snapshot: tree row} for 72..84 along the main branch (back) and the descendants (forward)."""
    rows = main_branch_rows(start_row, tree, FIRST)  # progenitors back to 72
    forward, _, status = forward_path(start_row, tree, LAST)  # descendants forward to 84
    rows.update(forward)
    return {s: int(r) for s, r in sorted(rows.items()) if FIRST <= s <= LAST}, status


def face_on_rotation(base, snap, subfind_id, centre, box, a, h, r_half):
    """Rows of the returned matrix: disc x, y, z axes (z along the stars' angular momentum within 2 r_half)."""
    import illustris_python as il
    st = il.snapshot.loadSubhalo(base, snap, subfind_id, "stars",
                                 fields=["Coordinates", "Velocities", "Masses", "GFM_StellarFormationTime"])
    ok = st["GFM_StellarFormationTime"] > 0  # real stars only
    pos = periodic(st["Coordinates"][ok] - centre, box) * a / h  # relative to the centre, physical kpc
    vel = st["Velocities"][ok] * np.sqrt(a)  # peculiar velocity in km/s
    m = st["Masses"][ok].astype(np.float64)
    inner = np.linalg.norm(pos, axis=1) < 2 * r_half  # stars within 2 half-mass radii
    if inner.sum() < 20:  # too few: I use them all
        inner = np.ones(len(m), dtype=bool)
    v_mean = np.average(vel[inner], axis=0, weights=m[inner])  # mean velocity, removed
    # angular momentum of the stars
    L = (m[inner, None] * np.cross(pos[inner], vel[inner] - v_mean)).sum(axis=0)
    z = L / np.linalg.norm(L)  # the disc axis z
    # any vector not along z, to build x and y
    helper = np.array([1.0, 0, 0]) if abs(z[0]) < 0.9 else np.array([0, 1.0, 0])
    x = np.cross(helper, z)
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    return np.stack([x, y, z])


def periodic(d, box):
    """Shortest offset in a periodic box: differences larger than half the box wrap around."""
    return d - box * np.round(d / box)


def read_snapshot(cfg, snap, row, tree, rotation, radius, clock, table):
    """Gas and stars of the galaxy's group within `radius` kpc, in the disc frame, plus catalogue values."""
    import illustris_python as il
    base = lab_paths(cfg)["base"]
    h, box = cfg["simulation"]["hubble_h"], cfg["simulation"]["box_size_ckpc_h"]
    header = il.groupcat.loadHeader(base, snap)
    z_snap = float(header["Redshift"])
    a = 1 / (1 + z_snap)  # scale factor
    centre = np.asarray(tree["SubhaloPos"][row], dtype=np.float64)
    group = int(tree["SubhaloGrNr"][row])
    subfind_id = int(tree["SubfindID"][row])

    def place(coords):
        """Positions (physical kpc, disc frame) inside the radius, and which particles were kept."""
        # relative to the centre, physical kpc
        pos = periodic(np.asarray(coords, dtype=np.float64) - centre, box) * a / h
        keep = np.einsum("ij,ij->i", pos, pos) < radius ** 2  # inside the sphere
        return pos[keep] @ rotation.T, keep  # turned into the disc frame

    gas_raw = il.snapshot.loadHalo(base, snap, group, "gas", fields=GAS_FIELDS)
    gas = {}
    if gas_raw["count"] > 0:
        gas["pos"], keep = place(gas_raw["Coordinates"])
        mass_code = gas_raw["Masses"][keep].astype(np.float64)
        volume = mass_code / gas_raw["Density"][keep]                       # (ckpc/h)^3
        gas["mass"] = mass_code * 1e10 / h  # mass in Msun
        # blur = GAS_KERNEL x the cell radius, at least 0.2 kpc
        gas["sigma"] = np.maximum(GAS_KERNEL * (3 * volume / (4 * np.pi)) ** (1 / 3) * a / h, 0.2)
        gas["sfr"] = gas_raw["StarFormationRate"][keep].astype(np.float64)
    else:
        gas = {"pos": np.zeros((0, 3)), "mass": np.zeros(0), "sigma": np.zeros(0), "sfr": np.zeros(0)}
    del gas_raw

    st_raw = il.snapshot.loadHalo(base, snap, group, "stars", fields=STAR_FIELDS)
    stars = {"pos": np.zeros((0, 3)), "mass": np.zeros(0), "sigma": np.zeros(0), "age": np.zeros(0),
             "L_g": np.zeros(0), "L_r": np.zeros(0), "L_i": np.zeros(0)}
    if st_raw["count"] > 0:
        real = st_raw["GFM_StellarFormationTime"] > 0                       # wind particles are not stars
        pos, keep = place(st_raw["Coordinates"][real])
        born = st_raw["GFM_StellarFormationTime"][real][keep]
        age = np.maximum(clock.age(a) - clock.age(born), 1e-4)              # Gyr
        m0 = st_raw["GFM_InitialMass"][real][keep].astype(np.float64) * 1e10 / h  # birth mass in Msun
        # g, r, i light from age, metallicity and birth mass
        L = stellar_light(table, np.log10(age * 1e9), np.log10(np.maximum(st_raw["GFM_Metallicity"][real][keep], 1e-5)), m0)
        stars = {"pos": pos, "mass": st_raw["Masses"][real][keep].astype(np.float64) * 1e10 / h,
                 # blur = STAR_KERNEL x StellarHsml, at least 0.15 kpc
                 "sigma": np.maximum(STAR_KERNEL * st_raw["StellarHsml"][real][keep] * a / h, 0.15),
                 "age": age, "L_g": L[0], "L_r": L[1], "L_i": L[2]}
    del st_raw

    # the galaxy's black holes: sums over their particles (mass, accretion, energy injected)
    bh = il.snapshot.loadSubhalo(base, snap, subfind_id, "bh", fields=BH_FIELDS)
    bh_sums = {f"bh_{name.replace('BH_', '').lower()}_particles": (float(np.sum(bh[name])) if bh["count"] else 0.0)
               for name in BH_FIELDS}
    bh_sums["n_black_holes"] = int(bh["count"])

    mass_type = tree["SubhaloMassType"][row]  # mass per particle type (0 gas, 4 stars)
    info = {
        "snapshot": snap, "redshift": z_snap, "scale_factor": a,
        "lookback_gyr": float(clock.lookback(a)), "cosmic_time_gyr": float(clock.age(a)),
        "subfind_id": subfind_id, "group": group, "tree_row": row,
        "stellar_mass": float(mass_type[4]) * 1e10 / h, "gas_mass": float(mass_type[0]) * 1e10 / h,
        "sfr": float(tree["SubhaloSFR"][row]), "sfr_in_rad": float(tree["SubhaloSFRinRad"][row]),
        "bh_mass": float(tree["SubhaloBHMass"][row]) * 1e10 / h,
        "bh_accretion": float(tree["SubhaloBHMdot"][row]) * 1e10 / 0.978e9,  # code units -> Msun/yr
        "halo_m200c": float(tree["Group_M_Crit200"][row]) * 1e10 / h,
        # central = first subhalo of its group
        "is_central": int(tree["FirstSubhaloInFOFGroupID"][row] == tree["SubhaloID"][row]),
        "half_mass_radius_stars_kpc": float(tree["SubhaloHalfmassRadType"][row][4]) * a / h,
        "gas_mass_in_view": float(gas["mass"].sum()), "star_forming_gas_in_view": float(gas["mass"][gas["sfr"] > 0].sum()),
        "sfr_in_view": float(gas["sfr"].sum()),
        **bh_sums,
    }
    info["ssfr"] = info["sfr"] / info["stellar_mass"] if info["stellar_mass"] > 0 else np.nan
    return gas, stars, info


# =====================================================================
# 3. RENDERING (continued): stills, extracts and frame renders of one galaxy
# =====================================================================
# render_galaxy() reads the galaxy at every snapshot, saves its stills and 3D extracts,
# then one gas and one stars image for every frame of the films, then builds the films.
def save_png(array, path):
    """Save an image array as PNG (light compression, fast)."""
    from PIL import Image
    Image.fromarray(array).save(path, compress_level=4)


def thin(gas, stars, rng):
    """About N_THIN gas cells and N_THIN stars, drawn with probability proportional to mass."""
    out = []
    for kind, part, value in [(0, gas, gas["sfr"]), (1, stars, stars["age"])]:
        n = len(part["mass"])
        if n == 0:
            continue
        # a random draw weighted by mass, without repeats
        take = np.arange(n) if n <= N_THIN else np.sort(rng.choice(n, N_THIN, replace=False,
                                                                     p=part["mass"] / part["mass"].sum()))
        # columns: x y z kind value mass
        block = np.column_stack([part["pos"][take], np.full(len(take), kind), value[take], part["mass"][take]])
        out.append(block)
    return np.concatenate(out).astype(np.float32) if out else np.zeros((0, 6), np.float32)


def views_of(info78):
    """Width of the gas view, of the stars inset and the radius of particles kept (kpc)."""
    r_half = info78["half_mass_radius_stars_kpc"]
    if SHARP:                                   # width 9 stellar half-mass radii, same frame for gas and stars
        width = float(max(15.0, np.round(9 * r_half)))
        return width, width, max(1.0 * width, 60.0)
    # gas: 28 r_half rounded to 20 kpc, 100 to 400
    gas_width = float(np.clip(np.round(28 * r_half / 20) * 20, 100, 400))
    # stars: 7 r_half rounded to 5 kpc, 15 to 120
    star_width = float(np.clip(np.round(7 * r_half / 5) * 5, 15, 120))
    return gas_width, star_width, gas_width * 0.6  # particles kept to 0.6 x the gas width


def nice_bar(width):
    """A round scale-bar length near a fifth of the view width."""
    target = width / 5
    return min([5, 10, 20, 25, 50, 100], key=lambda b: abs(b - target))


def render_galaxy(cfg, gid, start_row, tree, clock, table, out, stills_only=False):
    """Read, render and save everything of one galaxy: stills, extracts, frame renders, quantities, meta, films."""
    import illustris_python as il
    t0 = time.time()
    base = lab_paths(cfg)["base"]
    h, box = cfg["simulation"]["hubble_h"], cfg["simulation"]["box_size_ckpc_h"]
    rows, path_status = branch(cfg, tree, start_row)  # its tree row at each snapshot 72..84
    snaps = list(range(FIRST, LAST + 1))
    missing = [s for s in snaps if s not in rows]
    if missing:
        raise RuntimeError(f"galaxy {gid}: snapshots {missing} missing on the branch ({path_status})")

    row78 = rows[DECISION]
    a78 = 1 / (1 + cfg["simulation"]["initial_redshift"])
    # stellar half-mass radius at 78, physical kpc
    r_half78 = float(tree["SubhaloHalfmassRadType"][row78][4]) * a78 / h
    # face-on rotation from snapshot 78, kept for the whole film
    rotation = face_on_rotation(base, DECISION, int(tree["SubfindID"][row78]),
                                np.asarray(tree["SubhaloPos"][row78], dtype=np.float64), box, a78, h, r_half78)
    gas_width, star_width, radius = views_of({"half_mass_radius_stars_kpc": r_half78})
    gas_extent = (gas_width, gas_width * GAS_SHAPE[0] / GAS_SHAPE[1])  # 16:9 gas frame
    star_extent = gas_extent if SHARP else (star_width, star_width)

    for sub in ["renders", "stills", "extracts"]:
        (out / sub).mkdir(parents=True, exist_ok=True)
    data, infos = {}, []
    # a seed per galaxy, so the thinning can be repeated
    rng = np.random.default_rng(cfg["extraction"]["random_seed"] + int(gid))
    for snap in (snaps if not stills_only else [DECISION]):  # calibration: only snapshot 78
        gas, stars, info = read_snapshot(cfg, snap, rows[snap], tree, rotation, radius, clock, table)
        data[snap] = (gas, stars)
        infos.append(info)
        # stills: face-on and edge-on, float maps and PNG, same views as the film plus a square close-up
        for name, angle in [("face", 0.0), ("edge", np.pi / 2)]:
            sq = (star_width * 2, star_width * 2)  # square close-up, 2 x the stars width
            gas_sq = gas_surface_density(gas, angle, sq, STILL_SHAPE)
            # star formation rate surface density map
            sfr_x, sfr_y, keep = view(gas["pos"], angle, sq, sq[0])
            sfr_sq = np.flipud(splat(sfr_x, sfr_y, gas["sigma"][keep], [gas["sfr"][keep]], sq, STILL_SHAPE)[0]
                               / ((sq[0] / STILL_SHAPE[1]) ** 2))
            st_sq = star_maps(stars, angle, sq, STILL_SHAPE)
            gas_wide = gas_surface_density(gas, angle, gas_extent, GAS_SHAPE)
            np.savez_compressed(out / "stills" / f"{snap}_{name}.npz",
                                gas_surface_density=gas_sq.astype(np.float32),
                                sfr_surface_density=sfr_sq.astype(np.float32),
                                light_gri=st_sq[:3].astype(np.float32), stellar_surface_density=st_sq[3].astype(np.float32),
                                gas_surface_density_wide=gas_wide.astype(np.float32),
                                width_kpc=sq[0], wide_extent_kpc=np.array(gas_extent))
            save_png(gas_to_uint8(gas_sq), out / "stills" / f"{snap}_{name}_gas.png")
            save_png(stars_to_rgb(st_sq), out / "stills" / f"{snap}_{name}_stars.png")
            save_png(gas_to_uint8(gas_wide), out / "stills" / f"{snap}_{name}_gas_wide.png")
        thin_block = thin(gas, stars, rng)
        thin_block.tofile(out / "extracts" / f"thin_{snap}.f32")           # columns: x y z kind value mass
        if snap in (DECISION, LAST):  # full extracts at 78 and 84
            np.savez_compressed(out / "extracts" / f"full_{snap}.npz",
                                **{f"gas_{k}": v.astype(np.float32) for k, v in gas.items()},
                                **{f"stars_{k}": v.astype(np.float32) for k, v in stars.items()})
        print(f"  {gid} snap {snap}: {len(gas['mass']):,} gas, {len(stars['mass']):,} stars "
              f"({time.time() - t0:.0f} s)", flush=True)
    if stills_only:
        return infos

    import pandas as pd
    # the catalogue values at every snapshot
    pd.DataFrame(infos).to_csv(out / "quantities.csv", index=False, float_format="%.6g")
    meta = {"initial_subfind_id": int(gid), "path_status": path_status, "rows": rows,
            "gas_extent_kpc": gas_extent, "star_extent_kpc": star_extent, "radius_kpc": radius,
            "rotation_disc_axes": rotation.tolist(), "gas_store_range": GAS_STORE, "gas_show_range": GAS_SHOW,
            "star_i0": STAR_I0, "star_imax": STAR_IMAX, "fps": FPS}

    # renders: one gas and one stars image per (snapshot, frame) that the films use
    frames = schedule()
    n = len(frames)
    for f, (clip, sa, sb, u, w) in enumerate(frames):
        angle = camera_angle(f, n)
        for snap in ([sa] if w == 0 else [sa, sb]):  # a blend needs both snapshots' renders
            gpath = out / "renders" / f"gas_{snap}_{f:04d}.png"
            spath = out / "renders" / f"stars_{snap}_{f:04d}.png"
            if not (gpath.exists() and spath.exists()):           # a stopped run may have written only one
                gas, stars = data[snap]
                save_png(gas_to_uint8(gas_surface_density(gas, angle, gas_extent, GAS_SHAPE)), gpath)
                save_png(stars_to_rgb(star_maps(stars, angle, star_extent, STAR_SHAPE)), spath)
        if f % 100 == 0:
            print(f"  {gid} frame {f}/{n} ({time.time() - t0:.0f} s)", flush=True)
    del data  # I free the memory
    meta["render_seconds"] = round(time.time() - t0, 1)
    (out / "meta.json").write_text(json.dumps(meta, indent=1))
    compose_films(out, infos, frames, meta)
    return infos


# =====================================================================
# 3. RENDERING (continued): the films
# =====================================================================
# Each frame blends two renders (or takes the motion render), gets its colours, the stars
# inset and live labels, and goes to ffmpeg; three versions of each clip are encoded.
def magma_lut():
    """256-entry colour table: stored gas level -> magma colour over the films' range GAS_SHOW."""
    from matplotlib import colormaps
    lo, hi = GAS_STORE
    levels = lo + (hi - lo) * np.arange(256) / 255
    t = np.clip((levels - GAS_SHOW[0]) / (GAS_SHOW[1] - GAS_SHOW[0]), 0, 1)
    return np.round(colormaps["magma"](t)[:, :3] * 255).astype(np.uint8)


def sharp_gas_lut():
    """Sharpness preview: stored log gas density -> magma with an asinh tone curve (black ~10^5.8, white ~10^9)."""
    from matplotlib import colormaps
    lo, hi = GAS_STORE
    sigma = 10 ** (lo + (hi - lo) * np.arange(256) / 255)
    s0, smax = 10 ** 6.4, 10 ** 9.0
    v = np.arcsinh(sigma / s0) / np.arcsinh(smax / s0)
    v = np.clip((v - 0.12) / 0.88, 0, 1) ** 0.85
    return np.round(colormaps["magma"](v)[:, :3] * 255).astype(np.uint8)


def compose_films(out, infos, frames, meta, luts=None, motion=False, inset_px=None, star_shape=STAR_SHAPE):
    """Blend the renders frame by frame, add the stars inset and live labels, and encode the two clips.

    luts: optional colour table per frame (256 x 3, uint8) instead of the fixed magma. motion: the renders are
    one image per frame (gas_m_<frame>.png, stars_m_<frame>.png, particles moved between snapshots), not blends.
    """
    from matplotlib import font_manager
    from PIL import Image, ImageDraw, ImageFont
    lut = magma_lut() if not SHARP else sharp_gas_lut()  # the colour table of the gas
    font_path = font_manager.findfont("DejaVu Sans")
    k = GAS_SHAPE[0] / 720                                           # label sizes were designed at 720 rows
    big, small = ImageFont.truetype(font_path, round(40 * k)), ImageFont.truetype(font_path, round(27 * k))
    by_snap = {i["snapshot"]: i for i in infos}  # catalogue values by snapshot
    gas_w = meta["gas_extent_kpc"][0]
    bar_kpc = nice_bar(gas_w)  # scale bar in kpc
    bar_px = int(round(bar_kpc / gas_w * GAS_SHAPE[1]))  # and in pixels
    star_w = meta["star_extent_kpc"][0]
    inset = inset_px or round(280 * k)  # inset size in pixels
    m = round(30 * k)  # margin

    def load(kind, snap, f):
        """One saved render as a float array."""
        return np.asarray(Image.open(out / "renders" / f"{kind}_{snap}_{f:04d}.png"), dtype=np.float32)

    def interp_log(x0, x1, u):
        """Interpolate between two positive values in log (at least 1e-4)."""
        return 10 ** ((1 - u) * np.log10(max(x0, 1e-4)) + u * np.log10(max(x1, 1e-4)))

    def encoder(path, width, height):
        """An ffmpeg process that encodes the raw RGB frames sent to it into an mp4."""
        cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
               "-s", f"{width}x{height}", "-r", str(FPS), "-i", "-",
               # light temporal grain before the 4:2:0 conversion hides banding and blocks in the dark purples
               "-vf", "noise=alls=1:allf=t,format=yuv420p",
               "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", "-preset", "slow", "-tune", "grain",
               # small look-ahead and 2 threads: six encoders at 1920 x 1080 must fit in the Lab's memory
               "-threads", "2", "-x264-params", "rc-lookahead=15",
               "-movflags", "+faststart", str(path)]
        return subprocess.Popen(cmd, stdin=subprocess.PIPE)

    # three versions of each clip, same frames and timing: with labels and inset, the clean gas view
    # (the page draws its own labels from frames.json), and the stars view alone
    encoders, clean, star_clips = {}, {}, {}

    def open_clip(clip):                           # the encoders of one clip only (memory), opened when it starts
        """Open the three encoders of one clip."""
        encoders[clip] = encoder(out / f"{clip}.mp4", GAS_SHAPE[1], GAS_SHAPE[0])
        clean[clip] = encoder(out / f"{clip}_clean.mp4", GAS_SHAPE[1], GAS_SHAPE[0])
        if SHARP:                                  # stars + gas glow is the main view; the gas alone is the option
            star_clips[clip] = encoder(out / f"{clip}_gas.mp4", GAS_SHAPE[1], GAS_SHAPE[0])
        else:
            star_clips[clip] = encoder(out / f"{clip}_stars.mp4", star_shape[1], star_shape[0])

    def close_clip(clip):
        """Close the three encoders of one clip and check they finished well."""
        for p in (encoders.pop(clip), clean.pop(clip), star_clips.pop(clip)):
            p.stdin.close()
            if p.wait() != 0:                      # an encoder killed for memory leaves a cut film: stop here
                raise RuntimeError(f"ffmpeg failed ({p.returncode}) for {p.args[-1]}")

    labels = []
    for f, (clip, sa, sb, u, w) in enumerate(frames):
        # a new clip starts: I close the encoders of the previous one
        if clip not in encoders:
            for other in list(encoders):
                close_clip(other)
            open_clip(clip)
        gas = load("gas", "m" if motion else sa, f)  # motion renders: one image per frame
        stars = load("stars", "m" if motion else sa, f)
        # between two snapshots: blend of their renders with weight w
        if w > 0 and not motion:
            gas = (1 - w) * gas + w * load("gas", sb, f)
            stars = (1 - w) * stars + w * load("stars", sb, f)
        frame = (lut if luts is None else luts[f])[np.round(gas).astype(np.uint8)]  # gas levels -> colours
        if SHARP:                                  # screen blend: stellar light with the gas as a soft glow
            glow = 1 - (1 - stars / 255) * (1 - 0.35 * frame / 255)
            main = np.round(np.clip(glow, 0, 1) * 255).astype(np.uint8)
            img = Image.fromarray(main)
            clean[clip].stdin.write(main.tobytes())
            star_clips[clip].stdin.write(frame.tobytes())
            d = ImageDraw.Draw(img)
        else:
            img = Image.fromarray(frame)
            clean[clip].stdin.write(frame.tobytes())
            star_clips[clip].stdin.write(np.round(stars).astype(np.uint8).tobytes())
            st = Image.fromarray(np.round(stars).astype(np.uint8)).resize((inset, inset), Image.LANCZOS)
            # corner of the inset
            x0, y0 = GAS_SHAPE[1] - inset - round(24 * k), GAS_SHAPE[0] - inset - round(24 * k)
            d = ImageDraw.Draw(img)
            if motion:                             # a black frame keeps the inset readable on light palettes
                d.rectangle([x0 - 5, y0 - 5, x0 + inset + 4, y0 + inset + 4], fill=(0, 0, 0))
            img.paste(st, (x0, y0))
            d.rectangle([x0 - 1, y0 - 1, x0 + inset, y0 + inset], outline=(200, 200, 200), width=1)
            d.text((x0 + round(8 * k), y0 + round(4 * k)), f"stars, {star_w:.0f} kpc", font=small, fill=(220, 220, 220))
        # the labels, interpolated between the two snapshots
        A, B = by_snap[sa], by_snap[sb]
        lookback = (1 - u) * A["lookback_gyr"] + u * B["lookback_gyr"]
        mstar = interp_log(A["stellar_mass"], B["stellar_mass"], u)
        sfr = interp_log(A["sfr"], B["sfr"], u) if (A["sfr"] > 0 or B["sfr"] > 0) else 0.0
        # scale bar
        d.line([(m, round(34 * k)), (m + bar_px, round(34 * k))], fill=(235, 235, 235), width=round(4 * k))
        d.text((m, round(44 * k)), f"{bar_kpc} kpc", font=small, fill=(235, 235, 235))
        d.text((GAS_SHAPE[1] - m, round(22 * k)), f"{lookback:.2f} billion years ago", font=big, fill=(235, 235, 235),
               anchor="ra")
        if motion:
            snap_label = f"snapshot {sa}" if (u == 0 or sa == sb) else f"snapshot {sa} → {sb}"
        else:
            snap_label = f"snapshot {sa}" if w == 0 else f"snapshot {sa} → {sb} (blend)"
        d.text((GAS_SHAPE[1] - m, round(72 * k)), snap_label, font=small, fill=(170, 170, 170), anchor="ra")
        d.text((m, GAS_SHAPE[0] - round(112 * k)), f"log M★ = {np.log10(mstar):.2f}", font=big, fill=(235, 235, 235))
        d.text((m, GAS_SHAPE[0] - round(64 * k)), f"SFR = {sfr:.2g} M☉/yr" if sfr >= 0.01 else "SFR < 0.01 M☉/yr",
               font=big, fill=(235, 235, 235))
        d.text((m, GAS_SHAPE[0] - round(150 * k)), "stars and gas" if SHARP else "gas", font=small, fill=(170, 170, 170))
        encoders[clip].stdin.write(np.asarray(img).tobytes())  # the frame with labels goes to its encoder
        # the same labels, saved in frames.json for the page
        labels.append({"frame": f, "clip": clip, "snapshot_a": sa, "snapshot_b": sb, "u": round(u, 4),
                       "blend": round(float(u if motion else w), 4), "lookback_gyr": round(lookback, 4),
                       "log_stellar_mass": round(float(np.log10(mstar)), 4), "sfr": float(f"{sfr:.4g}")})
        # posters: the first frame, the bet (last frame of the past clip), the last frame
        if f in (0, HOLD_START + 6 * PAST_FRAMES + HOLD_78 - 1, len(frames) - 1):
            img.save(out / f"poster_{f:04d}.png")
    for clip in list(encoders):
        close_clip(clip)
    (out / "frames.json").write_text(json.dumps(labels))


# =====================================================================
# 3. RENDERING (continued): later jobs on finished galaxies
# =====================================================================
# Run after the main render: the films again from the saved renders, and the 3D clouds
# with particle sizes (at 78 and 84, and at every snapshot for the 3D timeline).
def recompose(cfg, ids):
    """Rebuild the films of finished galaxies from their saved renders (new colours or labels, no re-render)."""
    import pandas as pd
    work = lab_paths(cfg)["work"] / RENDER_DIR
    for gid in ids:
        out = work / str(gid)
        if not (out / "DONE").exists():
            print(f"{gid}: not rendered yet", flush=True)
            continue
        infos = pd.read_csv(out / "quantities.csv").to_dict("records")
        compose_films(out, infos, schedule(), json.loads((out / "meta.json").read_text()))
        print(f"{gid}: films rebuilt", flush=True)


def thin_with_sizes(cfg, ids, n_each=N_THIN, prefix="cloud"):
    """3D files with particle sizes: about n_each gas cells and n_each stars from the full extracts at 78 and 84.

    Columns: x y z kind value mass sigma (kpc; sigma = gas cell radius or star smoothing scale).
    prefix "cloud": about 30,000 particles for the normal view; "cloud_full": up to 300,000 for full screen.
    """
    root = lab_paths(cfg)["work"] / RENDER_DIR
    for gid in ids:
        ext = root / str(gid) / "extracts"
        if not (root / str(gid) / "DONE").exists():  # skip galaxies not finished yet
            continue
        rng = np.random.default_rng(cfg["extraction"]["random_seed"] + int(gid))
        for snap in (DECISION, LAST):
            z = np.load(ext / f"full_{snap}.npz")
            blocks = []
            # kind 0 = gas with its SFR, kind 1 = stars with their age
            for kind, part, value in [(0, "gas", "sfr"), (1, "stars", "age")]:
                mass = z[f"{part}_mass"].astype(np.float64)
                n = len(mass)
                if n == 0:
                    continue
                # a random draw weighted by mass, without repeats
                take = np.arange(n) if n <= n_each else np.sort(rng.choice(n, n_each, replace=False, p=mass / mass.sum()))
                blocks.append(np.column_stack([z[f"{part}_pos"][take], np.full(len(take), kind), z[f"{part}_{value}"][take],
                                               mass[take], z[f"{part}_sigma"][take]]))
            np.concatenate(blocks).astype(np.float32).tofile(ext / f"{prefix}_{snap}.f32")
        print(f"{gid}: 3D files {prefix}", flush=True)


def timeline(cfg, ids):
    """3D clouds (about 30,000 particles, with sizes) at every snapshot 72..84 of each finished galaxy.

    The particles are read again, in the same frame as the films: centred on the galaxy at each snapshot,
    turned with the face-on rotation of snapshot 78 (meta.json), within the same radius. Writes
    extracts/cloud_t_<snap>.f32 (columns x y z kind value mass sigma, kpc) and timeline.json (per snapshot:
    the galaxy's centre in the box, scale factor, particle counts).
    """
    import illustris_python as il
    root = lab_paths(cfg)["work"] / RENDER_DIR
    base = lab_paths(cfg)["base"]
    clock = Clock(il.groupcat.loadHeader(base, DECISION))
    table = light_table(cfg, clock, lab_paths(cfg)["work"])
    f, tree = open_tree(cfg)
    for gid in ids:
        out = root / str(gid)
        # skip unfinished galaxies and those already done
        if not (out / "DONE").exists() or (out / "timeline.json").exists():
            continue
        t0 = time.time()
        meta = json.loads((out / "meta.json").read_text())
        rotation = np.asarray(meta["rotation_disc_axes"])
        # a different seed from the film's thinning
        rng = np.random.default_rng(cfg["extraction"]["random_seed"] + int(gid) + 1)
        steps = []
        for snap in range(FIRST, LAST + 1):
            row = int(meta["rows"][str(snap)])
            gas, stars, info = read_snapshot(cfg, snap, row, tree, rotation, meta["radius_kpc"], clock, table)
            blocks = []
            for kind, part, value in [(0, gas, gas["sfr"]), (1, stars, stars["age"])]:
                n = len(part["mass"])
                if n == 0:
                    continue
                take = np.arange(n) if n <= N_THIN else np.sort(rng.choice(n, N_THIN, replace=False,
                                                                             p=part["mass"] / part["mass"].sum()))
                blocks.append(np.column_stack([part["pos"][take], np.full(len(take), kind), value[take],
                                               part["mass"][take], part["sigma"][take]]))
            np.concatenate(blocks).astype(np.float32).tofile(out / "extracts" / f"cloud_t_{snap}.f32")
            steps.append({"snapshot": snap, "scale_factor": info["scale_factor"], "lookback_gyr": info["lookback_gyr"],
                          "centre_ckpc_h": [float(v) for v in tree["SubhaloPos"][row]],
                          "n_gas": int(len(gas["mass"])), "n_stars": int(len(stars["mass"]))})
        (out / "timeline.json").write_text(json.dumps({"radius_kpc": meta["radius_kpc"], "frame": "centred on the galaxy at "
                                                       "each snapshot, face-on rotation of snapshot 78", "steps": steps}, indent=1))
        print(f"{gid}: 3D timeline in {time.time() - t0:.0f} s", flush=True)
    f.close()


# =====================================================================
# 2. DATA PROCESSING (continued): extra facts at every snapshot
# =====================================================================
# The star-forming gas bound to the galaxy, and its distance to the centre of its group
# (for a satellite), at every snapshot 72..84; written to sf_gas.csv.
def host_distance(base, snap, sid, a, h, box):
    """Distance to the centre of the host FoF group (physical kpc) and in units of R200c; NaN for a central."""
    import illustris_python as il
    sub = il.groupcat.loadSingle(base, snap, subhaloID=sid)
    group = il.groupcat.loadSingle(base, snap, haloID=int(sub["SubhaloGrNr"]))
    if int(group["GroupFirstSub"]) == sid:  # the galaxy is its group's central
        return np.nan, np.nan
    # offset in the periodic box
    d = periodic(np.asarray(sub["SubhaloPos"], dtype=np.float64) - np.asarray(group["GroupPos"], dtype=np.float64), box)
    dist = float(np.sqrt((d ** 2).sum())) * a / h  # physical kpc
    r200 = float(group["Group_R_Crit200"]) * a / h
    return dist, (dist / r200 if r200 > 0 else np.nan)


def star_forming_gas(cfg, ids, refresh_host=False):
    """Star-forming gas and distance to the host's central galaxy at every snapshot 72..84 (writes sf_gas.csv).

    star_forming_gas_mass: gas cells with StarFormationRate > 0 bound to the galaxy's own subhalo.
    host_dist_kpc / host_dist_r200: 3D distance (periodic box, physical kpc) to the centre of the galaxy's
    FoF group at that snapshot (GroupPos of SubhaloGrNr in the group catalogue, the same definition as
    env_host_distance_r200 in Lab 04), and the same in units of the group's R200c; empty when the galaxy
    is itself the central (GroupFirstSub). With refresh_host=True, an existing sf_gas.csv keeps its gas
    columns and only the host distances are computed again.
    """
    import illustris_python as il
    import pandas as pd
    root = lab_paths(cfg)["work"] / RENDER_DIR
    base, h = lab_paths(cfg)["base"], cfg["simulation"]["hubble_h"]
    box = cfg["simulation"]["box_size_ckpc_h"]
    for gid in ids:
        out = root / str(gid)
        if not (out / "DONE").exists():
            continue
        if (out / "sf_gas.csv").exists():
            if refresh_host:  # only the host distances are computed again
                q = pd.read_csv(out / "quantities.csv")
                old = pd.read_csv(out / "sf_gas.csv")
                dist = [host_distance(base, int(snap), int(sid), a, h, box)
                        for snap, sid, a in zip(q["snapshot"], q["subfind_id"], q["scale_factor"])]
                by_snap = dict(zip(q["snapshot"].astype(int), dist))
                old["host_dist_kpc"] = [by_snap[int(s)][0] for s in old["snapshot"]]
                old["host_dist_r200"] = [by_snap[int(s)][1] for s in old["snapshot"]]
                old.to_csv(out / "sf_gas.csv", index=False, float_format="%.6g")
                print(f"{gid}: host distance refreshed", flush=True)
            continue
        q = pd.read_csv(out / "quantities.csv")
        rows = []
        for snap, sid, a in zip(q["snapshot"], q["subfind_id"], q["scale_factor"]):
            gas = il.snapshot.loadSubhalo(base, int(snap), int(sid), "gas", fields=["Masses", "StarFormationRate"])
            # mass of the gas cells that form stars, Msun
            sf_mass = 0.0 if gas["count"] == 0 else float(gas["Masses"][gas["StarFormationRate"] > 0].sum()) * 1e10 / h
            dist, dist_r200 = host_distance(base, int(snap), int(sid), a, h, box)
            rows.append({"snapshot": int(snap), "star_forming_gas_mass": sf_mass, "gas_cells": int(gas["count"]),
                         "host_dist_kpc": dist, "host_dist_r200": dist_r200})
        pd.DataFrame(rows).to_csv(out / "sf_gas.csv", index=False, float_format="%.6g")
        print(f"{gid}: star-forming gas and host distance", flush=True)


# =====================================================================
# 4. WRITING THE FILES: zips for the PC
# =====================================================================
# The finished galaxies are packed into two zip files to copy from the Lab to the PC.
def pack(cfg, ids):
    """Two zip files to copy to the PC: the game files and the face-on / edge-on stills (PNG)."""
    import zipfile
    work = lab_paths(cfg)["work"]
    root = work / RENDER_DIR
    game_files = ["*.mp4", "poster_*.png", "quantities.csv", "sf_gas.csv", "meta.json", "frames.json",
                  f"extracts/thin_{DECISION}.f32", f"extracts/thin_{LAST}.f32",
                  f"extracts/cloud_{DECISION}.f32", f"extracts/cloud_{LAST}.f32",
                  f"extracts/cloud_full_{DECISION}.f32", f"extracts/cloud_full_{LAST}.f32",
                  "extracts/cloud_t_*.f32", "timeline.json"]
    done = [gid for gid in ids if (root / str(gid) / "DONE").exists()]
    tag = "_sharp" if SHARP else ""
    for name, patterns in [(f"game_media{tag}.zip", game_files), (f"game_stills{tag}.zip", ["stills/*.png"])]:
        # ZIP_STORED: no compression (films already are)
        with zipfile.ZipFile(work / name, "w", compression=zipfile.ZIP_STORED) as z:
            for gid in done:
                for pattern in patterns:
                    for f in sorted((root / str(gid)).glob(pattern)):
                        z.write(f, f.relative_to(root))  # path inside the zip: <id>/...
        print(f"{name}: {len(done)} galaxies, {(work / name).stat().st_size / 1e6:.0f} MB", flush=True)


# =====================================================================
# 5. RUNNING THE SCRIPT: the galaxies and the command-line modes
# =====================================================================
# run() renders each galaxy once (a DONE marker lets a stopped run resume; several workers
# can share the list); main() reads the mode and calls the matching job.
def galaxies():
    """The game galaxies chosen by src.game_galaxies."""
    import pandas as pd
    return pd.read_csv(repo_path("data/game/game_galaxies.csv"))


def run(cfg, ids, stills_only=False):
    """Render each galaxy not done yet (or only the stills at 78 to calibrate); several processes can share the list."""
    import illustris_python as il
    work = lab_paths(cfg)["work"] / RENDER_DIR
    work.mkdir(parents=True, exist_ok=True)
    base = lab_paths(cfg)["base"]
    clock = Clock(il.groupcat.loadHeader(base, DECISION))
    table = light_table(cfg, clock, lab_paths(cfg)["work"])
    rownum = load_rownum(cfg, DECISION)
    f, tree = open_tree(cfg)
    for gid in ids:
        out = work / str(gid)
        if (out / "DONE").exists() and not stills_only:  # already done: skip
            print(f"{gid}: already done", flush=True)
            continue
        if not stills_only:
            out.mkdir(parents=True, exist_ok=True)
            try:
                # I claim the galaxy by creating a folder: only one process can create it
                os.mkdir(out / ".claimed")                              # another process already works on it
            except FileExistsError:
                print(f"{gid}: taken by another process", flush=True)
                continue
        start = time.time()
        print(f"{gid}: start", flush=True)
        try:
            render_galaxy(cfg, gid, int(rownum[gid]), tree, clock, table, out, stills_only)
        except Exception as error:                                       # one bad galaxy must not stop the run
            print(f"{gid}: FAILED {type(error).__name__}: {error}", flush=True)
            if not stills_only and (out / ".claimed").exists():
                os.rmdir(out / ".claimed")                     # free it, so a later pass tries again
            continue
        if not stills_only:
            (out / "DONE").write_text(f"{time.time() - start:.0f} s\n")
        print(f"{gid}: done in {(time.time() - start) / 60:.1f} min", flush=True)
    f.close()


def main():
    """Read the mode from the command line and run that job on the chosen galaxies."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--calibrate", action="store_true", help="stills at 78 of a few galaxies only")
    mode.add_argument("--pilot", action="store_true", help="the first galaxy of the list, everything")
    mode.add_argument("--full", action="store_true")
    mode.add_argument("--compose", action="store_true", help="rebuild the films from saved renders")
    mode.add_argument("--pack", action="store_true", help="zip the finished galaxies for the PC")
    mode.add_argument("--clouds", action="store_true", help="3D files with particle sizes from the full extracts")
    mode.add_argument("--timeline", action="store_true", help="3D clouds at every snapshot 72..84")
    mode.add_argument("--sfgas", action="store_true", help="star-forming gas of the galaxy at every snapshot")
    mode.add_argument("--hostdist", action="store_true", help="host distances again in the existing sf_gas.csv")
    parser.add_argument("--ids", type=int, nargs="*", help="only these galaxies")
    parser.add_argument("--worker", type=int, default=0)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    cfg = load_config()
    table = galaxies()
    # boxes' typical galaxies first, then the others
    table = table.assign(first=(table["role"] != "typical").astype(int)).sort_values("first", kind="stable")
    ids = args.ids or table["initial_subfind_id"].tolist()                 # typical galaxies first
    showcase = repo_path("data/game/game_showcase.csv")
    if not args.ids and showcase.exists():                                  # then the showcase galaxies
        import pandas as pd
        ids += [int(i) for i in pd.read_csv(showcase)["initial_subfind_id"] if int(i) not in ids]
    if args.calibrate:
        run(cfg, ids, stills_only=True)
    elif args.sfgas:
        star_forming_gas(cfg, ids)
    elif args.hostdist:
        star_forming_gas(cfg, ids, refresh_host=True)
    elif args.timeline:
        # this worker's share: every n-th galaxy, starting at its number
        timeline(cfg, ids[args.worker::args.workers])
    elif args.clouds:
        thin_with_sizes(cfg, ids)
        thin_with_sizes(cfg, ids, n_each=150_000, prefix="cloud_full")
    elif args.pack:
        pack(cfg, ids)
    elif args.compose:
        recompose(cfg, ids[args.worker::args.workers])
    elif args.pilot:
        run(cfg, ids[:1])
    else:
        run(cfg, ids[args.worker::args.workers])


if __name__ == "__main__":
    main()
