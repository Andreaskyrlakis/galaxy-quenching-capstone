"""Two galleries from the training galaxies: mock stellar-light stamps and ram-pressure "jellyfish" satellites.

1. Stamps: face-on stellar light (g, r, i bands, from GFM_StellarPhotometrics, no dust) of galaxies that
   quenched between 78 and 84 and of galaxies that kept forming stars, matched in stellar mass at 78.
   60 kpc wide stamps at snapshots 84 and 78 (both are full snapshots, with photometry).
2. Jellyfish: satellites near the centre of groups with gas at 78. In the Lab, every candidate gets a
   cheap score from its own (bound) gas at 78 and 84: the distance between the centre of the gas and the
   centre of the stars, in stellar half-mass radii. The highest scores are drawn with all the gas around
   them (host group included), seen so that the satellite's motion through the group lies in the image.

Selection (any computer):  python -m src.tng_galleries --select
Lab jobs:                  python -m src.tng_galleries --stamps | --jelly-score | --jelly-maps [--ids ...]
"""
import argparse
import json
import time
from pathlib import Path

import numpy as np

STAMP_KPC, STAMP_PX = 60.0, 400
N_PER_CLASS = 12
JELLY_KPC, JELLY_PX = 120.0, 600
SUN_ABS_MAG = {"g": 5.11, "r": 4.65, "i": 4.53}
BAND_INDEX = {"g": 4, "r": 5, "i": 6}           # U, B, V, K, g, r, i, z in GFM_StellarPhotometrics
STAMP_I0, STAMP_IMAX = 3.0e6, 3.0e9             # same light scale as the game's stars view


# ---------------------------------------------------------------- selection (training galaxies only)

def training_table(project):
    import pandas as pd
    t = pd.read_csv(project / "data" / "processed" / "galaxies_prepared.csv")
    env = pd.read_csv(project / "data" / "raw" / "tng100_lab04_energy_environment_path.csv",
                      usecols=["initial_subfind_id", "status_path", "env_host_distance_r200"])
    t = t.merge(env, on="initial_subfind_id", how="left")
    return t[(t["set"] == "train") & (t["tracking_status"] == "ok")].reset_index(drop=True)


def select_stamps(train, n=N_PER_CLASS):
    """n quenchers at the quantiles of the quenchers' stellar mass, each with the active galaxy closest in mass.

    Galaxies whose descendant at 84 has less than half the stellar mass at 78 are left out (the tree
    followed a fragment, or the galaxy was torn apart: its stamp at 84 would not show the same galaxy).
    """
    kept = train[train["future_stellar_mass"] >= 0.5 * train["stellar_mass"]]
    q = kept[kept["quenched"] == 1].sort_values("log_mass")
    active = kept[kept["quenched"] == 0]
    used_q, used_a, rows = set(), set(), []
    for i in range(n):
        target = q["log_mass"].quantile((i + 0.5) / n)
        cand = q[~q["initial_subfind_id"].isin(used_q)]
        g = cand.iloc[(cand["log_mass"] - target).abs().argsort().iloc[0]]
        used_q.add(g["initial_subfind_id"])
        pool = active[~active["initial_subfind_id"].isin(used_a)]
        m = pool.iloc[(pool["log_mass"] - g["log_mass"]).abs().argsort().iloc[0]]
        used_a.add(m["initial_subfind_id"])
        for kind, row in [("quenched", g), ("active", m)]:
            rows.append({"pair": i, "kind": kind, "initial_subfind_id": int(row["initial_subfind_id"]),
                         "subfind_id_84": int(row["descendant_subfind_id"]), "log_mass": row["log_mass"],
                         "is_central": int(row["is_central"]), "log_ssfr_78": row["log_ssfr"],
                         "future_ssfr": row["future_ssfr"]})
    import pandas as pd
    return pd.DataFrame(rows)


