"""Build the galaxy table (snapshot 78 properties + snapshot 84 descendant) in the TNG JupyterLab.

This is the only part of the project that needs the IllustrisTNG servers: the
SubLink merger trees (443 GB) exist only there. Everything after this step runs
in Nuvolos from the small CSV this module writes.

Usage, from the repository root inside the TNG JupyterLab:
    python -m src.tng_extraction --inspect     # file metadata only, reads no data rows
    python -m src.tng_extraction --validate    # re-trace the 14 known pairs, writes nothing
    python -m src.tng_extraction --full        # whole sample; refuses until sign-off is recorded

Units: TNG stores masses in 1e10 Msun/h and lengths in comoving kpc/h. The table
is written in physical units (Msun, Msun/yr, physical kpc) so that nobody
downstream needs to know the TNG conventions.
"""
import argparse
import json
import os
import platform
import sys
import time
from pathlib import Path

import numpy as np

from src.config import load_config, repo_path

# Group-catalog fields read at each snapshot (never the whole catalog).
SUBHALO_FIELDS_INITIAL = [
    "SubhaloFlag", "SubhaloMassType", "SubhaloLenType", "SubhaloSFR", "SubhaloSFRinRad",
    "SubhaloBHMass", "SubhaloBHMdot", "SubhaloGrNr", "SubhaloHalfmassRadType", "SubhaloPos",
]
GROUP_FIELDS_INITIAL = ["Group_M_Crit200", "GroupFirstSub"]
SUBHALO_FIELDS_TARGET = ["SubhaloFlag", "SubhaloMassType", "SubhaloSFR", "SubhaloSFRinRad"]

# SubLink columns needed to follow a galaxy forward in time.
TREE_FIELDS = ["SubhaloID", "DescendantID", "FirstProgenitorID", "SnapNum", "SubfindID"]

PART_GAS, PART_STARS = 0, 4
BHMDOT_TO_MSUN_PER_YR = 1e10 / 0.978e9  # (1e10 Msun/h) / (0.978 Gyr/h); h cancels (TNG specifications page)


# ---------------------------------------------------------------- unit conversions

def mass_to_msun(mass_code, h):
    """1e10 Msun/h -> Msun."""
    return np.asarray(mass_code, dtype=np.float64) * 1e10 / h


def bh_accretion_to_msun_per_yr(mdot_code):
    """(1e10 Msun/h)/(0.978 Gyr/h) -> Msun/yr."""
    return np.asarray(mdot_code, dtype=np.float64) * BHMDOT_TO_MSUN_PER_YR


def length_to_physical_kpc(length_ckpc_h, h, redshift):
    """Comoving kpc/h -> physical kpc at the given redshift."""
    return np.asarray(length_ckpc_h, dtype=np.float64) / h / (1.0 + redshift)


def specific_sfr(sfr, stellar_mass):
    """sSFR = SFR / M*, in 1/yr. Returns NaN where M* is zero."""
    sfr = np.asarray(sfr, dtype=np.float64)
    stellar_mass = np.asarray(stellar_mass, dtype=np.float64)
    out = np.full(sfr.shape, np.nan)
    np.divide(sfr, stellar_mass, out=out, where=stellar_mass > 0)
    return out


def central_flag(subhalo_group_number, group_first_sub):
    """A subhalo is the central of its group if it is the group's first (most massive) subhalo."""
    index = np.arange(len(subhalo_group_number))
    return np.asarray(group_first_sub)[np.asarray(subhalo_group_number)] == index


# ---------------------------------------------------------------- sample selection

def select_initial_sample(stellar_mass, n_star_particles, subhalo_flag, ssfr, selection):
    """Return the boolean mask of the initial sample and a cut-flow (count after each cut)."""
    steps = [
        ("all subhalos", np.ones(len(stellar_mass), dtype=bool)),
        ("SubhaloFlag == 1", np.asarray(subhalo_flag) == 1 if selection["require_subhalo_flag"]
         else np.ones(len(stellar_mass), dtype=bool)),
        (f"M* >= {selection['min_stellar_mass_msun']:.3g} Msun", stellar_mass >= selection["min_stellar_mass_msun"]),
        (f">= {selection['min_star_particles']} star particles", n_star_particles >= selection["min_star_particles"]),
        (f"sSFR >= {selection['initial_ssfr_min_per_yr']:.3g} /yr", np.nan_to_num(ssfr, nan=0.0) >= selection["initial_ssfr_min_per_yr"]),
    ]
    mask = np.ones(len(stellar_mass), dtype=bool)
    cutflow = []
    for label, keep in steps:
        mask &= keep
        cutflow.append({"cut": label, "remaining": int(mask.sum())})
    return mask, cutflow


