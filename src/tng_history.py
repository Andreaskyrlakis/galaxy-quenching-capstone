"""Lab 03: add each galaxy's past (snapshots 72-78), its mergers and its descendant at snapshot 91.

Like src/tng_extraction.py, this runs only in the TNG JupyterLab, where the SubLink
tree and the MergerHistory catalogue live. It reads the galaxies of the main table
(data/raw/tng100_quenching_78_84.csv) and writes a second, small table with one row
per galaxy, joined later in Nuvolos on `initial_subfind_id`.

Everything is read from the SubLink tree itself, which stores the subhalo and group
fields of every entry, so no group catalogue of another snapshot is opened.

Usage, from the repository root inside the TNG JupyterLab:
    python -m src.tng_history --pilot     # 200 galaxies, prints timing and checks, writes nothing
    python -m src.tng_history --full      # all galaxies, resumable batches, writes the table
"""
import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

from src.config import load_config, repo_path
from src.tng_extraction import (PART_GAS, PART_STARS, bh_accretion_to_msun_per_yr, lab_paths,
                                load_rownum, mass_to_msun)

# SubLink columns used to walk the tree (IDs) and read at every snapshot (properties).
WALK_FIELDS = ["SubhaloID", "DescendantID", "FirstProgenitorID", "SnapNum", "SubfindID"]
PROPERTY_FIELDS = ["SubhaloMassType", "SubhaloMassInRadType", "SubhaloSFR", "SubhaloSFRinRad",
                   "SubhaloBHMass", "SubhaloBHMdot", "Group_M_Crit200"]


# ---------------------------------------------------------------- walking the tree

def _check_row(tree, row, expected_id, where):
    if not 0 <= row < len(tree["SubhaloID"]) or int(tree["SubhaloID"][row]) != expected_id:
        raise ValueError(f"contiguity check failed {where} (row {row}, expected SubhaloID {expected_id})")


def main_branch_rows(start_row, tree, first_snap):
    """Walk back along the main progenitors from start_row down to first_snap.

    Returns {snapshot: row}. Snapshots skipped by the tree, or before the galaxy's
    first progenitor, are simply absent. Within one tree, IDs are contiguous in
    storage order, so a progenitor's row is offset from ours by the difference of IDs.
    """
    rows = {}
    r = int(start_row)
    while True:
        snap = int(tree["SnapNum"][r])
        if snap < first_snap:
            break
        rows[snap] = r
        progenitor_id = int(tree["FirstProgenitorID"][r])
        if progenitor_id == -1:
            break
        r_new = r + (progenitor_id - int(tree["SubhaloID"][r]))
        _check_row(tree, r_new, progenitor_id, f"going back from row {r}")
        r = r_new
    return rows


def descendant_row(start_row, tree, target_snap):
    """Follow DescendantID links to target_snap. Returns (row, status); row is -1 unless found.

    Statuses match src.tng_extraction.track_descendant: ok, merged, no_descendant,
    skipped_target_snapshot.
    """
    r, status = int(start_row), "ok"
    while int(tree["SnapNum"][r]) < target_snap:
        desc_id = int(tree["DescendantID"][r])
        if desc_id == -1:
            return -1, "no_descendant"
        r_new = r + (desc_id - int(tree["SubhaloID"][r]))
        _check_row(tree, r_new, desc_id, f"going forward from row {r}")
        if int(tree["FirstProgenitorID"][r_new]) != int(tree["SubhaloID"][r]):
            status = "merged"
        r = r_new
    if int(tree["SnapNum"][r]) != target_snap:
        return -1, "skipped_target_snapshot"
    return r, status


# ---------------------------------------------------------------- reading properties

def read_at(dataset, rows):
    """Read dataset[rows] for any rows (unsorted, repeated). h5py itself needs strictly increasing rows."""
    rows = np.asarray(rows, dtype=np.int64)
    unique_rows, back = np.unique(rows, return_inverse=True)
    return np.asarray(dataset[unique_rows])[back]