def select_jelly_candidates(train):
    """Satellites inside R200c of a host above 10^12.5 Msun, with some gas at 78."""
    s = train[(train["is_central"] == 0) & (train["log_halo_mass"] >= 12.5)
              & (train["env_host_distance_r200"] < 1.0) & (train["log_gas_fraction"] > -0.5)]
    return s[["initial_subfind_id", "descendant_subfind_id", "initial_host_group_id", "log_mass",
              "log_gas_fraction", "log_halo_mass", "env_host_distance_r200", "quenched"]].rename(
        columns={"descendant_subfind_id": "subfind_id_84"}).reset_index(drop=True)


# ---------------------------------------------------------------- images (no simulation needed)

def light_to_rgb(g, r, i, i0=STAMP_I0, imax=STAMP_IMAX):
    """g, r, i surface brightness [Lsun/kpc^2] -> RGB (i red, r green, g blue), asinh stretch fixed for all."""
    total = (g + r + i) / 3
    scale = np.arcsinh(total / i0) / np.arcsinh(imax / i0)
    with np.errstate(invalid="ignore", divide="ignore"):
        factor = np.where(total > 0, scale / total, 0.0)
    rgb = np.stack([i * factor, r * factor, g * factor], axis=-1)
    peak = rgb.max(axis=-1, keepdims=True)
    rgb = np.where(peak > 1, rgb / peak, rgb)
    return np.round(np.clip(rgb, 0, 1) * 255).astype(np.uint8)


def band_luminosity(mags):
    """Solar luminosities in g, r, i from absolute magnitudes (columns as in GFM_StellarPhotometrics)."""
    return [10 ** (-0.4 * (mags[:, BAND_INDEX[b]] - SUN_ABS_MAG[b])) for b in "gri"]


def face_on(pos, vel, mass, r_half):
    """Rows: disc x, y, z axes; z along the angular momentum of the stars within 2 r_half."""
    inner = np.linalg.norm(pos, axis=1) < 2 * r_half
    if inner.sum() < 20:
        inner = np.ones(len(mass), dtype=bool)
    v0 = np.average(vel[inner], axis=0, weights=mass[inner])
    L = (mass[inner, None] * np.cross(pos[inner], vel[inner] - v0)).sum(axis=0)
    z = L / np.linalg.norm(L)
    helper = np.array([1.0, 0, 0]) if abs(z[0]) < 0.9 else np.array([0, 1.0, 0])
    x = np.cross(helper, z)
    x /= np.linalg.norm(x)
    return np.stack([x, np.cross(z, x), z])


def motion_frame(v_rel):
    """Rows: image x along the satellite's velocity through the host, image y perpendicular, z = line of sight."""
    x = v_rel / np.linalg.norm(v_rel)
    helper = np.array([0, 0, 1.0]) if abs(x[2]) < 0.9 else np.array([0, 1.0, 0])
    z = np.cross(x, helper)
    z /= np.linalg.norm(z)
    return np.stack([x, np.cross(z, x), z])


def gas_offset_score(gas_pos, gas_mass, r_half):
    """Distance of the gas centre of mass from the galaxy centre (subhalo position = 0), in r_half units."""
    if len(gas_mass) < 20 or r_half <= 0:
        return np.nan
    com = np.average(gas_pos, axis=0, weights=gas_mass)
    return float(np.linalg.norm(com) / r_half)


# ---------------------------------------------------------------- Lab jobs

def _lab(cfg):
    import illustris_python as il
    from src.tng_extraction import lab_paths
    return il, lab_paths(cfg)["base"], cfg["simulation"]["hubble_h"], cfg["simulation"]["box_size_ckpc_h"]


def _periodic(d, box):
    return d - box * np.round(d / box)


