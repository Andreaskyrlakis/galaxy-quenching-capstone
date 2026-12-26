"""Lab 04: new inputs at snapshot 78 (black-hole energy, environment) and what happens between 78 and 84.

Runs only in the TNG JupyterLab. It writes one small table with one row per galaxy of
the main table, joined later in Nuvolos on `initial_subfind_id`.

Two kinds of columns, kept apart on purpose:
  * inputs measured at snapshot 78, usable to predict: the energy injected by each
    galaxy's black hole(s) in kinetic and thermal mode, and the fine environment
    (distance to the host centre, neighbours, nearest massive neighbour);
  * the galaxy's path from snapshot 79 to 84 (central or satellite, mergers, gas, SFR,
    black hole at each step). These describe the future and are used only to explain
    quenching, never as model inputs.

Usage, from the repository root inside the TNG JupyterLab:
    python -m src.tng_lab04 --pilot     # 200 galaxies, timing and checks, writes nothing
    python -m src.tng_lab04 --full      # all galaxies, resumable batches, writes the table
"""
import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

from src.config import load_config
from src.tng_extraction import PART_STARS, lab_paths, load_rownum, mass_to_msun
from src.tng_history import _check_row, galaxy_ids, read_at, read_properties

PART_BH = 5
TREE_FIELDS = ["SubhaloID", "DescendantID", "FirstProgenitorID", "NextProgenitorID", "SnapNum", "SubfindID",
               "FirstSubhaloInFOFGroupID", "SubhaloMassType", "SubhaloMassInRadType", "SubhaloSFR",
               "SubhaloSFRinRad", "SubhaloBHMass", "SubhaloBHMdot", "Group_M_Crit200"]
BH_FIELDS = ["BH_CumEgyInjection_RM", "BH_CumEgyInjection_QM", "BH_CumMassGrowth_RM", "BH_CumMassGrowth_QM"]


# ---------------------------------------------------------------- black-hole energy (inputs at 78)

def black_hole_sums(ids, bh_offset, bh_count, bh_values):
    """For each galaxy, sum a black-hole particle field over the galaxy's black holes.

    bh_offset / bh_count: first black-hole particle of each subhalo and how many it has
    (offsets file and SubhaloLenType). Galaxies without a black hole get 0.
    """
    out = np.zeros(len(ids))
    for k, sid in enumerate(ids):
        n = int(bh_count[sid])
        if n > 0:
            start = int(bh_offset[sid])
            out[k] = float(np.sum(bh_values[start:start + n]))
    return out


# ---------------------------------------------------------------- environment (inputs at 78)

def periodic_distance(a, b, box):
    """Distance between points a and b in a periodic box (same units as box)."""
    d = np.abs(np.asarray(a, dtype=np.float64) - np.asarray(b, dtype=np.float64))
    d = np.minimum(d, box - d)
    return np.sqrt((d ** 2).sum(axis=-1))


def environment(ids, positions, stellar_mass, host_number, group_positions, group_r200, box,
                neighbour_min_mass=1e9, massive_min_mass=10 ** 10.5, radii=(1000.0, 2000.0)):
    """Fine environment of each galaxy at snapshot 78, in the simulation's comoving units (ckpc/h).

    Returns a dict of arrays:
      host_distance_r200        distance to the centre of the host group, in units of its R200
      neighbours_within_<r>     number of other galaxies with M* >= neighbour_min_mass within r
      massive_neighbour_dist    distance to the nearest OTHER galaxy with M* >= massive_min_mass
    """
    from scipy.spatial import cKDTree

    pos = np.mod(np.asarray(positions, dtype=np.float64), box)       # cKDTree's periodic mode needs [0, box)
    out = {}
    host = np.asarray(host_number)[ids]
    r200 = np.asarray(group_r200)[host]
    dist = periodic_distance(pos[ids], np.mod(np.asarray(group_positions)[host], box), box)
    out["host_distance_r200"] = np.divide(dist, r200, out=np.full(len(ids), np.nan), where=r200 > 0)

    galaxies = np.flatnonzero(stellar_mass >= neighbour_min_mass)
    tree = cKDTree(pos[galaxies], boxsize=box)
    for radius in radii:
        counts = np.array([len(found) for found in tree.query_ball_point(pos[ids], r=radius)])
        self_counted = stellar_mass[ids] >= neighbour_min_mass          # each such galaxy finds itself
        out[f"neighbours_within_{int(radius)}"] = counts - self_counted.astype(int)

    massive = np.flatnonzero(stellar_mass >= massive_min_mass)
    massive_tree = cKDTree(pos[massive], boxsize=box)
    d, j = massive_tree.query(pos[ids], k=2)                          # 2 nearest, in case the first is the galaxy itself
    is_self = massive[j[:, 0]] == ids
    out["massive_neighbour_dist"] = np.where(is_self, d[:, 1], d[:, 0])
    return out


# ---------------------------------------------------------------- path from 79 to 84 (explanation only)

