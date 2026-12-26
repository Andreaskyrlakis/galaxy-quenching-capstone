"""Physics maps of the gas around a galaxy: temperature, entropy, cooling time, radial velocity and more.

The particle reading runs only in the TNG JupyterLab; the formulas and the projection run anywhere
(tests). The maps are saved as small .npz files; the figures and films are drawn from them by
src/physics_figures.py on any computer.

Gas properties of one cell (cgs units; Nelson et al. 2018 / TNG data documentation conventions)
-------------------------------------------------------------------------------------------------
  u      = InternalEnergy x 1e10                          specific thermal energy [erg/g]
  rho    = Density x 1e10 Msun/h / (ckpc/h)^3 x h^2 / a^3  physical mass density [g/cm^3]
  x_e    = ElectronAbundance                              electrons per hydrogen atom
  mu     = 4 m_p / (1 + 3 X_H + 4 X_H x_e)                mean particle mass, X_H = 0.76
  T      = (gamma - 1) u mu / k_B                         temperature [K], gamma = 5/3
  n_H    = X_H rho / m_p ;  n_e = x_e n_H                 hydrogen and electron densities [cm^-3]
  P/k_B  = (gamma - 1) rho u / k_B                        thermal pressure [K cm^-3]
  K      = k_B T / n_e^(2/3)                              entropy [keV cm^2]
  t_cool = rho u / (n_H^2 |Lambda|)                       cooling time [Gyr], Lambda = GFM_CoolingRate
                                                          (net rate / n_H^2, erg cm^3 / s; < 0 = cooling)
  Z      = GFM_Metallicity / 0.0127                       metallicity in solar units
  v_r    = (v - v_galaxy) . r_hat + H(z) |r|              radial velocity [km/s], > 0 = outflow

Star-forming cells follow the simulation's effective equation of state, so their u is not a real
temperature. As in TNG papers, they are given the temperature of their cold phase (10^3 K) for the
temperature and entropy maps, and left out of the cooling-time map. Cells that heat (Lambda >= 0)
are also left out of the cooling-time map. GFM_CoolingRate exists only in the full snapshots
(72, 78, 84, 91, 99), so cooling-time maps exist only there.

Maps: every quantity is a mass-weighted mean along the line of sight (of log10 of the quantity,
except the velocity), through a cube as deep as the view is wide, with Gaussian kernels of
0.8 x the cell radius. Surface densities (stars, young stars, star formation) are plain sums.

Usage, from the repository root inside the TNG JupyterLab:
    python -m src.tng_physics_render --report               # the report pair(s) at 78 and 84
    nohup python -m src.tng_physics_render --film > physics_film.log 2>&1 &
    nohup python -m src.tng_physics_render --group > physics_group.log 2>&1 &
    python -m src.tng_physics_render --pack                 # one zip of all maps for the PC
Every (galaxy, snapshot) is saved as soon as it is done and skipped when it exists, so a stopped run resumes.
"""
import argparse
import json
import time
from pathlib import Path

import numpy as np

# ---------------------------------------------------------------- constants (cgs)
X_H = 0.76
GAMMA = 5.0 / 3.0
K_B = 1.380649e-16
M_P = 1.672622e-24
KEV = 1.602177e-9
MSUN = 1.98847e33
KPC = 3.085678e21
GYR = 3.15576e16
Z_SUN = 0.0127                      # solar metal mass fraction used by TNG (Asplund et al. 2009)
T_COLD_SF = 1.0e3                   # cold-phase temperature given to star-forming cells
YOUNG_MYR = 100.0                   # "young stars" in the stars panel

FULL_SNAPS = (72, 78, 84, 91, 99)   # snapshots with every gas field (cooling rate, magnetic field)
FILM_FIRST, FILM_LAST = 72, 91
REPORT_SNAPS = (78, 84)
GAS_KERNEL = 0.8

# report pairs: (quenches, keeps forming) from data/game/game_galaxies.csv, same box of the game
REPORT_PAIRS = {
    "satellite": (224668, 174285),  # small, little gas, quiet, orbiting a bigger galaxy
    "wind": (391061, 451408),       # large, little gas, black-hole wind blowing, alone
}
FILM_GALAXIES = (224668, 174285, 391061)
GROUP_SATELLITE = 224668             # the satellite whose host group is drawn

