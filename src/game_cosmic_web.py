"""Galaxy game: background image of the cosmic web, projected from the simulation (TNG JupyterLab only).

The gas of a thick slice through the whole TNG100 box is projected along z: surface density of gas mass,
each cell spread over a Gaussian of its own size (radius from mass and density), so the filaments, the
nodes where they meet and the empty voids come straight from the simulation, nothing is drawn.

TNG100-3 is used: the same 75 Mpc/h box and initial conditions as TNG100-1 (the game's simulation), at a
lower resolution (455^3 gas cells instead of 1820^3). On the scale of the cosmic web (Mpc) the two show the
same filaments; the lower resolution makes the whole box readable in minutes on the Lab.

Output (work folder, cosmic_web/): web_<snap>.npy, float32 log10 surface density (rows = y, columns = x),
width = the whole box, height = 9/16 of it; the PC turns it into the page images (src.game_cosmic_web_images).

Usage, from the repository root inside the TNG JupyterLab:
    nice -n 10 python -m src.game_cosmic_web --snap 78
"""
import argparse
import json
import time

import numpy as np
from scipy.ndimage import gaussian_filter

from src.config import load_config
from src.tng_extraction import lab_paths

# Block map of this file:
#   0. SETTINGS          the simulation, the image size, the slice thickness, the blur
#   1. DATA              inside main(): the options, the box header and the gas cells of the snapshot
#   2. DATA PROCESSING   inside main(): choosing the slice, the size of each cell, the cells in the window
#   3. RENDERING         inside main(): spreading each cell's mass over a Gaussian, then the log density
#   4. WRITING THE FILES inside main(): the .npy image and the .json that describes it
#   5. RUNNING THE SCRIPT

# =====================================================================
# 0. SETTINGS
# =====================================================================
# The fixed choices of the picture: which simulation, how many pixels, how thick
# the slice of the box is, and how wide the blur of each gas cell is.
SIM = "TNG100-3"
WIDTH, HEIGHT = 5120, 2880            # computed at 2 x the 2560 x 1440 page image
SLAB = 15000.0                        # slice thickness along z (ckpc/h), a fifth of the box
SIGMA_PER_RADIUS = 0.7                # Gaussian sigma = 0.7 x the cell radius
N_BINS = 12                           # cells grouped by size, one blur per group


