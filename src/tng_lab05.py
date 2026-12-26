"""Lab 05: the same galaxies and the same inputs one period earlier (start at snapshot 72, outcome at 78).

The final model learned from galaxies starting at snapshot 78 and checked at 84. To see if
it still works at another time, this module builds a second table in exactly the same way,
but about 0.9 billion years earlier:

  * galaxies selected at snapshot 72 with the SAME rules as the main sample
    (config sample_selection: subhalo flag, M* >= 1e9 Msun, >= 100 star particles,
    sSFR >= 1e-11 /yr);
  * each galaxy followed to snapshot 78 along the SubLink descendants (same code as Lab 02);
  * the target: quenched at 78 (sSFR < 1e-11 /yr), for galaxies followed with status "ok";
  * the 17 inputs of the final model measured at 72, with the same formulas and the same
    fixed floors as notebook 01 (9 base inputs) and src/features.py (8 new inputs).

Nothing is tuned on this table: it is only scored by the frozen model (notebook 17).

Usage, from the repository root inside the TNG JupyterLab:
    python -m src.tng_lab05 --pilot     # 200 galaxies, timing and checks, writes nothing
    python -m src.tng_lab05 --full      # all galaxies, resumable batches, writes the table
"""
import argparse
import copy
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

from src.config import load_config

# The 9 base inputs, as notebook 01 (cell 7) builds them for the main table.
BASE_INPUTS = ["log_mass", "log_ssfr", "log_gas_fraction", "log_size", "log_halo_mass",
               "log_bh_mass", "log_bh_growth", "no_black_hole", "is_central"]


# ---------------------------------------------------------------- settings of the other period

def period_config(cfg, redshift):
    """A copy of the configuration where snapshot 72 plays the role of 78 and 78 the role of 84.

    The extraction functions of Labs 02 and 04 read the snapshots and the redshift from
    cfg["simulation"], so they work unchanged on the other period with this copy.
    """
    period = cfg["other_period"]
    out = copy.deepcopy(cfg)
    out["simulation"]["initial_snapshot"] = period["initial_snapshot"]
    out["simulation"]["target_snapshot"] = period["target_snapshot"]
    out["simulation"]["initial_redshift"] = float(redshift)
    out["simulation"]["target_redshift"] = cfg["simulation"]["initial_redshift"]
    return out


# ---------------------------------------------------------------- target and inputs (pure pandas, tested)

def add_target(table, threshold):
    """Add the sSFR at the outcome snapshot and `quenched` (1/0; empty unless the status is "ok")."""
    t = table.copy()
    ok = (t["tracking_status"] == "ok") & (t["future_stellar_mass"] > 0)
    t["future_ssfr"] = np.where(ok, t["future_sfr"] / t["future_stellar_mass"].where(ok, 1.0), np.nan)
    t["quenched"] = np.where(ok, (t["future_ssfr"] < threshold).astype(float), np.nan)
    return t


def add_base_inputs(table, floors):
    """The 9 base inputs, with exactly the formulas of notebook 01 (cell 7)."""
    t = table.copy()
    t["no_black_hole"] = (t["black_hole_mass"] == 0).astype(int)
    t["log_mass"] = np.log10(t["stellar_mass"])
    t["log_ssfr"] = np.log10(t["initial_sfr"] / t["stellar_mass"])
    t["log_gas_fraction"] = np.log10(t["gas_mass"] / t["stellar_mass"])
    t["log_size"] = np.log10(t["stellar_half_mass_radius_kpc"])
    t["log_halo_mass"] = np.log10(t["halo_mass_m200c"])
    t["log_bh_mass"] = np.log10(t["black_hole_mass"].clip(lower=floors["bh_mass_msun"]))
    t["log_bh_growth"] = np.log10(t["black_hole_accretion_rate"].clip(lower=floors["bh_accretion_msun_per_yr"]))
    return t


def add_all_inputs(table, floors):
    """The 17 inputs of the final model: 9 base inputs, then the 8 inputs of src/features.py."""
    from src.features import add_new_inputs
    return add_new_inputs(add_base_inputs(table, floors))


# ---------------------------------------------------------------- Lab stages