GAS_FIELDS = ["Coordinates", "Masses", "Density", "InternalEnergy", "ElectronAbundance",
              "StarFormationRate", "GFM_Metallicity", "Velocities"]
STAR_FIELDS = ["Coordinates", "Masses", "GFM_StellarFormationTime"]
TREE_FIELDS = ["SubhaloID", "DescendantID", "FirstProgenitorID", "NextProgenitorID", "SnapNum", "SubfindID",
               "SubhaloGrNr", "SubhaloPos", "SubhaloVel", "SubhaloHalfmassRadType", "SubhaloMassType",
               "SubhaloSFR", "SubhaloBHMass", "Group_M_Crit200", "FirstSubhaloInFOFGroupID"]

# names of the mass-weighted maps (log10 of the quantity unless said otherwise)
WEIGHTED = ["temperature", "entropy", "density", "pressure", "metallicity", "radial_velocity"]


# ---------------------------------------------------------------- formulas (no simulation needed)

def gas_properties(u_code, density_code, x_e, a, h, cooling_rate=None, sfr=None, metallicity=None):
    """Physical properties of gas cells from the snapshot fields. Returns a dict of arrays (cgs, see the top)."""
    u = np.asarray(u_code, dtype=np.float64) * 1e10
    rho = np.asarray(density_code, dtype=np.float64) * 1e10 * MSUN * h ** 2 / (KPC ** 3 * a ** 3)
    x_e = np.asarray(x_e, dtype=np.float64)
    mu = 4.0 / (1 + 3 * X_H + 4 * X_H * x_e) * M_P
    temperature = (GAMMA - 1) * u * mu / K_B
    n_h = X_H * rho / M_P
    n_e = x_e * n_h
    pressure = (GAMMA - 1) * rho * u / K_B                          # P / k_B [K cm^-3]
    star_forming = np.zeros(len(u), dtype=bool) if sfr is None else np.asarray(sfr) > 0
    t_shown = np.where(star_forming, T_COLD_SF, temperature)
    entropy = K_B * t_shown / np.maximum(n_e, 1e-30) ** (2 / 3) / KEV
    out = {"temperature": t_shown, "temperature_raw": temperature, "n_h": n_h, "density": n_h, "n_e": n_e,
           "pressure": pressure, "entropy": entropy, "star_forming": star_forming}
    if cooling_rate is not None:
        lam = np.asarray(cooling_rate, dtype=np.float64)
        cools = (lam < 0) & ~star_forming
        with np.errstate(divide="ignore", invalid="ignore"):
            t_cool = np.where(cools, rho * u / (n_h ** 2 * np.abs(lam)) / GYR, np.nan)
        out["cooling_time"] = t_cool
    if metallicity is not None:
        out["metallicity"] = np.maximum(np.asarray(metallicity, dtype=np.float64), 1e-8) / Z_SUN
    return out


def hubble(z, h, omega_m):
    """H(z) in km/s per kpc (flat LCDM)."""
    return 100 * h * np.sqrt(omega_m * (1 + z) ** 3 + 1 - omega_m) / 1000.0


def radial_velocity(pos_kpc, vel_kms, v_galaxy, hubble_kpc):
    """(v - v_galaxy) . r_hat + H |r| for positions relative to the galaxy (physical kpc, km/s)."""
    r = np.linalg.norm(pos_kpc, axis=1)
    r_hat = pos_kpc / np.maximum(r, 1e-6)[:, None]
    return np.einsum("ij,ij->i", vel_kms - v_galaxy, r_hat) + hubble_kpc * r


def rotate_view(points, angle):
    """Turn disc-frame vectors about the disc x axis: angle 0 = face-on, pi/2 = edge-on. Returns screen x, y, depth."""
    c, s = np.cos(angle), np.sin(angle)
    return points[:, 0], points[:, 1] * c - points[:, 2] * s, points[:, 1] * s + points[:, 2] * c