# =====================================================================
# 1. DATA: the options, the box header and the gas cells
# =====================================================================
# main() does the whole job in one go; its four steps are marked below as blocks 1 to 4.
def main():
    """Project the gas of a slice of the box into a log surface-density image and save it."""
    # I import the TNG reader here because it only exists on the TNG JupyterLab
    import illustris_python as il
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--snap", type=int, default=78)
    parser.add_argument("--z0", type=float, default=None, help="slice start along z (ckpc/h); default: densest")
    args = parser.parse_args()
    cfg = load_config()
    # I point to TNG100-3 instead of TNG100-1 (same box, lower resolution)
    base = str(lab_paths(cfg)["base"]).replace("TNG100-1", SIM)
    out = lab_paths(cfg)["work"] / "cosmic_web"
    out.mkdir(parents=True, exist_ok=True)
    header = il.groupcat.loadHeader(base, args.snap)
    box = float(header["BoxSize"])  # box side, in ckpc/h
    t0 = time.time()
    # I only need where each gas cell is, its mass and its density
    gas = il.snapshot.loadSubset(base, args.snap, "gas", fields=["Coordinates", "Masses", "Density"])
    pos, mass, rho = gas["Coordinates"], gas["Masses"].astype(np.float64), gas["Density"].astype(np.float64)
    print(f"{len(mass):,} gas cells read in {time.time() - t0:.0f} s", flush=True)
    # =====================================================================
    # 2. DATA PROCESSING: the slice, the size of each cell, the cells in the window
    # =====================================================================
    # I choose a slice of thickness SLAB along z, give each gas cell a radius from
    # its mass and density, and keep only the cells that fall in the picture.
    if args.z0 is None:                # the slice with the most structure: highest spread of mass along z
        counts, edges = np.histogram(pos[:, 2], bins=60, range=(0, box), weights=mass)
        k = int(round(SLAB / box * 60))  # number of z bins that make one slice
        rolled = np.array([np.std(np.log10(1 + np.roll(counts, -i)[:k])) for i in range(60)])
        z0 = float(edges[int(np.argmax(rolled))])
    else:
        z0 = args.z0
    dz = (pos[:, 2] - z0) % box  # distance above z0, wrapped around because the box is periodic
    keep = dz < SLAB
    x, y = pos[keep, 0], pos[keep, 1]
    # radius of a sphere with the cell's mass and density
    m, r = mass[keep], (3 * mass[keep] / (4 * np.pi * rho[keep])) ** (1 / 3)
    del gas, pos, mass, rho  # I free the memory of the full snapshot
    px = box / WIDTH  # size of one pixel, in ckpc/h
    height_kpc = box * HEIGHT / WIDTH
    y0 = (box - height_kpc) / 2  # I centre the 16:9 window on the middle of the box in y
    y = (y - y0) % box                 # rows 0..HEIGHT cover y0..y0+height
    # I keep a margin so the blur of cells just outside still enters the image
    inside = y < height_kpc + 6 * r.max()
    x, y, m, r = x[inside], y[inside], m[inside], r[inside]
    # =====================================================================
    # 3. RENDERING: each cell spread over a Gaussian of its own size
    # =====================================================================
    # Blurring every cell separately would be too slow, so I group the cells by blur
    # size, add up each group's mass on the pixel grid and blur the group once.
    sig = np.maximum(SIGMA_PER_RADIUS * r / px, 0.6)  # blur in pixels, at least 0.6 px
    edges = np.geomspace(sig.min(), sig.max() * 1.0001, N_BINS + 1)  # group limits, evenly spaced in log
    pad = int(np.ceil(4 * edges[-1]))  # empty rows above and below so the blur does not spill off the image
    image = np.zeros((HEIGHT + 2 * pad, WIDTH))
    for lo, hi in zip(edges[:-1], edges[1:]):
        sel = (sig >= lo) & (sig < hi)
        if not sel.any():
            continue
        # mass of the group in each pixel
        h, _, _ = np.histogram2d(y[sel] / px + pad, x[sel] / px, bins=(HEIGHT + 2 * pad, WIDTH),
                                 range=((0, HEIGHT + 2 * pad), (0, WIDTH)), weights=m[sel])
        # y edges stay empty, x wraps around (periodic box)
        image += gaussian_filter(h, np.sqrt(lo * hi), mode=("constant", "wrap"))
        print(f"  sigma {np.sqrt(lo * hi):.1f} px: {sel.sum():,} cells ({time.time() - t0:.0f} s)", flush=True)
    image = image[pad:pad + HEIGHT] / (px * px)          # 1e10 Msun/h per (ckpc/h)^2
    # I add the smallest positive value so empty pixels do not give log10(0)
    web = np.log10(image + image[image > 0].min()).astype(np.float32)
    # =====================================================================
    # 4. WRITING THE FILES: the image and its description
    # =====================================================================
    # The image goes to a .npy file and its settings to a .json next to it, so the PC
    # can make the page images later (src.game_cosmic_web_images).
    np.save(out / f"web_{args.snap}.npy", web)
    (out / f"web_{args.snap}.json").write_text(json.dumps({
        "simulation": SIM, "snapshot": args.snap, "redshift": float(header["Redshift"]), "box_ckpc_h": box,
        "slab_z0_ckpc_h": z0, "slab_ckpc_h": SLAB, "y0_ckpc_h": y0, "shape": [HEIGHT, WIDTH],
        "cells": int(len(m)), "sigma_per_radius": SIGMA_PER_RADIUS}))
    print(f"done in {time.time() - t0:.0f} s: z0 {z0:.0f}, {len(m):,} cells", flush=True)


# =====================================================================
# 5. RUNNING THE SCRIPT
# =====================================================================
# Run from the command line: python -m src.game_cosmic_web --snap 78
if __name__ == "__main__":
    main()
