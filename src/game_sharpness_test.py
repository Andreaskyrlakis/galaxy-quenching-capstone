"""Galaxy game: sharpness test on a few galaxies (TNG JupyterLab only). Writes comparison stills, renders nothing else.

For each galaxy and snapshot (78 and 84), face-on, three images side by side:
  A. the current film look: wide gas view (100-400 kpc), Gaussian kernels of 0.65 x the cell radius, log colour range;
  B. new gas view: framing from the galaxy's size (width = 9 x the stellar half-mass radius at 78, at least
     15 kpc), the standard SPH cubic-spline kernel at the true cell size (support = 2.5 x the cell radius,
     radius from volume = mass / density), and an asinh tone curve;
  C. new main view: stellar light (young blue, old warm) with the gas as a soft glowing overlay, same framing.

Usage, from the repository root inside the TNG JupyterLab:
    nice -n 10 python -m src.game_sharpness_test --ids 174285 431741 224668
Output: game_sharpness_test/<id>_<snap>.png (the three panels) and the panels at full size.
"""
import argparse
import json

import numpy as np

from src.config import load_config
from src.tng_extraction import lab_paths, load_rownum
from src.tng_game_render import (DECISION, GAS_KERNEL, GAS_SHAPE, GAS_SHOW, GAS_STORE, LAST, STAR_KERNEL, Clock,
                                 branch, face_on_rotation, gas_surface_density, gas_to_uint8, light_table, open_tree,
                                 read_snapshot, stars_to_rgb, star_maps, views_of)

# Block map of this file:
#   0. SETTINGS            the kernel support and the width of the new view
#   3. RENDERING           projected_cubic_spline(), splat_spline(), magma(), gas_new(), stars_new()
#   4. WRITING THE FILES   run(): reads each galaxy (block 1 of tng_game_render) and saves the three panels
#   5. RUNNING THE SCRIPT  main()

# =====================================================================
# 0. SETTINGS
# =====================================================================
# Two numbers that define the new look tested here: how far each gas cell is
# spread, and how wide the new view is compared with the galaxy's size.
SUPPORT = 2.5              # cubic-spline support radius in units of the cell radius
VIEW_WIDTH = 9.0           # width of the new view in stellar half-mass radii (radius 4.5 r_half)


# =====================================================================
# 3. RENDERING: the cubic-spline kernel and the new gas and star views
# =====================================================================
# I spread each gas cell or star over the standard SPH cubic spline, projected on the
# sky, and turn the result into colours (view B: gas only, view C: stars with gas glow).
def projected_cubic_spline(n=256):
    """2D kernel of the 3D cubic spline (support 1) projected along the line of sight: table over R in [0, 1]."""
    R = np.linspace(0, 1, n)
    z = np.linspace(0, 1, 400)
    # 3D distance from the centre for each point along the line of sight
    r = np.sqrt(R[:, None] ** 2 + z[None, :] ** 2)
    # the cubic spline kernel (support 1)
    w = np.where(r < 0.5, 1 - 6 * r ** 2 + 6 * r ** 3, np.where(r < 1, 2 * (1 - r) ** 3, 0.0))
    # I integrate along the line of sight (x2 for both sides); np.trapezoid, or np.trapz on old numpy
    return R, 2 * getattr(np, "trapezoid", getattr(np, "trapz", None))(w, z, axis=1)