def open_tree(cfg):
    """Open the SubLink tree read-only with a large chunk cache; only the walking columns are used."""
    import h5py
    from src.tng_extraction import TREE_FIELDS, lab_paths
    f = h5py.File(lab_paths(cfg)["tree"], "r", rdcc_nbytes=512 * 1024 ** 2, rdcc_nslots=1_000_003)
    return f, {name: f[name] for name in TREE_FIELDS}


def snapshot_redshift(cfg, snap):
    import illustris_python as il
    from src.tng_extraction import lab_paths
    return float(il.groupcat.loadHeader(lab_paths(cfg)["base"], snap)["Redshift"])


def select_galaxies(cfg5, sub0):
    """Same selection rules as the main sample, applied at the other period's first snapshot."""
    from src.tng_extraction import PART_STARS, mass_to_msun, select_initial_sample, specific_sfr
    mstar = mass_to_msun(sub0["SubhaloMassType"][:, PART_STARS], cfg5["simulation"]["hubble_h"])
    mask, cutflow = select_initial_sample(mstar, sub0["SubhaloLenType"][:, PART_STARS], sub0["SubhaloFlag"],
                                          specific_sfr(sub0["SubhaloSFR"], mstar), cfg5["sample_selection"])
    return np.flatnonzero(mask), cutflow


def finish_table(cfg5, sub0, grp0, sub1, ids, desc, status, steps, inputs):
    """Lab 02 columns + Lab 04 input columns, then the target and the 17 inputs."""
    import pandas as pd
    from src.tng_extraction import build_table
    table = build_table(cfg5, sub0, grp0, sub1, ids, desc, status, steps)
    table = pd.concat([table, pd.DataFrame(inputs)], axis=1)
    table = add_target(table, cfg5["target"]["quenched_ssfr_threshold_per_yr"])
    return add_all_inputs(table, cfg5["log_floors"])


def pilot(cfg, size=200):
    """Time a random subset of the selected galaxies and print simple checks. Writes nothing."""
    from src.features import FINAL_INPUTS
    from src.tng_extraction import load_catalogs, load_rownum, track_many
    from src.tng_lab04 import load_inputs_78
    start = time.perf_counter()
    cfg5 = period_config(cfg, snapshot_redshift(cfg, cfg["other_period"]["initial_snapshot"]))
    s0, s1 = cfg5["simulation"]["initial_snapshot"], cfg5["simulation"]["target_snapshot"]
    print(f"Snapshot {s0}: z = {cfg5['simulation']['initial_redshift']:.4f}; outcome at snapshot {s1}")
    sub0, grp0, sub1 = load_catalogs(cfg5)
    all_ids, cutflow = select_galaxies(cfg5, sub0)
    for c in cutflow:
        print(f"{c['cut']:<32} {c['remaining']:>9}")
    pick = np.sort(np.random.default_rng(cfg["extraction"]["random_seed"]).choice(len(all_ids), size, replace=False))
    ids = all_ids[pick]
    loaded = time.perf_counter() - start

    t0 = time.perf_counter()
    rownum = load_rownum(cfg5, s0)
    f, tree = open_tree(cfg5)
    desc, status, steps = track_many(ids, rownum, tree, s1)
    f.close()
    per = (time.perf_counter() - t0) / size

    t1 = time.perf_counter()
    inputs = load_inputs_78(cfg5, ids)          # the Lab 04 function, here at snapshot 72
    inputs_time = time.perf_counter() - t1
    table = finish_table(cfg5, sub0, grp0, sub1, ids, desc, status, steps, inputs)
    print(f"Catalogues {loaded:.0f} s, tracking {per:.3f} s per galaxy, inputs {inputs_time:.0f} s; "
          f"estimated full run {(loaded + inputs_time + per * len(all_ids)) / 60:.0f} min")
    print("Tracking status:", table["tracking_status"].value_counts().to_dict())
    print(f"Quenched at {s1}: {table['quenched'].mean():.1%} of the galaxies followed with status ok")
    print("Missing or infinite inputs:", int((~np.isfinite(table[FINAL_INPUTS].to_numpy(dtype=float))).sum()))
    return table