def splat(x, y, sigma, weights, extent, shape, max_down=16):
    """Gaussian splatting of particles onto a grid (same method as the game renders, src/tng_game_render.py).

    Kept here (copied) so that this module has no import of the game renderer: tests run without it.
    """
    from scipy.ndimage import gaussian_filter, zoom
    rows, cols = shape
    width, height = extent
    px = width / cols
    out = np.zeros((len(weights), rows, cols))
    if len(x) == 0:
        return out
    s = sigma / px
    edges = [0, 0.6, 1.2, 2.4, 4.8, 9.6, 19.2, 38.4, 76.8, np.inf]
    for lo, hi in zip(edges[:-1], edges[1:]):
        sel = (s >= lo) & (s < hi)
        if not sel.any():
            continue
        rep = float(np.median(s[sel]))
        d = 1
        while rep / d > 2.4 and d < max_down and rows % (2 * d) == 0 and cols % (2 * d) == 0:
            d *= 2
        r, c = rows // d, cols // d
        ix = np.clip(((x[sel] + width / 2) / (width / c)).astype(np.int64), 0, c - 1)
        iy = np.clip(((y[sel] + height / 2) / (height / r)).astype(np.int64), 0, r - 1)
        idx = iy * c + ix
        for j in range(len(weights)):
            grid = np.bincount(idx, weights=weights[j][sel], minlength=r * c).reshape(r, c)
            if rep / d > 0.3:
                grid = gaussian_filter(grid, rep / d, mode="constant", truncate=3.0)
            if d > 1:
                grid = zoom(grid, d, order=1, grid_mode=True, mode="nearest") / (d * d)
            out[j] += grid
    return out


def project_maps(gas, stars, extent, shape, angle, depth=None, arrows=24, min_column=1e3):
    """All maps of one view. gas / stars: dicts of per-particle arrays in the view frame (kpc, km/s).

    gas keys: pos, vel (relative to the galaxy), mass, sigma, sfr, and the property arrays of
    gas_properties plus 'radial_velocity'. Returns a dict of float32 maps (row 0 = top) and the
    arrow grid (in-plane mass-weighted velocity).
    """
    width, height = extent
    depth = width if depth is None else depth
    pixel_area = (width / shape[1]) * (height / shape[0])
    out = {}
    x, y, z = rotate_view(gas["pos"], angle)
    keep = (np.abs(x) < width / 2) & (np.abs(y) < height / 2) & (np.abs(z) < depth / 2)
    x, y = x[keep], y[keep]
    m = gas["mass"][keep]
    sig = gas["sigma"][keep]
    weights = [m, gas["sfr"][keep]]
    for name in WEIGHTED:
        value = gas[name][keep]
        weights.append(m * (value if name == "radial_velocity" else np.log10(np.maximum(value, 1e-30))))
    has_cool = "cooling_time" in gas
    if has_cool:
        tc = gas["cooling_time"][keep]
        ok = np.isfinite(tc)
        m_cool = np.where(ok, m, 0.0)
        weights += [m_cool, m_cool * np.log10(np.where(ok, tc, 1.0))]
    sums = splat(x, y, sig, weights, extent, shape)
    column = sums[0] / pixel_area                                          # Msun / kpc^2
    filled = column > min_column
    out["gas_column"] = column
    out["sfr_column"] = sums[1] / pixel_area
    for i, name in enumerate(WEIGHTED):
        out[name] = np.where(filled, sums[2 + i] / np.maximum(sums[0], 1e-30), np.nan)
    if has_cool:
        cool_col = sums[-2] / pixel_area
        out["cooling_time"] = np.where(cool_col > min_column, sums[-1] / np.maximum(sums[-2], 1e-30), np.nan)
    # stars: all and young
    sx, sy, sz = rotate_view(stars["pos"], angle)
    sk = (np.abs(sx) < width / 2) & (np.abs(sy) < height / 2) & (np.abs(sz) < depth / 2)
    young = stars["age_myr"][sk] < YOUNG_MYR
    st = splat(sx[sk], sy[sk], stars["sigma"][sk], [stars["mass"][sk], stars["mass"][sk] * young], extent, shape)
    out["stars_column"], out["young_stars_column"] = st[0] / pixel_area, st[1] / pixel_area
    out = {k: np.flipud(v).astype(np.float32) for k, v in out.items()}
    # arrows: mass-weighted in-plane velocity on a coarse grid (row 0 = top)
    vx, vy, _ = rotate_view(gas["vel"][keep], angle)
    nx = arrows
    ny = max(1, int(round(arrows * height / width)))
    bins = [np.linspace(-width / 2, width / 2, nx + 1), np.linspace(-height / 2, height / 2, ny + 1)]
    mm, _, _ = np.histogram2d(x, y, bins=bins, weights=m)
    mvx, _, _ = np.histogram2d(x, y, bins=bins, weights=m * vx)
    mvy, _, _ = np.histogram2d(x, y, bins=bins, weights=m * vy)
    cell_area = (width / nx) * (height / ny)
    with np.errstate(invalid="ignore", divide="ignore"):
        ax = np.where(mm / cell_area > min_column, mvx / mm, np.nan).T[::-1]
        ay = np.where(mm / cell_area > min_column, mvy / mm, np.nan).T[::-1]
    out["arrow_vx"], out["arrow_vy"] = ax.astype(np.float32), ay.astype(np.float32)
    return out