def splat_spline(x, y, support, weights, extent, shape):
    """Like tng_game_render.splat, but each particle is spread by the projected cubic spline of its support."""
    from scipy.signal import fftconvolve
    rows, cols = shape
    width, height = extent
    px = width / cols  # kpc per pixel
    out = np.zeros((len(weights), rows, cols))  # one image per set of weights
    if len(x) == 0:
        return out
    R, F = projected_cubic_spline()
    s = support / px  # support in pixels
    # particles grouped by support size, one kernel per group
    edges = [0, 1, 2, 4, 8, 16, 32, 64, 128, np.inf]
    for lo, hi in zip(edges[:-1], edges[1:]):
        sel = (s >= lo) & (s < hi)
        if not sel.any():
            continue
        rep = float(np.median(s[sel]))  # a typical support for the group
        # for large kernels I work on a grid d times coarser, so the kernel stays small and fast
        d = 1
        while rep / d > 8 and rows % (2 * d) == 0 and cols % (2 * d) == 0:
            d *= 2
        r_, c_ = rows // d, cols // d
        ix = np.clip(((x[sel] + width / 2) / (width / c_)).astype(np.int64), 0, c_ - 1)
        iy = np.clip(((y[sel] + height / 2) / (height / r_)).astype(np.int64), 0, r_ - 1)
        idx = iy * c_ + ix  # one flat pixel index per particle
        h = rep / d
        k = None
        if h >= 1:                                    # kernel image, normalised to 1
            n = int(np.ceil(h))
            gx, gy = np.meshgrid(np.arange(-n, n + 1), np.arange(-n, n + 1))
            k = np.interp(np.sqrt(gx ** 2 + gy ** 2) / h, R, F, right=0.0)
            k /= k.sum()
        for j in range(len(weights)):
            # sum of the weights in each pixel
            grid = np.bincount(idx, weights=weights[j][sel], minlength=r_ * c_).reshape(r_, c_)
            if k is not None:
                grid = fftconvolve(grid, k, mode="same")  # spread with the kernel
            if d > 1:
                from scipy.ndimage import zoom
                # back to the full grid; dividing by d*d keeps the total the same
                grid = zoom(grid, d, order=1, grid_mode=True, mode="nearest") / (d * d)
            out[j] += grid
    return out


def magma(v):
    """Colour values in 0..1 with the magma colour map (RGB in 0..1)."""
    from matplotlib import colormaps
    return colormaps["magma"](np.clip(v, 0, 1))[..., :3]


def gas_new(gas, extent, shape):
    """View B: gas surface density with the cubic spline at the true cell size, asinh tone, magma colours."""
    # I keep only the gas inside the frame (and as deep as the frame is wide)
    keep = (np.abs(gas["pos"][:, 0]) < extent[0] / 2) & (np.abs(gas["pos"][:, 1]) < extent[1] / 2) \
        & (np.abs(gas["pos"][:, 2]) < extent[0] / 2)
    radius = np.maximum(gas["sigma"][keep] / GAS_KERNEL, 0.1)           # back to the true cell radius
    sums = splat_spline(gas["pos"][keep, 0], gas["pos"][keep, 1], SUPPORT * radius, [gas["mass"][keep]], extent, shape)[0]
    # mass per kpc^2; flipped so that y goes up in the image
    sigma = np.flipud(sums / ((extent[0] / shape[1]) * (extent[1] / shape[0])))
    # asinh tone curve: black below ~10^5.8, smooth roll-off to white near 10^9 Msun/kpc^2
    s0, smax = 10 ** 6.4, 10 ** 9.0
    v = np.arcsinh(sigma / s0) / np.arcsinh(smax / s0)
    v = np.clip((v - 0.12) / 0.88, 0, 1) ** 0.85
    return magma(v), sigma


def stars_new(stars, extent, shape):
    """View C's stars: g, r, i light spread by the cubic spline, then turned into colours."""
    keep = (np.abs(stars["pos"][:, 0]) < extent[0] / 2) & (np.abs(stars["pos"][:, 1]) < extent[1] / 2) \
        & (np.abs(stars["pos"][:, 2]) < extent[0] / 2)
    radius = np.maximum(0.6 * stars["sigma"][keep] / STAR_KERNEL, 0.1)  # spline support = 0.6 x StellarHsml
    w = [stars["L_g"][keep], stars["L_r"][keep], stars["L_i"][keep]]  # light in the three bands g, r, i
    sums = splat_spline(stars["pos"][keep, 0], stars["pos"][keep, 1], radius, w, extent, shape)
    # light per kpc^2, flipped so that y goes up
    maps = np.flip(sums / ((extent[0] / shape[1]) * (extent[1] / shape[0])), axis=1)
    return stars_to_rgb(maps) / 255.0