def read_properties(tree, rows, h):
    """Read the property fields at the given rows (-1 = missing), in physical units. Returns {name: array}."""
    rows = np.asarray(rows, dtype=np.int64)
    out = {name: np.full(len(rows), np.nan) for name in
           ["stellar_mass", "gas_mass", "stellar_mass_in_rad", "gas_mass_in_rad", "sfr", "sfr_in_rad",
            "bh_mass", "bh_accretion", "halo_m200c"]}
    found = rows >= 0
    if not found.any():
        return out

    def read(name):
        return read_at(tree[name], rows[found])

    mass, in_rad = read("SubhaloMassType"), read("SubhaloMassInRadType")
    columns = {
        "stellar_mass": mass_to_msun(mass[:, PART_STARS], h),
        "gas_mass": mass_to_msun(mass[:, PART_GAS], h),
        "stellar_mass_in_rad": mass_to_msun(in_rad[:, PART_STARS], h),
        "gas_mass_in_rad": mass_to_msun(in_rad[:, PART_GAS], h),
        "sfr": read("SubhaloSFR").astype(np.float64),
        "sfr_in_rad": read("SubhaloSFRinRad").astype(np.float64),
        "bh_mass": mass_to_msun(read("SubhaloBHMass"), h),
        "bh_accretion": bh_accretion_to_msun_per_yr(read("SubhaloBHMdot")),
        "halo_m200c": mass_to_msun(read("Group_M_Crit200"), h),
    }
    for name, values in columns.items():
        out[name][found] = values
    return out


def history_rows(ids, rownum, tree, first_snap, last_snap, long_target):
    """For each galaxy: its row at every snapshot first_snap..last_snap, and at long_target."""
    snaps = list(range(first_snap, last_snap + 1))
    rows = np.full((len(ids), len(snaps)), -1, dtype=np.int64)
    future_row = np.full(len(ids), -1, dtype=np.int64)
    future_status = np.empty(len(ids), dtype=object)
    for k, sid in enumerate(ids):
        start = int(rownum[sid])
        if start < 0:
            future_status[k] = "not_in_tree"
            continue
        if int(tree["SubfindID"][start]) != sid:
            raise ValueError(f"row {start} holds SubfindID {int(tree['SubfindID'][start])}, expected {sid}")
        for snap, row in main_branch_rows(start, tree, first_snap).items():
            rows[k, snap - first_snap] = row
        future_row[k], future_status[k] = descendant_row(start, tree, long_target)
    return snaps, rows, future_row, future_status.astype(str)


def build_history_table(cfg, ids, snaps, rows, future_row, future_status, tree, mergers):
    """One row per galaxy: properties at each history snapshot, mergers, and the snapshot-91 state."""
    import pandas as pd
    h = cfg["simulation"]["hubble_h"]
    long_target = cfg["history"]["long_target_snapshot"]
    table = {"initial_subfind_id": ids,
             "history_snapshots_found": (rows >= 0).sum(axis=1)}
    for j, snap in enumerate(snaps):
        for name, values in read_properties(tree, rows[:, j], h).items():
            table[f"{name}_{snap}"] = values
    for name, values in mergers.items():
        table[name] = values
    table[f"status_{long_target}"] = future_status
    future_ids = np.full(len(ids), -1, dtype=np.int64)
    has = future_row >= 0
    if has.any():
        future_ids[has] = read_at(tree["SubfindID"], future_row[has])
    table[f"subfind_id_{long_target}"] = future_ids
    future = read_properties(tree, future_row, h)
    for name in ["stellar_mass", "gas_mass", "sfr", "sfr_in_rad", "bh_mass", "halo_m200c"]:
        table[f"{name}_{long_target}"] = future[name]
    return pd.DataFrame(table)


# ---------------------------------------------------------------- Lab stages

def open_tree(cfg):
    """Open the SubLink tree read-only with a large chunk cache (neighbouring rows are read together)."""
    import h5py
    f = h5py.File(lab_paths(cfg)["tree"], "r", rdcc_nbytes=512 * 1024 ** 2, rdcc_nslots=1_000_003)
    return f, {name: f[name] for name in WALK_FIELDS + PROPERTY_FIELDS}


def load_mergers(cfg, ids):
    """Merger counts at the initial snapshot, from the MergerHistory catalogue."""
    import h5py
    snap = cfg["simulation"]["initial_snapshot"]
    path = Path(cfg["tng_lab_paths"]["postprocessing_path"]) / "MergerHistory" / f"MergerHistory_{snap:03d}.hdf5"
    with h5py.File(path, "r") as f:
        return {f"mergers_{name}": np.asarray(f[name][:])[ids] for name in cfg["history"]["merger_fields"]}


def galaxy_ids(cfg):
    """The galaxies of the main table (all tracking statuses; filtering happens in Nuvolos)."""
    import pandas as pd
    return pd.read_csv(repo_path(cfg["paths"]["raw_table"]), usecols=["initial_subfind_id"])[
        "initial_subfind_id"].to_numpy()