# ---------------------------------------------------------------- reading (TNG JupyterLab only)

class Reader:
    """Reads the gas and stars around a point at one snapshot, from the host FoF group and its neighbours."""

    def __init__(self, cfg):
        import illustris_python as il
        from astropy.cosmology import FlatLambdaCDM
        from src.tng_extraction import lab_paths
        self.il = il
        self.base = lab_paths(cfg)["base"]
        self.h = cfg["simulation"]["hubble_h"]
        self.box = cfg["simulation"]["box_size_ckpc_h"]
        header = il.groupcat.loadHeader(self.base, 78)
        self.omega_m = header["Omega0"]
        self.cosmo = FlatLambdaCDM(H0=100 * self.h, Om0=self.omega_m)
        self._groups = {}

    def header(self, snap):
        h5 = self.il.groupcat.loadHeader(self.base, snap)
        z = float(h5["Redshift"])
        return z, 1 / (1 + z)

    def groups(self, snap):
        if snap not in self._groups:
            self._groups = {snap: self.il.groupcat.loadHalos(
                self.base, snap, fields=["GroupPos", "GroupVel", "Group_R_Crit200", "Group_M_Crit200", "GroupLenType"])}
        return self._groups[snap]

    def periodic(self, d):
        return d - self.box * np.round(d / self.box)

    def nearby_groups(self, snap, centre, radius_kpc, host, a, max_groups=80):
        """Host group first, then FoF groups with gas whose R200 sphere reaches the view (closest first)."""
        g = self.groups(snap)
        d = np.linalg.norm(self.periodic(g["GroupPos"] - centre), axis=1) * a / self.h
        reach = d - 2 * g["Group_R_Crit200"] * a / self.h
        sel = np.flatnonzero((reach < radius_kpc) & (g["GroupLenType"][:, 0] > 0))
        sel = sel[np.argsort(d[sel])]
        sel = [int(i) for i in sel if i != host][:max_groups]
        return [int(host)] + sel

    def particles(self, snap, centre, radius_kpc, host, rotation, v_ref, with_ids=False):
        """Gas and stars within radius_kpc of centre (code units), in the frame given by rotation (rows = axes).

        v_ref: velocity of the frame (km/s, peculiar). Positions in physical kpc; velocities peculiar km/s.
        """
        z, a = self.header(snap)
        full = snap in FULL_SNAPS
        fields = GAS_FIELDS + (["GFM_CoolingRate"] if full else []) + (["ParticleIDs"] if with_ids else [])
        blocks, star_blocks = [], []
        for grp in self.nearby_groups(snap, centre, radius_kpc, host, a):
            gas = self.il.snapshot.loadHalo(self.base, snap, grp, "gas", fields=fields)
            if gas["count"] > 0:
                pos = self.periodic(gas["Coordinates"].astype(np.float64) - centre) * a / self.h
                keep = np.einsum("ij,ij->i", pos, pos) < radius_kpc ** 2
                if keep.any():
                    blocks.append({k: (pos[keep] if k == "Coordinates" else gas[k][keep]) for k in fields})
            st = self.il.snapshot.loadHalo(self.base, snap, grp, "stars", fields=STAR_FIELDS)
            if st["count"] > 0:
                real = st["GFM_StellarFormationTime"] > 0
                pos = self.periodic(st["Coordinates"][real].astype(np.float64) - centre) * a / self.h
                keep = np.einsum("ij,ij->i", pos, pos) < radius_kpc ** 2
                if keep.any():
                    star_blocks.append({"pos": pos[keep], "mass": st["Masses"][real][keep],
                                        "born": st["GFM_StellarFormationTime"][real][keep]})
        gas = {k: np.concatenate([b[k] for b in blocks]) for k in fields} if blocks else None
        if gas is None:
            raise RuntimeError(f"no gas within {radius_kpc} kpc at snapshot {snap}")
        props = gas_properties(gas["InternalEnergy"], gas["Density"], gas["ElectronAbundance"], a, self.h,
                               gas.get("GFM_CoolingRate"), gas["StarFormationRate"], gas["GFM_Metallicity"])
        pos = gas["Coordinates"]
        vel = gas["Velocities"].astype(np.float64) * np.sqrt(a) - v_ref
        volume = gas["Masses"].astype(np.float64) / gas["Density"]                     # (ckpc/h)^3
        cell_radius = (3 * volume / (4 * np.pi)) ** (1 / 3) * a / self.h
        out = {"pos": pos @ rotation.T, "vel": vel @ rotation.T,
               "mass": gas["Masses"].astype(np.float64) * 1e10 / self.h,
               "sigma": np.maximum(GAS_KERNEL * cell_radius, 0.1),
               "sfr": gas["StarFormationRate"].astype(np.float64),
               "radial_velocity": radial_velocity(pos, vel, 0.0, hubble(z, self.h, self.omega_m)), **props}
        if with_ids:
            out["ids"] = gas["ParticleIDs"]
        if star_blocks:
            sp = np.concatenate([b["pos"] for b in star_blocks])
            born = np.concatenate([b["born"] for b in star_blocks])
            grid_a = np.linspace(0.01, 1.0, 2000)
            grid_t = self.cosmo.age(1 / grid_a - 1).value
            age = np.interp(a, grid_a, grid_t) - np.interp(born, grid_a, grid_t)          # Gyr
            stars = {"pos": sp @ rotation.T, "mass": np.concatenate([b["mass"] for b in star_blocks]) * 1e10 / self.h,
                     "age_myr": age * 1e3}
        else:
            stars = {"pos": np.zeros((0, 3)), "mass": np.zeros(0), "age_myr": np.zeros(0)}
        stars["sigma"] = np.full(len(stars["mass"]), 0.5)      # fixed softening-sized kernel [kpc]
        return out, stars, {"redshift": z, "scale_factor": a}