def forward_path(start_row, tree, target_snap):
    """Follow the descendants from start_row to target_snap, keeping every step.

    Returns (rows, merged_in, status): rows maps each snapshot reached to its row;
    merged_in maps each snapshot to the rows of the OTHER progenitors that joined the
    descendant at that step (galaxies merging in). Status as in descendant_row.
    """
    rows, merged_in, status = {}, {}, "ok"
    r = int(start_row)
    while int(tree["SnapNum"][r]) < target_snap:
        desc_id = int(tree["DescendantID"][r])
        if desc_id == -1:
            return rows, merged_in, "no_descendant"
        d = r + (desc_id - int(tree["SubhaloID"][r]))
        _check_row(tree, d, desc_id, f"going forward from row {r}")
        snap = int(tree["SnapNum"][d])
        # all progenitors of the descendant: its first progenitor, then the NextProgenitorID chain
        others, p_id = [], int(tree["FirstProgenitorID"][d])
        if p_id != int(tree["SubhaloID"][r]):
            status = "merged"                                         # our galaxy was not the main progenitor
        while p_id != -1:
            p = d + (p_id - int(tree["SubhaloID"][d]))
            _check_row(tree, p, p_id, f"progenitor of row {d}")
            if p != r:
                others.append(p)
            p_id = int(tree["NextProgenitorID"][p])
        rows[snap], merged_in[snap] = d, others
        r = d
    if int(tree["SnapNum"][r]) != target_snap:
        return rows, merged_in, "skipped_target_snapshot"
    return rows, merged_in, status


def path_table(cfg, ids, start_rows, tree, first_snap, target_snap):
    """One row per galaxy: state at each snapshot first_snap..target_snap, and the mergers at each step."""
    import pandas as pd
    h = cfg["simulation"]["hubble_h"]
    snaps = list(range(first_snap, target_snap + 1))
    rows = np.full((len(ids), len(snaps)), -1, dtype=np.int64)
    n_merging = np.zeros((len(ids), len(snaps)), dtype=np.int64)
    biggest_other = np.full((len(ids), len(snaps)), -1, dtype=np.int64)   # row of the most massive galaxy merging in
    status = np.empty(len(ids), dtype=object)
    stellar = tree["SubhaloMassType"]
    for k, start in enumerate(start_rows):
        if start < 0:
            status[k] = "not_in_tree"
            continue
        path, merged_in, status[k] = forward_path(int(start), tree, target_snap)
        for snap, row in path.items():
            j = snap - first_snap
            if 0 <= j < len(snaps):
                rows[k, j] = row
                others = merged_in[snap]
                n_merging[k, j] = len(others)
                if others:
                    masses = [float(stellar[o][PART_STARS]) for o in others]
                    biggest_other[k, j] = others[int(np.argmax(masses))]

    table = {"initial_subfind_id": ids, "status_path": status.astype(str)}
    for j, snap in enumerate(snaps):
        props = read_properties(tree, rows[:, j], h)
        for name in ["stellar_mass", "gas_mass", "gas_mass_in_rad", "sfr", "bh_mass", "bh_accretion", "halo_m200c"]:
            table[f"{name}_{snap}"] = props[name]
        found = rows[:, j] >= 0
        central = np.full(len(ids), np.nan)
        if found.any():
            central[found] = (read_at(tree["FirstSubhaloInFOFGroupID"], rows[found, j])
                              == read_at(tree["SubhaloID"], rows[found, j])).astype(float)
        table[f"is_central_{snap}"] = central
        table[f"n_merging_{snap}"] = np.where(found, n_merging[:, j], np.nan)
        ratio = np.full(len(ids), np.nan)
        has = biggest_other[:, j] >= 0
        if has.any():
            other_mass = mass_to_msun(read_at(stellar, biggest_other[has, j])[:, PART_STARS], h)
            ratio[has] = other_mass / props["stellar_mass"][has]
        table[f"merger_mass_ratio_{snap}"] = np.where(found & ~has, 0.0, ratio)   # 0 = no merger at this step
    return pd.DataFrame(table)


# ---------------------------------------------------------------- Lab stages

def open_tree(cfg):
    import h5py
    f = h5py.File(lab_paths(cfg)["tree"], "r", rdcc_nbytes=512 * 1024 ** 2, rdcc_nslots=1_000_003)
    return f, {name: f[name] for name in TREE_FIELDS}