# ---------------------------------------------------------------- descendant tracking

# The idea (follow DescendantID, find rows by ID differences) comes from the TNG team on its forum (topics 539 and 916)
# and from illustris_python/sublink.py (BSD 2-Clause, https://github.com/illustristng/illustris_python). No code was copied.
def track_descendant(start_row, subfind_id, tree, target_snap):
    """Follow DescendantID links from one galaxy until the target snapshot.

    tree maps the names in TREE_FIELDS to arrays (NumPy arrays or open h5py
    datasets indexed by global row number). Returns
    (descendant_subfind_id, status, n_steps); descendant_subfind_id is -1 unless
    the status is "ok" or "merged".

    Statuses:
      ok                       main-progenitor chain reaches the target snapshot
      merged                   reaches it, but at some step this galaxy was not the
                               main progenitor of its descendant (it was absorbed)
      not_in_tree              no SubLink entry (offset RowNum == -1)
      no_descendant            DescendantID == -1 before the target snapshot
      skipped_target_snapshot  the chain jumps over the target snapshot
    Raises ValueError when the start row or a descendant row is inconsistent,
    because that would mean the row arithmetic is wrong for every galaxy.
    """
    if start_row < 0:
        return -1, "not_in_tree", 0
    r = int(start_row)
    if int(tree["SubfindID"][r]) != subfind_id:
        raise ValueError(f"row {r} holds SubfindID {int(tree['SubfindID'][r])}, expected {subfind_id}")
    status, steps = "ok", 0
    while int(tree["SnapNum"][r]) < target_snap:
        desc_id = int(tree["DescendantID"][r])
        if desc_id == -1:
            return -1, "no_descendant", steps
        # Within one tree, SubhaloIDs are contiguous in storage order, so the
        # descendant's row is offset from ours by the difference of IDs.
        r_new = r + (desc_id - int(tree["SubhaloID"][r]))
        if not 0 <= r_new < len(tree["SubhaloID"]) or int(tree["SubhaloID"][r_new]) != desc_id:
            raise ValueError(f"contiguity check failed at row {r} -> {r_new}")
        if int(tree["FirstProgenitorID"][r_new]) != int(tree["SubhaloID"][r]):
            status = "merged"
        r, steps = r_new, steps + 1
    if int(tree["SnapNum"][r]) != target_snap:
        return -1, "skipped_target_snapshot", steps
    return int(tree["SubfindID"][r]), status, steps


def track_many(subfind_ids, rownum, tree, target_snap):
    """Track a list of galaxies; returns three arrays (descendant id, status, steps)."""
    desc = np.full(len(subfind_ids), -1, dtype=np.int64)
    status = np.empty(len(subfind_ids), dtype=object)
    steps = np.zeros(len(subfind_ids), dtype=np.int16)
    for k, sid in enumerate(subfind_ids):
        desc[k], status[k], steps[k] = track_descendant(int(rownum[sid]), int(sid), tree, target_snap)
    return desc, status.astype(str), steps


# ---------------------------------------------------------------- TNG file access (Lab only)

def lab_paths(cfg):
    p = cfg["tng_lab_paths"]
    post = Path(p["postprocessing_path"])
    return {
        "base": p["base_path"],
        "tree": post / p["sublink_tree_file"],
        "offsets": lambda snap: post / p["offsets_file_pattern"].format(snap=snap),
        "work": Path(p["work_dir"]),
    }


def open_tree(cfg):
    """Open the single-file SubLink tree read-only; datasets are read row by row, never loaded whole."""
    import h5py
    f = h5py.File(lab_paths(cfg)["tree"], "r")
    return f, {name: f[name] for name in TREE_FIELDS}


def load_rownum(cfg, snap):
    """Row of every subhalo of `snap` in the SubLink tree (-1 = absent). 4.6 M int32, about 18 MB."""
    import h5py
    with h5py.File(lab_paths(cfg)["offsets"](snap), "r") as f:
        return f["Subhalo/SubLink/RowNum"][:]


def load_catalogs(cfg):
    """Read only the needed group-catalog fields at both snapshots (a few hundred MB)."""
    import illustris_python as il
    base = lab_paths(cfg)["base"]
    s0, s1 = cfg["simulation"]["initial_snapshot"], cfg["simulation"]["target_snapshot"]
    sub0 = il.groupcat.loadSubhalos(base, s0, fields=SUBHALO_FIELDS_INITIAL)
    grp0 = il.groupcat.loadHalos(base, s0, fields=GROUP_FIELDS_INITIAL)
    sub1 = il.groupcat.loadSubhalos(base, s1, fields=SUBHALO_FIELDS_TARGET)
    return sub0, grp0, sub1