def galaxy_branch(tree, start_row, first, last):
    """{snapshot: tree row} from first to last along the main progenitors and the descendants.

    Going forward stops at the last snapshot where the galaxy is still the main progenitor
    (after a merger into a bigger galaxy, the descendant is that bigger galaxy).
    """
    from src.tng_history import main_branch_rows
    rows = {s: int(r) for s, r in main_branch_rows(start_row, tree, first).items()}
    r = int(start_row)
    while int(tree["SnapNum"][r]) < last:
        desc = int(tree["DescendantID"][r])
        if desc == -1:
            break
        d = r + (desc - int(tree["SubhaloID"][r]))
        if int(tree["FirstProgenitorID"][d]) != int(tree["SubhaloID"][r]):
            break                                                   # merged into another galaxy
        r = d
        rows[int(tree["SnapNum"][r])] = r
    return {s: rows[s] for s in sorted(rows) if first <= s <= last}


def catalogue_info(tree, row, h, a):
    mt = tree["SubhaloMassType"][row]
    return {"stellar_mass": float(mt[4]) * 1e10 / h, "gas_mass": float(mt[0]) * 1e10 / h,
            "sfr": float(tree["SubhaloSFR"][row]), "bh_mass": float(tree["SubhaloBHMass"][row]) * 1e10 / h,
            "halo_m200c": float(tree["Group_M_Crit200"][row]) * 1e10 / h,
            "is_central": int(tree["FirstSubhaloInFOFGroupID"][row] == tree["SubhaloID"][row]),
            "half_mass_radius_kpc": float(tree["SubhaloHalfmassRadType"][row][4]) * a / h,
            "subfind_id": int(tree["SubfindID"][row]), "group": int(tree["SubhaloGrNr"][row])}


def save_maps(path, maps, meta):
    """Compressed npz plus a json header: log values and velocities as float16 (3 significant digits, enough
    for colour maps), surface densities ('_column', up to 1e10) as float32."""
    np.savez_compressed(path, **{k: v.astype(np.float32 if k.endswith("_column") else np.float16)
                                 for k, v in maps.items()},
                        meta=np.array(json.dumps(meta)))


# ---------------------------------------------------------------- jobs