# =====================================================================
# 4. WRITING THE FILES: the comparison stills for each galaxy
# =====================================================================
# For each galaxy I read its gas and stars at snapshots 78 and 84 with the film code
# (tng_game_render), make the three panels A, B, C and save them as PNG files.
def run(cfg, ids):
    """Make panels A, B and C for each galaxy at snapshots 78 and 84 and save them with notes.json."""
    # the TNG reader only exists on the TNG JupyterLab
    import illustris_python as il
    from PIL import Image
    work = lab_paths(cfg)["work"]
    out = work / "game_sharpness_test"
    out.mkdir(exist_ok=True)
    base = lab_paths(cfg)["base"]
    h, box = cfg["simulation"]["hubble_h"], cfg["simulation"]["box_size_ckpc_h"]
    clock = Clock(il.groupcat.loadHeader(base, DECISION))  # snapshot times and scale factors
    table = light_table(cfg, clock, work)
    rownum = load_rownum(cfg, DECISION)  # the row of each galaxy in the merger tree, at snapshot 78
    f, tree = open_tree(cfg)
    notes = {}
    for gid in ids:
        # the galaxy's main branch: its tree row at each snapshot
        rows, _ = branch(cfg, tree, int(rownum[gid]))
        row78 = rows[DECISION]
        a78 = 1 / (1 + cfg["simulation"]["initial_redshift"])  # scale factor at snapshot 78
        # stellar half-mass radius (type 4 = stars), in physical kpc
        r_half = float(tree["SubhaloHalfmassRadType"][row78][4]) * a78 / h
        # the rotation that shows the galaxy face-on
        rotation = face_on_rotation(base, DECISION, int(tree["SubfindID"][row78]),
                                    np.asarray(tree["SubhaloPos"][row78], dtype=np.float64), box, a78, h, r_half)
        # the width used by the current films
        old_width, _, radius = views_of({"half_mass_radius_stars_kpc": r_half})
        new_width = max(15.0, VIEW_WIDTH * r_half)
        shape = (540, 960)
        old_extent = (old_width, old_width * 9 / 16)
        new_extent = (new_width, new_width * 9 / 16)
        notes[gid] = {"r_half_kpc": round(r_half, 2), "old_width_kpc": old_width, "new_width_kpc": round(new_width, 1)}
        for snap in (DECISION, LAST):
            # the gas cells and stars around the galaxy, already rotated face-on
            gas, stars, info = read_snapshot(cfg, snap, rows[snap], tree, rotation, max(radius, new_width), clock, table)
            # A: current film look (log colour range of the films)
            lo, hi = GAS_STORE
            levels = lo + (hi - lo) * np.arange(256) / 255  # the 256 stored levels of log density
            # the colour of each level
            lut = (magma((levels - GAS_SHOW[0]) / (GAS_SHOW[1] - GAS_SHOW[0])) * 255).astype(np.uint8)
            a = lut[gas_to_uint8(gas_surface_density(gas, 0.0, old_extent, shape))]
            # B: new framing and smoothing, gas only
            b_rgb, _ = gas_new(gas, new_extent, shape)
            # C: stars as the main view, gas as a soft glow on top (screen blend)
            st = stars_new(stars, new_extent, shape)
            c_rgb = 1 - (1 - st) * (1 - 0.35 * b_rgb)
            panels = [a, (b_rgb * 255).astype(np.uint8), (np.clip(c_rgb, 0, 1) * 255).astype(np.uint8)]
            for name, p in zip(["A_current", "B_new_gas", "C_new_stars_gas"], panels):
                Image.fromarray(p).save(out / f"{gid}_{snap}_{name}.png")
            Image.fromarray(np.concatenate(panels, axis=1)).save(out / f"{gid}_{snap}.png")
            print(f"{gid} snap {snap}: done", flush=True)
    f.close()
    (out / "notes.json").write_text(json.dumps(notes, indent=1))


# =====================================================================
# 5. RUNNING THE SCRIPT
# =====================================================================
# Run from the repository root on the Lab: python -m src.game_sharpness_test --ids ...
def main():
    """Read the galaxy ids from the command line and run the test."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ids", type=int, nargs="+", required=True)
    run(load_config(), parser.parse_args().ids)


if __name__ == "__main__":
    main()