def build_table(cfg, sub0, grp0, sub1, ids, desc, status, steps):
    """Assemble one row per initial galaxy, in physical units. No target is computed here."""
    import pandas as pd
    h = cfg["simulation"]["hubble_h"]
    z0 = cfg["simulation"]["initial_redshift"]
    grnr = sub0["SubhaloGrNr"]
    is_cen = central_flag(grnr, grp0["GroupFirstSub"])
    t = pd.DataFrame({
        "initial_subfind_id": ids,
        "initial_snapshot": cfg["simulation"]["initial_snapshot"],
        "target_snapshot": cfg["simulation"]["target_snapshot"],
        "initial_host_group_id": grnr[ids],
        "is_central": is_cen[ids].astype(np.int8),
        "pos_x_ckpc_h": sub0["SubhaloPos"][ids, 0],
        "pos_y_ckpc_h": sub0["SubhaloPos"][ids, 1],
        "pos_z_ckpc_h": sub0["SubhaloPos"][ids, 2],
        "n_star_particles": sub0["SubhaloLenType"][ids, PART_STARS],
        "stellar_mass": mass_to_msun(sub0["SubhaloMassType"][ids, PART_STARS], h),
        "gas_mass": mass_to_msun(sub0["SubhaloMassType"][ids, PART_GAS], h),
        "black_hole_mass": mass_to_msun(sub0["SubhaloBHMass"][ids], h),
        "black_hole_accretion_rate": bh_accretion_to_msun_per_yr(sub0["SubhaloBHMdot"][ids]),
        "initial_sfr": sub0["SubhaloSFR"][ids].astype(np.float64),
        "initial_sfr_in_rad": sub0["SubhaloSFRinRad"][ids].astype(np.float64),
        "stellar_half_mass_radius_kpc": length_to_physical_kpc(sub0["SubhaloHalfmassRadType"][ids, PART_STARS], h, z0),
        "halo_mass_m200c": mass_to_msun(grp0["Group_M_Crit200"][grnr[ids]], h),
        "tracking_status": status,
        "tracking_steps": steps,
        "descendant_subfind_id": desc,
    })
    has = desc >= 0
    for col, values in [
        ("future_stellar_mass", lambda d: mass_to_msun(sub1["SubhaloMassType"][d, PART_STARS], h)),
        ("future_sfr", lambda d: sub1["SubhaloSFR"][d].astype(np.float64)),
        ("future_sfr_in_rad", lambda d: sub1["SubhaloSFRinRad"][d].astype(np.float64)),
        ("future_subhalo_flag", lambda d: sub1["SubhaloFlag"][d].astype(np.float64)),
    ]:
        t[col] = np.nan
        t.loc[has, col] = values(desc[has])
    return t


# ---------------------------------------------------------------- command-line stages

def inspect(cfg):
    """Print shapes and dtypes of the files used. Reads metadata only."""
    import h5py
    paths = lab_paths(cfg)
    for snap in (cfg["simulation"]["initial_snapshot"], cfg["simulation"]["target_snapshot"]):
        with h5py.File(Path(paths["base"]) / f"groups_{snap:03d}" / f"fof_subhalo_tab_{snap:03d}.0.hdf5", "r") as f:
            hdr = f["Header"].attrs
            print(f"snapshot {snap}: z={float(hdr['Redshift']):.4f}, subhalos={int(hdr['Nsubgroups_Total'])}, "
                  f"h={float(hdr['HubbleParam'])}")
        with h5py.File(paths["offsets"](snap), "r") as f:
            ds = f["Subhalo/SubLink/RowNum"]
            print(f"  offsets RowNum: shape={ds.shape} dtype={ds.dtype}")
    f, tree = open_tree(cfg)
    for name, ds in tree.items():
        print(f"  tree {name}: shape={ds.shape} dtype={ds.dtype} chunks={ds.chunks}")
    f.close()


def validate(cfg):
    """Re-trace the known pairs and compare. Writes nothing. Exit code 1 on any mismatch."""
    known = json.loads(repo_path(cfg["extraction"]["known_pairs_file"]).read_text())["pairs"]
    s0, s1 = cfg["simulation"]["initial_snapshot"], cfg["simulation"]["target_snapshot"]
    rownum = load_rownum(cfg, s0)
    f, tree = open_tree(cfg)
    ok = True
    t0 = time.time()
    for pair in known:
        d, st, n = track_descendant(int(rownum[pair["initial_subfind_id"]]), pair["initial_subfind_id"], tree, s1)
        match = (d == pair["descendant_subfind_id"]) and (st == pair["tracking_status"])
        ok &= match
        print(f"{pair['initial_subfind_id']:>7} -> {d:>7} {st:<8} expected {pair['descendant_subfind_id']:>7} "
              f"{pair['tracking_status']:<8} {'OK' if match else 'MISMATCH'}")
    f.close()
    print(f"{sum(1 for _ in known)} pairs, {time.time() - t0:.1f} s, all match: {ok}")
    return ok