def stamps_job(cfg, selection, out_dir):
    from src.tng_physics_render import splat
    il, base, h, box = _lab(cfg)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for _, row in selection.iterrows():
        for snap, sid in [(84, int(row["subfind_id_84"])), (78, int(row["initial_subfind_id"]))]:
            path = out_dir / f"{int(row['initial_subfind_id'])}_{snap}.png"
            if path.exists():
                continue
            a = 1 / (1 + float(il.groupcat.loadHeader(base, snap)["Redshift"]))
            sub = il.groupcat.loadSingle(base, snap, subhaloID=sid)
            st = il.snapshot.loadSubhalo(base, snap, sid, "stars",
                                         fields=["Coordinates", "Velocities", "Masses", "GFM_StellarFormationTime",
                                                 "GFM_StellarPhotometrics", "StellarHsml"])
            real = st["GFM_StellarFormationTime"] > 0
            pos = _periodic(st["Coordinates"][real] - sub["SubhaloPos"], box) * a / h
            vel = st["Velocities"][real] * np.sqrt(a)
            mass = st["Masses"][real].astype(np.float64)
            r_half = float(sub["SubhaloHalfmassRadType"][4]) * a / h
            rot = face_on(pos, vel, mass, r_half)
            p = pos @ rot.T
            keep = (np.abs(p[:, 0]) < STAMP_KPC / 2) & (np.abs(p[:, 1]) < STAMP_KPC / 2)
            L = band_luminosity(st["GFM_StellarPhotometrics"][real][keep])
            sigma = np.maximum(0.4 * st["StellarHsml"][real][keep] * a / h, 0.1)
            maps = splat(p[keep, 0], p[keep, 1], sigma, L, (STAMP_KPC, STAMP_KPC), (STAMP_PX, STAMP_PX))
            maps = np.flip(maps / (STAMP_KPC / STAMP_PX) ** 2, axis=1)
            from PIL import Image
            Image.fromarray(np.flipud(light_to_rgb(*maps))).save(path)
            (out_dir / f"{int(row['initial_subfind_id'])}_{snap}.json").write_text(json.dumps({
                "snapshot": snap, "subfind_id": sid, "stellar_mass": float(sub["SubhaloMassType"][4]) * 1e10 / h,
                "sfr": float(sub["SubhaloSFR"]), "r_half_kpc": r_half, "n_stars": int(keep.sum())}))
            print(f"  stamp {row['initial_subfind_id']} at {snap}", flush=True)


def jelly_score_job(cfg, cands, out_csv):
    import pandas as pd
    il, base, h, box = _lab(cfg)
    done = pd.read_csv(out_csv) if Path(out_csv).exists() else pd.DataFrame()
    rows = done.to_dict("records")
    seen = set(done["initial_subfind_id"]) if len(done) else set()
    t0 = time.time()
    for k, (_, c) in enumerate(cands.iterrows()):
        if c["initial_subfind_id"] in seen:
            continue
        rec = {"initial_subfind_id": int(c["initial_subfind_id"])}
        for snap, sid in [(78, int(c["initial_subfind_id"])), (84, int(c["subfind_id_84"]))]:
            a = 1 / (1 + float(il.groupcat.loadHeader(base, snap)["Redshift"]))
            sub = il.groupcat.loadSingle(base, snap, subhaloID=sid)
            gas = il.snapshot.loadSubhalo(base, snap, sid, "gas", fields=["Coordinates", "Masses"])
            r_half = float(sub["SubhaloHalfmassRadType"][4]) * a / h
            if gas["count"] > 0:
                pos = _periodic(gas["Coordinates"] - sub["SubhaloPos"], box) * a / h
                rec[f"score_{snap}"] = gas_offset_score(pos, gas["Masses"].astype(np.float64), r_half)
                rec[f"n_gas_{snap}"] = int(gas["count"])
            else:
                rec[f"score_{snap}"], rec[f"n_gas_{snap}"] = np.nan, 0
            first = il.groupcat.loadSingle(base, snap, haloID=int(sub["SubhaloGrNr"]))["GroupFirstSub"]
            rec[f"is_central_{snap}"] = int(first == sid)
        rows.append(rec)
        if k % 25 == 0:
            pd.DataFrame(rows).to_csv(out_csv, index=False)
            print(f"  {k}/{len(cands)} scored ({time.time() - t0:.0f} s)", flush=True)
    pd.DataFrame(rows).to_csv(out_csv, index=False)