def run_full(cfg):
    """All selected galaxies: tracking in resumable batches, inputs computed once, then the CSV."""
    from src.tng_extraction import lab_paths, load_catalogs, load_rownum, track_many
    from src.tng_lab04 import load_inputs_78
    t_start = time.time()
    cfg5 = period_config(cfg, snapshot_redshift(cfg, cfg["other_period"]["initial_snapshot"]))
    s0, s1 = cfg5["simulation"]["initial_snapshot"], cfg5["simulation"]["target_snapshot"]
    work = lab_paths(cfg5)["work"]
    batch_dir = work / "batches_lab05"
    batch_dir.mkdir(parents=True, exist_ok=True)

    sub0, grp0, sub1 = load_catalogs(cfg5)
    ids, cutflow = select_galaxies(cfg5, sub0)
    for c in cutflow:
        print(f"{c['cut']:<32} {c['remaining']:>9}", flush=True)

    inputs_file = batch_dir / "inputs.npz"
    if not inputs_file.exists():
        inputs = load_inputs_78(cfg5, ids)
        np.savez(batch_dir / "inputs.tmp.npz", ids=ids, **inputs)
        os.replace(batch_dir / "inputs.tmp.npz", inputs_file)
        print(f"Inputs at {s0} done after {(time.time() - t_start) / 60:.1f} min", flush=True)
    saved = np.load(inputs_file, allow_pickle=False)
    if not np.array_equal(saved["ids"], ids):
        sys.exit("inputs.npz is for other galaxies: delete batches_lab05 and rerun.")
    inputs = {name: saved[name] for name in saved.files if name != "ids"}

    rownum = load_rownum(cfg5, s0)
    f, tree = open_tree(cfg5)
    size = cfg["extraction"]["batch_size"]
    n_batches = (len(ids) + size - 1) // size
    for k, first in enumerate(range(0, len(ids), size)):
        out = batch_dir / f"batch_{k:03d}.npz"
        if out.exists():  # done in an earlier session
            continue
        chunk = ids[first:first + size]
        desc, status, steps = track_many(chunk, rownum, tree, s1)
        np.savez(batch_dir / f"batch_{k:03d}.tmp.npz", ids=chunk, desc=desc, status=status, steps=steps)
        os.replace(batch_dir / f"batch_{k:03d}.tmp.npz", out)   # atomic: never a half-written batch
        print(f"batch {k + 1}/{n_batches}, elapsed {(time.time() - t_start) / 60:.1f} min", flush=True)
    f.close()

    parts = [np.load(p, allow_pickle=False) for p in sorted(batch_dir.glob("batch_[0-9][0-9][0-9].npz"))]
    if not np.array_equal(np.concatenate([p["ids"] for p in parts]), ids):
        sys.exit("Batches do not cover the galaxies exactly once: delete batches_lab05 and rerun.")
    table = finish_table(cfg5, sub0, grp0, sub1, ids,
                         np.concatenate([p["desc"] for p in parts]),
                         np.concatenate([p["status"] for p in parts]),
                         np.concatenate([p["steps"] for p in parts]), inputs)
    write_outputs(cfg5, table, cutflow, time.time() - t_start)


def write_outputs(cfg5, table, cutflow, seconds):
    """Write the CSV and its metadata (counts, status, SHA-256) in the Lab work folder."""
    import pandas as pd
    from src.features import FINAL_INPUTS
    from src.tng_extraction import lab_paths
    work = lab_paths(cfg5)["work"]
    csv_path = work / Path(cfg5["paths"]["lab05_table"]).name
    table.to_csv(csv_path, index=False, float_format="%.8g")
    followed = table["quenched"].notna()
    meta = {
        "created_unix": int(time.time()),
        "status": "complete",
        "simulation": cfg5["simulation"],
        "sample_selection": cfg5["sample_selection"],
        "cutflow": cutflow,
        "tracking_status_counts": table["tracking_status"].value_counts().to_dict(),
        "n_rows": int(len(table)),
        "n_scored": int(followed.sum()),
        "n_quenched": int(table.loc[followed, "quenched"].sum()),
        "quenched_share": round(float(table.loc[followed, "quenched"].mean()), 4),
        "inputs": FINAL_INPUTS,
        "runtime_seconds": round(seconds, 1),
        "versions": {"numpy": np.__version__, "pandas": pd.__version__},
        "sha256": hashlib.sha256(csv_path.read_bytes()).hexdigest(),
    }
    (work / Path(cfg5["paths"]["lab05_metadata"]).name).write_text(json.dumps(meta, indent=1))
    print(json.dumps({k: meta[k] for k in ("n_rows", "tracking_status_counts", "n_scored", "quenched_share",
                                           "runtime_seconds", "sha256")}, indent=1), flush=True)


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