def view_width(r_half):
    """Galaxy views: about 25 stellar half-mass radii, rounded, between 80 and 400 kpc."""
    return float(np.clip(np.round(25 * r_half / 20) * 20, 80, 400))


def galaxy_job(cfg, gids, snaps, shape, out_dir, width=None, angle=np.pi / 2):
    """Maps of each galaxy at each snapshot: edge-on view (disc axis up), frame fixed at snapshot 78."""
    from src.tng_extraction import load_rownum, open_tree
    from src.tng_game_render import face_on_rotation
    reader = Reader(cfg)
    rownum = load_rownum(cfg, 78)
    f, tree = open_tree(cfg)
    for name in TREE_FIELDS:
        if name not in tree:
            tree[name] = f[name]
    h = reader.h
    for gid in gids:
        t0 = time.time()
        gdir = Path(out_dir) / str(gid)
        gdir.mkdir(parents=True, exist_ok=True)
        rows = galaxy_branch(tree, int(rownum[gid]), min(snaps), max(snaps))
        row78 = rows[78]
        _, a78 = reader.header(78)
        info78 = catalogue_info(tree, row78, h, a78)
        w = width.get(gid) if isinstance(width, dict) else (width or view_width(info78["half_mass_radius_kpc"]))
        centre78 = np.asarray(tree["SubhaloPos"][row78], dtype=np.float64)
        rotation = face_on_rotation(reader.base, 78, info78["subfind_id"], centre78, reader.box, a78, h,
                                    info78["half_mass_radius_kpc"])
        for snap in snaps:
            path = gdir / f"{snap}.npz"
            if path.exists() or snap not in rows:
                continue
            row = rows[snap]
            z, a = reader.header(snap)
            centre = np.asarray(tree["SubhaloPos"][row], dtype=np.float64)
            v_gal = np.asarray(tree["SubhaloVel"][row], dtype=np.float64)
            gas, stars, hdr = reader.particles(snap, centre, w * 0.9, int(tree["SubhaloGrNr"][row]), rotation, v_gal)
            maps = project_maps(gas, stars, (w, w), shape, angle)
            meta = {"galaxy": int(gid), "snapshot": snap, **hdr, "width_kpc": w, "angle": angle,
                    "lookback_gyr": float(reader.cosmo.lookback_time(z).value),
                    "has_cooling_time": snap in FULL_SNAPS, "n_gas": int(len(gas["mass"])),
                    "n_stars": int(len(stars["mass"])), **catalogue_info(tree, row, h, a),
                    "star_forming_gas_share": float(gas["mass"][gas["star_forming"]].sum() / gas["mass"].sum())}
            save_maps(path, maps, meta)
            print(f"  {gid} snap {snap}: {len(gas['mass']):,} gas cells, {time.time() - t0:.0f} s", flush=True)
        (gdir / "rows.json").write_text(json.dumps({"rows": rows, "rotation": rotation.tolist(), "width_kpc": w}))
    f.close()


