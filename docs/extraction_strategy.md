# Extraction strategy: linking snapshot 78 to snapshot 84

## The problem

A galaxy's row in the group catalog (`SubfindID`) is only valid for one snapshot. Row 384322 at snapshot 78 is a different object from row 384322 at snapshot 84; in the 14 known pairs the descendant is *never* at the same row (`tests/fixtures/known_pairs_78_84.json`). The link between snapshots is the SubLink merger tree.

## SubLink concepts used

| Field | Meaning |
|---|---|
| `SubhaloID` | Unique ID of a subhalo *inside the tree* (not the catalog row) |
| `SubfindID` | Catalog row at that tree entry's snapshot |
| `SnapNum` | Snapshot of the tree entry |
| `DescendantID` | `SubhaloID` of the descendant; −1 if none |
| `FirstProgenitorID` | `SubhaloID` of the main (most massive history) progenitor |
| offsets `Subhalo/SubLink/RowNum` | Row of each snapshot-78 subhalo in the tree file; −1 if absent |

## Method (implemented in `src/tng_extraction.py`)

1. Read `RowNum` for all subhalos of snapshot 78 (4.6 M int32, about 18 MB).
2. For each selected galaxy, start at its row and check that `SubfindID` matches.
3. Follow `DescendantID` until `SnapNum ≥ 84`. Inside one tree, IDs are stored contiguously, so the descendant's row is `row + (DescendantID − SubhaloID)`. The code **checks** at every step that the row reached holds that `SubhaloID`, and stops with an error otherwise.
4. At every step, if the descendant's `FirstProgenitorID` is not the current galaxy, the galaxy was absorbed by another one: status `merged`.
5. Classify each galaxy: `ok`, `merged`, `no_descendant`, `skipped_target_snapshot` (SubLink jumped from 83 to 85), `not_in_tree`.
6. Read snapshot-84 properties at the descendant's `SubfindID`.

Only five tree columns are read, a few rows per galaxy; the 443 GB file is never loaded. Galaxies are processed in batches of 500, each saved atomically to `/home/tnguser/capstone/batches/`, so an interrupted session resumes where it stopped.

## Why not `loadTree(onlyMDB=True)` for the whole sample

The official function is kept as a reference for a handful of galaxies. Its documented behaviour: the main descendant branch is "a single tree branch if and only if this subhalo lies on the MPB of its z=0 descendant"; otherwise it returns the full descendant tree (TNG scripts page, read 2 Nov 2026). For galaxy 411535 this meant 3,310 rows instead of 22. Reading rows in order would then give wrong descendants, which is why the TNG forum advises following `DescendantID` explicitly. It also reads every row between the root and the galaxy, which can be large for cluster satellites.

## Checks before, during and after

| Check | When | Status |
|---|---|---|
| Same logic reproduces the 14 API pairs from the downloaded branch files | on this PC | done: 14/14, 1 `merged` (411535) |
| Same logic on the Lab's `tree_extended.hdf5` (`--validate`) | before any extraction | done: 14/14 (13 ok, 1 merged), 1.9 s, peak memory 0.064 GB |
| Synthetic trees: ok, merged, lost, skipped snapshot, absent, broken contiguity | every code change (`pytest`) | done: tests pass |
| Cut-flow and status counts written to metadata | full run | done: 15,915 ok, 307 merged, 19 not_in_tree, 11 skipped_target_snapshot |
| SHA-256 of the CSV checked after download | after download | done: identical |

## Scientific consequences of excluded galaxies

- `merged` (about 1.4 % in the test of 500 galaxies): the descendant is another galaxy, so its SFR is not "our" galaxy's. Excluded from the main target and counted: 307 of 16,252 in the full run (1.9 %). Mergers are physically linked to quenching, so excluding them can slightly bias the sample towards isolated evolution.
- `not_in_tree` (19 of 16,252 star-forming galaxies, 0.1 %): negligible, reported.
- `skipped_target_snapshot`: 11 galaxies, excluded and counted. `no_descendant` does not occur.

## Resources (TNG JupyterLab)

2 CPUs, 10 GiB memory (cgroup v1 limit), Python 3.11.4. The full run of the main table took 931 s (15.5 minutes). A test on 500 galaxies peaked at 0.35 GB of memory. The run times of the other tables are in `data/README.md`.