def load_inputs_78(cfg, ids):
    """Black-hole energy and environment of the given galaxies at snapshot 78 (whole-box arrays read once)."""
    import h5py
    import illustris_python as il
    snap, h = cfg["simulation"]["initial_snapshot"], cfg["simulation"]["hubble_h"]
    base = lab_paths(cfg)["base"]
    sub = il.groupcat.loadSubhalos(base, snap, fields=["SubhaloPos", "SubhaloMassType", "SubhaloLenType",
                                                       "SubhaloGrNr", "SubhaloFlag"])
    grp = il.groupcat.loadHalos(base, snap, fields=["GroupPos", "Group_R_Crit200"])
    with h5py.File(lab_paths(cfg)["offsets"](snap), "r") as f:
        bh_offset = f["Subhalo/SnapByType"][:, PART_BH]
    bh = il.snapshot.loadSubset(base, snap, "bh", fields=BH_FIELDS)

    out = {f"bh_{name.replace('BH_', '').lower()}": black_hole_sums(ids, bh_offset, sub["SubhaloLenType"][:, PART_BH],
                                                                    bh[name])
           for name in BH_FIELDS}
    stellar = mass_to_msun(sub["SubhaloMassType"][:, PART_STARS], h)
    stellar = np.where(sub["SubhaloFlag"] == 1, stellar, 0.0)      # flagged fragments never count as neighbours
    env = environment(ids, sub["SubhaloPos"], stellar, sub["SubhaloGrNr"], grp["GroupPos"], grp["Group_R_Crit200"],
                      cfg["simulation"]["box_size_ckpc_h"])
    out.update({f"env_{k}": v for k, v in env.items()})
    return out


def build_batch(cfg, chunk, rownum, tree, inputs_78):
    import pandas as pd
    s0 = cfg["simulation"]["initial_snapshot"]
    path = path_table(cfg, chunk, rownum[chunk].astype(np.int64), tree, s0 + 1, cfg["simulation"]["target_snapshot"])
    extra = pd.DataFrame({name: values for name, values in inputs_78.items()})
    return pd.concat([path, extra.reset_index(drop=True)], axis=1)


def pilot(cfg, size=200):
    """Time a random subset and print simple checks. Writes nothing."""
    all_ids = galaxy_ids(cfg)
    pick = np.sort(np.random.default_rng(cfg["extraction"]["random_seed"]).choice(len(all_ids), size, replace=False))
    ids = all_ids[pick]
    start = time.perf_counter()
    inputs = load_inputs_78(cfg, ids)
    loaded = time.perf_counter() - start
    rownum = load_rownum(cfg, cfg["simulation"]["initial_snapshot"])
    f, tree = open_tree(cfg)
    table = build_batch(cfg, ids, rownum, tree, inputs)
    total = time.perf_counter() - start
    f.close()
    per = (total - loaded) / size
    print(f"Inputs at 78 loaded in {loaded:.0f} s; path {per:.3f} s per galaxy; "
          f"estimated full run {(loaded + per * len(all_ids)) / 60:.0f} min")
    print("Path status:", table["status_path"].value_counts().to_dict())
    print("Galaxies with a merger between 79 and 84:", int((table.filter(like="n_merging_").sum(axis=1) > 0).sum()))
    return table


def run_full(cfg):
    """All galaxies, in resumable batches of the path; inputs at 78 are computed once."""
    import pandas as pd
    ids = galaxy_ids(cfg)
    work = lab_paths(cfg)["work"]
    batch_dir = work / "batches_lab04"
    batch_dir.mkdir(parents=True, exist_ok=True)
    t_start = time.time()
    inputs = load_inputs_78(cfg, ids)
    print(f"Inputs at 78 done after {(time.time() - t_start) / 60:.1f} min", flush=True)
    rownum = load_rownum(cfg, cfg["simulation"]["initial_snapshot"])
    f, tree = open_tree(cfg)
    size = cfg["history"]["batch_size"]
    n_batches = (len(ids) + size - 1) // size
    for k, first in enumerate(range(0, len(ids), size)):
        out = batch_dir / f"batch_{k:03d}.csv"
        if out.exists():
            continue
        part = build_batch(cfg, ids[first:first + size], rownum, tree,
                           {name: values[first:first + size] for name, values in inputs.items()})
        tmp = batch_dir / f"batch_{k:03d}.tmp.csv"
        part.to_csv(tmp, index=False, float_format="%.8g")
        os.replace(tmp, out)
        print(f"batch {k + 1}/{n_batches}, elapsed {(time.time() - t_start) / 60:.1f} min", flush=True)
    f.close()
    table = pd.concat([pd.read_csv(p) for p in sorted(batch_dir.glob("batch_[0-9][0-9][0-9].csv"))], ignore_index=True)
    if not np.array_equal(table["initial_subfind_id"].to_numpy(), ids):
        sys.exit("Batches do not cover the galaxies exactly once: delete batches_lab04 and rerun.")
    csv_path = work / Path(cfg["paths"]["lab04_table"]).name
    table.to_csv(csv_path, index=False, float_format="%.8g")
    meta = {"created_unix": int(time.time()), "n_rows": int(len(table)),
            "status_path_counts": table["status_path"].value_counts().to_dict(),
            "runtime_seconds": round(time.time() - t_start, 1),
            "sha256": hashlib.sha256(csv_path.read_bytes()).hexdigest()}
    (work / Path(cfg["paths"]["lab04_metadata"]).name).write_text(json.dumps(meta, indent=1))
    print(json.dumps(meta, indent=1))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--pilot", action="store_true")
    group.add_argument("--full", action="store_true")
    args = parser.parse_args()
    cfg = load_config()
    pilot(cfg) if args.pilot else run_full(cfg)


if __name__ == "__main__":
    main()