def group_job(cfg, gid, snaps, shape, out_dir, tag_snap=78):
    """The host group of a satellite: whole-group maps (box x-y plane), plus the satellite's own gas.

    The gas cells inside the satellite at tag_snap are recognised later by their ParticleIDs, so the
    'satellite gas' map shows where that gas went (stripped tail, or still inside). Centre and frame
    velocity: the host group's position and bulk velocity at each snapshot. Only gas of the host and
    nearby FoF groups is read (Reader), so diffuse gas outside all groups is missing at the frame edges.
    """
    from src.tng_extraction import load_rownum, open_tree
    reader = Reader(cfg)
    rownum = load_rownum(cfg, 78)
    f, tree = open_tree(cfg)
    for name in TREE_FIELDS:
        if name not in tree:
            tree[name] = f[name]
    h = reader.h
    rows = galaxy_branch(tree, int(rownum[gid]), min(snaps), max(snaps))
    gdir = Path(out_dir) / f"group_{gid}"
    gdir.mkdir(parents=True, exist_ok=True)
    ids_path = gdir / f"satellite_gas_ids_{tag_snap}.npy"
    if not ids_path.exists():
        sat = reader.il.snapshot.loadSubhalo(reader.base, tag_snap, int(tree["SubfindID"][rows[tag_snap]]), "gas",
                                             fields=["ParticleIDs"])
        np.save(ids_path, np.sort(sat) if sat is not None and not isinstance(sat, dict) else np.zeros(0, np.uint64))
    tagged = np.load(ids_path)
    host84 = int(tree["SubhaloGrNr"][rows[84]])
    # frame: fixed for all snapshots, holding the host centre and the satellite at every snapshot
    # (the satellite can sit beyond R200c); R200c of the host at 84 sets the margins
    _, a84 = reader.header(84)
    r200 = float(reader.groups(84)["Group_R_Crit200"][host84]) * a84 / h
    sat_xy = []
    for snap in snaps:
        if snap in rows:
            _, a_s = reader.header(snap)
            host_s = int(tree["SubhaloGrNr"][rows[snap]])
            d = reader.periodic(np.asarray(tree["SubhaloPos"][rows[snap]], dtype=np.float64)
                                - np.asarray(reader.groups(snap)["GroupPos"][host_s], dtype=np.float64)) * a_s / h
            sat_xy.append(d[:2])
    sat_xy = np.vstack(sat_xy)
    lo = np.minimum(-1.15 * r200, sat_xy.min(0) - 0.4 * r200)      # whole R200c circle of the host, and the
    hi = np.maximum(1.15 * r200, sat_xy.max(0) + 0.4 * r200)       # satellite with 0.4 R200c around it
    offset = np.append((lo + hi) / 2, 0.0)                       # view centre relative to the host centre
    aspect = shape[1] / shape[0]
    width = float(np.ceil(max(hi[1] - lo[1], (hi[0] - lo[0]) / aspect, 2.4 * r200) / 50) * 50)   # frame height
    for snap in snaps:
        path = gdir / f"{snap}.npz"
        if path.exists() or snap not in rows:
            continue
        t0 = time.time()
        z, a = reader.header(snap)
        g = reader.groups(snap)
        host = int(tree["SubhaloGrNr"][rows[snap]])
        host_centre = np.asarray(g["GroupPos"][host], dtype=np.float64)
        centre = host_centre + offset * h / a                    # comoving kpc/h
        v_host = np.asarray(g["GroupVel"][host], dtype=np.float64) / a          # GroupVel is in km/s/a
        ext = (width * aspect, width)
        radius = 0.5 * np.hypot(*ext)
        gas, stars, hdr = reader.particles(snap, centre, radius, host, np.eye(3), v_host, with_ids=True)
        is_tagged = np.isin(gas["ids"], tagged, assume_unique=False)
        gas["radial_velocity"] = gas["vel"][:, 2]                 # here: line-of-sight velocity (towards -z = to us)
        maps = project_maps(gas, stars, ext, shape, 0.0, depth=width, arrows=32)
        sat_gas = {k: v[is_tagged] for k, v in gas.items() if isinstance(v, np.ndarray) and len(v) == len(is_tagged)}
        x, y, zz = rotate_view(sat_gas["pos"], 0.0)
        sk = (np.abs(x) < ext[0] / 2) & (np.abs(y) < ext[1] / 2) & (np.abs(zz) < width / 2)
        pix = (ext[0] / shape[1]) * (ext[1] / shape[0])
        maps["satellite_gas_column"] = np.flipud(splat(x[sk], y[sk], sat_gas["sigma"][sk], [sat_gas["mass"][sk]],
                                                       ext, shape)[0] / pix).astype(np.float32)
        sat_pos = reader.periodic(np.asarray(tree["SubhaloPos"][rows[snap]], dtype=np.float64) - centre) * a / h
        meta = {"satellite": int(gid), "snapshot": snap, **hdr, "extent_kpc": list(ext), "host_group": host,
                "host_xy_kpc": [float(-offset[0]), float(-offset[1])],          # host centre in the image frame
                "host_m200c": float(g["Group_M_Crit200"][host]) * 1e10 / h,
                "host_r200c_kpc": float(g["Group_R_Crit200"][host]) * a / h,
                "lookback_gyr": float(reader.cosmo.lookback_time(z).value),
                "satellite_xy_kpc": [float(sat_pos[0]), float(sat_pos[1])],
                "tagged_cells_at_tag_snap": int(len(tagged)), "tagged_cells_found": int(is_tagged.sum()),
                "tagged_gas_mass": float(sat_gas["mass"].sum()), "tag_snapshot": tag_snap,
                "velocity_map": "line-of-sight velocity relative to the host group (+ = away from us)",
                **catalogue_info(tree, rows[snap], h, a)}
        save_maps(path, maps, meta)
        print(f"  group of {gid} snap {snap}: {len(gas['mass']):,} gas cells, {is_tagged.sum():,} tagged, "
              f"{time.time() - t0:.0f} s", flush=True)
    f.close()