def pilot(cfg, size=200):
    """Time the walk on a random subset and print simple checks. Writes nothing."""
    ids = np.sort(np.random.default_rng(cfg["extraction"]["random_seed"]).choice(galaxy_ids(cfg), size, replace=False))
    hist = cfg["history"]
    rownum = load_rownum(cfg, cfg["simulation"]["initial_snapshot"])
    f, tree = open_tree(cfg)
    start = time.perf_counter()
    snaps, rows, future_row, future_status = history_rows(ids, rownum, tree, hist["first_snapshot"],
                                                          cfg["simulation"]["initial_snapshot"],
                                                          hist["long_target_snapshot"])
    walk = time.perf_counter() - start
    table = build_history_table(cfg, ids, snaps, rows, future_row, future_status, tree, load_mergers(cfg, ids))
    total = time.perf_counter() - start
    f.close()
    n_all = len(galaxy_ids(cfg))
    print(f"{size} galaxies: walk {walk:.1f} s, total {total:.1f} s ({total / size:.3f} s per galaxy)")
    print(f"Estimated time for all {n_all:,} galaxies: {total / size * n_all / 60:.0f} min")
    print("Snapshots found per galaxy:", table["history_snapshots_found"].value_counts().sort_index().to_dict())
    print("Status at the long target:", table[f"status_{hist['long_target_snapshot']}"].value_counts().to_dict())
    return table


def run_full(cfg):
    """All galaxies of the main table, in resumable batches; then the CSV and its metadata.

    Each batch is walked, read and saved as a small CSV at once, so a stopped run
    loses at most one batch and restarts where it stopped.
    """
    import pandas as pd
    hist = cfg["history"]
    s0 = cfg["simulation"]["initial_snapshot"]
    ids = galaxy_ids(cfg)
    work = lab_paths(cfg)["work"]
    batch_dir = work / "batches_history"
    batch_dir.mkdir(parents=True, exist_ok=True)
    rownum = load_rownum(cfg, s0)
    f, tree = open_tree(cfg)
    t_start = time.time()
    size = hist["batch_size"]
    n_batches = (len(ids) + size - 1) // size
    for k, first in enumerate(range(0, len(ids), size)):
        out = batch_dir / f"batch_{k:03d}.csv"
        if out.exists():  # done in an earlier session
            continue
        chunk = ids[first:first + size]
        snaps, rows, future_row, future_status = history_rows(chunk, rownum, tree, hist["first_snapshot"], s0,
                                                              hist["long_target_snapshot"])
        part = build_history_table(cfg, chunk, snaps, rows, future_row, future_status, tree,
                                   load_mergers(cfg, chunk))
        tmp = batch_dir / f"batch_{k:03d}.tmp.csv"
        part.to_csv(tmp, index=False, float_format="%.8g")
        os.replace(tmp, out)  # atomic: never a half-written batch
        print(f"batch {k + 1}/{n_batches}: {len(chunk)} galaxies, elapsed {(time.time() - t_start) / 60:.1f} min",
              flush=True)
    f.close()

    table = pd.concat([pd.read_csv(p) for p in sorted(batch_dir.glob("batch_[0-9][0-9][0-9].csv"))],
                      ignore_index=True)
    if not np.array_equal(table["initial_subfind_id"].to_numpy(), ids):
        sys.exit("Batches do not cover the galaxies exactly once: delete batches_history and rerun.")
    write_outputs(cfg, table, time.time() - t_start)


def write_outputs(cfg, table, seconds):
    """Write the CSV and a metadata file with a SHA-256 checksum."""
    work = lab_paths(cfg)["work"]
    csv_path = work / Path(cfg["paths"]["history_table"]).name
    table.to_csv(csv_path, index=False, float_format="%.8g")
    meta = {
        "created_unix": int(time.time()),
        "history": cfg["history"],
        "n_rows": int(len(table)),
        "snapshots_found_counts": {int(k): int(v) for k, v in table["history_snapshots_found"].value_counts().items()},
        "runtime_seconds": round(seconds, 1),
        "sha256": hashlib.sha256(csv_path.read_bytes()).hexdigest(),
    }
    (work / Path(cfg["paths"]["history_metadata"]).name).write_text(json.dumps(meta, indent=1))
    print(json.dumps({k: meta[k] for k in ("n_rows", "snapshots_found_counts", "runtime_seconds", "sha256")}, indent=1))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--pilot", action="store_true")
    group.add_argument("--full", action="store_true")
    args = parser.parse_args()
    cfg = load_config()
    if args.pilot:
        pilot(cfg)
    else:
        run_full(cfg)


if __name__ == "__main__":
    main()