def jelly_maps_job(cfg, picks, out_dir):
    """Gas around each chosen satellite (host group gas included), image x along its motion through the host."""
    from src.tng_physics_render import Reader, project_maps, save_maps
    il, base, h, box = _lab(cfg)
    reader = Reader(cfg)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for _, p in picks.iterrows():
        snap = int(p["snapshot"])
        sid = int(p["initial_subfind_id"] if snap == 78 else p["subfind_id_84"])
        path = out_dir / f"{int(p['initial_subfind_id'])}_{snap}.npz"
        if path.exists():
            continue
        z, a = reader.header(snap)
        sub = il.groupcat.loadSingle(base, snap, subhaloID=sid)
        host = int(sub["SubhaloGrNr"])
        grp = il.groupcat.loadSingle(base, snap, haloID=host)
        v_rel = np.asarray(sub["SubhaloVel"], dtype=np.float64) - np.asarray(grp["GroupVel"]) / a
        rot = motion_frame(v_rel)
        gas, stars, hdr = reader.particles(snap, np.asarray(sub["SubhaloPos"], dtype=np.float64), JELLY_KPC * 0.75,
                                           host, rot, np.asarray(sub["SubhaloVel"], dtype=np.float64))
        maps = project_maps(gas, stars, (JELLY_KPC, JELLY_KPC), (JELLY_PX, JELLY_PX), 0.0, depth=JELLY_KPC)
        host_offset = _periodic(np.asarray(grp["GroupPos"]) - sub["SubhaloPos"], box) * a / h @ rot.T
        meta = {"initial_subfind_id": int(p["initial_subfind_id"]), "snapshot": snap, "subfind_id": sid, **hdr,
                "width_kpc": JELLY_KPC, "speed_through_host_kms": float(np.linalg.norm(v_rel)),
                "host_m200c": float(grp["Group_M_Crit200"]) * 1e10 / h,
                "host_r200c_kpc": float(grp["Group_R_Crit200"]) * a / h,
                "host_centre_in_image_kpc": [float(host_offset[0]), float(host_offset[1])],
                "host_distance_kpc": float(np.linalg.norm(host_offset)),
                "stellar_mass": float(sub["SubhaloMassType"][4]) * 1e10 / h, "sfr": float(sub["SubhaloSFR"]),
                "quenched": int(p["quenched"])}
        save_maps(path, maps, meta)
        print(f"  jellyfish map {p['initial_subfind_id']} at {snap}", flush=True)


def main():
    import pandas as pd
    from src.config import load_config, repo_path
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group(required=True)
    for m in ["select", "stamps", "jelly-score", "jelly-maps"]:
        mode.add_argument(f"--{m}", action="store_true")
    args = parser.parse_args()
    cfg = load_config()
    sel_dir = Path(repo_path("data/physics"))
    if args.select:
        train = training_table(Path(repo_path(".")))
        sel_dir.mkdir(parents=True, exist_ok=True)
        stamps = select_stamps(train)
        stamps.to_csv(sel_dir / "gallery_stamps_selection.csv", index=False)
        cands = select_jelly_candidates(train)
        cands.to_csv(sel_dir / "jellyfish_candidates.csv", index=False)
        print(f"{len(stamps)} stamps, {len(cands)} jellyfish candidates")
        return
    from src.tng_extraction import lab_paths
    work = lab_paths(cfg)["work"] / "physics_maps"
    if args.stamps:
        stamps_job(cfg, pd.read_csv(sel_dir / "gallery_stamps_selection.csv"), work / "stamps")
    elif args.jelly_score:
        jelly_score_job(cfg, pd.read_csv(sel_dir / "jellyfish_candidates.csv"), work / "jellyfish_scores.csv")
    else:
        jelly_maps_job(cfg, pd.read_csv(sel_dir / "jellyfish_picks.csv"), work / "jellyfish")


if __name__ == "__main__":
    main()