def pack(out_dir):
    import zipfile
    root = Path(out_dir)
    target = root.parent / "physics_maps.zip"
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_STORED) as z:
        for p in sorted(root.rglob("*")):
            if p.is_file() and p.suffix in (".npz", ".json"):
                z.write(p, p.relative_to(root.parent))
    print(f"{target}: {target.stat().st_size / 1e6:.0f} MB", flush=True)


def main():
    from src.config import load_config
    from src.tng_extraction import lab_paths
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--report", action="store_true")
    mode.add_argument("--film", action="store_true")
    mode.add_argument("--group", action="store_true")
    mode.add_argument("--pack", action="store_true")
    mode.add_argument("--compose", action="store_true", help="films (and group stills) from the saved maps")
    parser.add_argument("--ids", type=int, nargs="*")
    parser.add_argument("--snaps", type=int, nargs="*")
    args = parser.parse_args()
    cfg = load_config()
    out = lab_paths(cfg)["work"] / "physics_maps"
    if args.report:
        ids = args.ids or [g for pair in REPORT_PAIRS.values() for g in pair]
        galaxy_job(cfg, ids, list(args.snaps or REPORT_SNAPS), (600, 600), out / "report", width=pair_widths(cfg, ids))
    elif args.film:
        galaxy_job(cfg, args.ids or list(FILM_GALAXIES), list(args.snaps or range(FILM_FIRST, FILM_LAST + 1)),
                   (512, 512), out / "film")
    elif args.group:
        group_job(cfg, (args.ids or [GROUP_SATELLITE])[0], list(args.snaps or range(FILM_FIRST, FILM_LAST + 1)),
                  (1080, 1920), out / "group")
    elif args.compose:
        compose_all(out, args.ids)
    else:
        pack(out)


FILM_LABELS = {
    224668: "galaxy 224668: a satellite that loses its gas",
    174285: "galaxy 174285: a satellite that keeps forming stars",
    391061: "galaxy 391061: a big central galaxy, black hole in wind mode",
}


def compose_all(out, ids=None):
    """Films of the galaxies whose maps are complete, then the group stills (needs matplotlib, Pillow, ffmpeg)."""
    from src import physics_figures as pf
    films = out / "films"
    films.mkdir(parents=True, exist_ok=True)
    for gid in ids or FILM_GALAXIES:
        gdir = out / "film" / str(gid)
        if not (gdir / "rows.json").exists():
            print(f"{gid}: maps not complete", flush=True)
            continue
        n = pf.compose_film(gdir, films / f"physics_{gid}.mp4", label=FILM_LABELS.get(gid, f"galaxy {gid}"),
                            poster=films / f"physics_{gid}_poster84.png")
        print(f"{gid}: film with {n} frames", flush=True)
    gdir = out / "group" / f"group_{GROUP_SATELLITE}"
    for snap in (78, 84):
        if (gdir / f"{snap}.npz").exists():
            for kind in ("temperature", "velocity"):
                pf.group_still(gdir, snap, films / f"group_{GROUP_SATELLITE}_{kind}_{snap}.png", kind)
            print(f"group still {snap}", flush=True)


def pair_widths(cfg, ids):
    """One view width per report pair: from the larger stellar half-mass radius of the two at 78."""
    from src.tng_extraction import load_rownum, open_tree
    rownum = load_rownum(cfg, 78)
    f, _ = open_tree(cfg)
    h = cfg["simulation"]["hubble_h"]
    a78 = 1 / (1 + cfg["simulation"]["initial_redshift"])
    r_half = {g: float(f["SubhaloHalfmassRadType"][int(rownum[g])][4]) * a78 / h for g in ids}
    f.close()
    widths = {}
    for pair in REPORT_PAIRS.values():
        w = view_width(max(r_half.get(g, 0) for g in pair))
        for g in pair:
            widths[g] = w
    return {g: widths.get(g, view_width(r_half[g])) for g in ids}


if __name__ == "__main__":
    main()
