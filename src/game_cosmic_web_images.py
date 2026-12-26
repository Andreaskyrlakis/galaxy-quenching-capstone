"""Galaxy game: page images of the cosmic web from the Lab projection (src.game_cosmic_web), on the PC.

Input:  data/game/cosmic_web/web_<snap>.npy (log10 gas surface density, 2880 x 5120) and web_<snap>.json
Output: docs/game/bg/ (small, committed with the page, which shows them in screen mode at low opacity)
          web-desktop.jpg (2560 x 1440, <= 350 KB), web-phone.jpg (1080 x 1920, <= 180 KB)
              greyscale: empty space black, filaments and knots light, soft
          web-desktop-colour.jpg, web-phone-colour.jpg   amber dust on a deep blue-black, the background mood
          web.json                                       what the images show (simulation, snapshot, slice)
The box is periodic in x, so each image is a window shifted along x (nothing is mirrored or moved inside it),
chosen so the densest knots stay out of the text: the left third on a computer, the top half on a phone.

Usage, from the repository root on the PC:
    python -m src.game_cosmic_web_images --snap 78
"""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image

# Block map of this file:
#   0. SETTINGS            folders, the tone limits, the softening, the file size limits, the colour stops
#   3. RENDERING           tone(), colorize(), save(), quiet_shift(): from log density to JPEG pictures
#   4. RUNNING THE SCRIPT  main(): loads the Lab projection, makes the four images and writes web.json

# =====================================================================
# 0. SETTINGS
# =====================================================================
# Where the projection is read and where the page images go, plus the choices
# that set how the picture looks: contrast limits, softening, colours, file sizes.
ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "game" / "cosmic_web"
OUT = ROOT / "docs" / "game" / "bg"
LOW_PCT, HIGH_PCT = 35, 99.97          # voids sit at black; only the densest nodes reach white
GAMMA = 1.0                            # log density straight: rich mid-tones, the page sets it faint
SOFT_PX = 2.0                          # Gaussian softening at the computed 5120 x 2880 (1 px on the page image)
LIMIT_KB = {"desktop": 350, "phone": 180}
# colour: deep blue-black voids, faint brown wisps, amber filaments, pale gold nodes (filaments lifted: ** 0.75)
STOPS = [(0.00, "#02040a"), (0.10, "#080d1c"), (0.28, "#2e1d16"), (0.50, "#7a4a22"), (0.75, "#c98a48"),
         (0.92, "#ecc286"), (1.00, "#fbecd2")]
COLOR_LIFT = 0.75


# =====================================================================
# 3. RENDERING: from log density to pictures
# =====================================================================
# Small helpers: map the density to 0..1, colour it, save it as a light JPEG, and
# choose which part of the periodic box to show so the bright knots avoid the text.
def tone(web):
    """Map the log density to 0..1 between two percentiles (voids black, densest knots white)."""
    lo, hi = np.percentile(web, [LOW_PCT, HIGH_PCT])
    return np.clip((web - lo) / (hi - lo), 0, 1) ** GAMMA


def colorize(v):
    """Turn values in 0..1 into RGB colours by interpolating between the colour STOPS."""
    xs = np.array([s for s, _ in STOPS])  # the position of each stop on 0..1
    # each hex colour "#rrggbb" as three numbers 0..255
    rgb = np.array([[int(c[i:i + 2], 16) for i in (1, 3, 5)] for _, c in STOPS], dtype=float)
    # I interpolate red, green and blue separately
    return np.stack([np.interp(v, xs, rgb[:, k]) for k in range(3)], axis=-1)


def save(array, path, size, limit_kb):
    """JPEG at the best quality that fits the size limit."""
    image = Image.fromarray(np.round(array).astype(np.uint8)).resize(size, Image.LANCZOS)
    for quality in range(90, 40, -4):  # I lower the quality step by step until the file is small enough
        image.save(path, "JPEG", quality=quality, optimize=True, progressive=True)
        if path.stat().st_size <= limit_kb * 1000:
            break
    return path.stat().st_size // 1000, quality


def quiet_shift(v, width, area):
    """x shift (periodic box) of a window of this width with the least knot light inside area (rows, cols)."""
    knots = v ** 4                                   # weighs the bright knots, not the faint web
    best, best_shift = None, 0
    for shift in range(0, v.shape[1], 32):
        # I slide the window along x; the box wraps around so nothing is cut
        window = np.roll(knots, -shift, axis=1)[:, :width]
        rows, cols = area(window.shape)
        score = window[rows, cols].sum()
        if best is None or score < best:
            best, best_shift = score, shift
    return best_shift


# =====================================================================
# 4. RUNNING THE SCRIPT: load, render the desktop and phone images, write them
# =====================================================================
# main() reads the projection made on the Lab, softens and tones it, picks the
# quietest window for a computer and for a phone, then saves the JPEGs and web.json.
def main():
    """Make the desktop and phone background images (grey and colour) and their web.json."""
    from scipy.ndimage import gaussian_filter
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--snap", type=int, default=78)
    args = parser.parse_args()
    web = np.load(SRC / f"web_{args.snap}.npy").astype(np.float32)
    meta = json.loads((SRC / f"web_{args.snap}.json").read_text())
    # I soften by 2 px, wrapping in x because the box is periodic, then map to 0..1
    v = tone(gaussian_filter(web, SOFT_PX, mode=("nearest", "wrap")))
    h, w = v.shape
    pw = h * 9 // 16  # width of a 9:16 phone window cut from the full height
    # desktop: the left third stays quiet (text side); phone: the top half stays quiet
    shifts = {"desktop": quiet_shift(v, w, lambda s: (slice(None), slice(0, s[1] // 3))),
              "phone": quiet_shift(v, pw, lambda s: (slice(0, s[0] // 2), slice(None)))}
    views = {"desktop": (np.roll(v, -shifts["desktop"], axis=1), (2560, 1440)),
             "phone": (np.roll(v, -shifts["phone"], axis=1)[:, :pw], (1080, 1920))}
    OUT.mkdir(parents=True, exist_ok=True)
    files = {}
    for name, (block, size) in views.items():
        files[f"web-{name}.jpg"] = save(block * 255, OUT / f"web-{name}.jpg", size, LIMIT_KB[name])
        files[f"web-{name}-colour.jpg"] = save(colorize(block ** COLOR_LIFT), OUT / f"web-{name}-colour.jpg", size,
                                               LIMIT_KB[name])
    box_mpc = meta["box_ckpc_h"] / 1000 / 0.6774  # box side in comoving Mpc (h = 0.6774)
    (OUT / "web.json").write_text(json.dumps({
        "simulation": meta["simulation"], "snapshot": meta["snapshot"], "redshift": round(meta["redshift"], 3),
        "what": "projected gas density of a slice through the whole simulation box",
        "width_mpc_comoving": round(box_mpc, 1), "slice_mpc_comoving": round(meta["slab_ckpc_h"] / 1000 / 0.6774, 1),
        "x_shift_mpc": {k: round(s / w * box_mpc, 1) for k, s in shifts.items()},
        "files_kb_quality": files}, indent=1))
    print(files, shifts)


if __name__ == "__main__":
    main()