def run_full(cfg):
    """Whole-sample extraction in resumable batches. Requires the recorded sign-off."""
    if not cfg["project"]["signoff_received"]:
        sys.exit("Refusing to run: config project.signoff_received is false (Requirements 3.4).")
    if not validate(cfg):
        sys.exit("Known pairs do not match: fix the tracking before extracting anything.")
    s0, s1 = cfg["simulation"]["initial_snapshot"], cfg["simulation"]["target_snapshot"]
    h = cfg["simulation"]["hubble_h"]
    work = lab_paths(cfg)["work"]
    batch_dir = work / "batches"
    batch_dir.mkdir(parents=True, exist_ok=True)

    t_start = time.time()
    sub0, grp0, sub1 = load_catalogs(cfg)
    mstar0 = mass_to_msun(sub0["SubhaloMassType"][:, PART_STARS], h)
    ssfr0 = specific_sfr(sub0["SubhaloSFR"], mstar0)
    mask, cutflow = select_initial_sample(mstar0, sub0["SubhaloLenType"][:, PART_STARS],
                                          sub0["SubhaloFlag"], ssfr0, cfg["sample_selection"])
    for c in cutflow:
        print(f"{c['cut']:<32} {c['remaining']:>9}")
    ids = np.flatnonzero(mask)

    rownum = load_rownum(cfg, s0)
    f, tree = open_tree(cfg)
    size = cfg["extraction"]["batch_size"]
    for k, start in enumerate(range(0, len(ids), size)):
        out = batch_dir / f"batch_{k:03d}.npz"
        if out.exists():  # done in an earlier session
            continue
        chunk = ids[start:start + size]
        desc, status, steps = track_many(chunk, rownum, tree, s1)
        tmp = batch_dir / f"batch_{k:03d}.tmp.npz"
        np.savez(tmp, ids=chunk, desc=desc, status=status, steps=steps)
        os.replace(tmp, out)  # atomic: never a half-written batch
        print(f"batch {k}: {len(chunk)} galaxies, elapsed {time.time() - t_start:.0f} s")
    f.close()

    parts = [np.load(p, allow_pickle=False) for p in sorted(batch_dir.glob("batch_[0-9][0-9][0-9].npz"))]
    got_ids = np.concatenate([p["ids"] for p in parts])
    if not np.array_equal(got_ids, ids):
        sys.exit("Batches do not cover the sample exactly once: delete the batch folder and rerun.")
    table = build_table(cfg, sub0, grp0, sub1, ids,
                        np.concatenate([p["desc"] for p in parts]),
                        np.concatenate([p["status"] for p in parts]),
                        np.concatenate([p["steps"] for p in parts]))
    write_outputs(cfg, table, cutflow, time.time() - t_start)


def write_outputs(cfg, table, cutflow, seconds):
    """Write the CSV and a metadata file with provenance and a SHA-256 checksum."""
    import hashlib
    import h5py
    import illustris_python
    import pandas as pd
    work = lab_paths(cfg)["work"]
    csv_path = work / Path(cfg["paths"]["raw_table"]).name
    table.to_csv(csv_path, index=False, float_format="%.8g")
    meta = {
        "created_unix": int(time.time()),
        "simulation": cfg["simulation"],
        "sample_selection": cfg["sample_selection"],
        "cutflow": cutflow,
        "tracking_status_counts": table["tracking_status"].value_counts().to_dict(),
        "n_rows": int(len(table)),
        "runtime_seconds": round(seconds, 1),
        "environment": {
            "python": platform.python_version(),
            "numpy": np.__version__, "pandas": pd.__version__, "h5py": h5py.__version__,
            "illustris_python_path": str(Path(illustris_python.__file__).parent),
            "cpu_count": os.cpu_count(),
        },
        "sha256": hashlib.sha256(csv_path.read_bytes()).hexdigest(),
    }
    (work / Path(cfg["paths"]["raw_metadata"]).name).write_text(json.dumps(meta, indent=1))
    print(json.dumps({k: meta[k] for k in ("n_rows", "tracking_status_counts", "runtime_seconds", "sha256")}, indent=1))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--inspect", action="store_true")
    group.add_argument("--validate", action="store_true")
    group.add_argument("--full", action="store_true")
    args = parser.parse_args()
    cfg = load_config()
    if args.inspect:
        inspect(cfg)
    elif args.validate:
        sys.exit(0 if validate(cfg) else 1)
    else:
        run_full(cfg)


if __name__ == "__main__":
    main()
