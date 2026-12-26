"""Galaxy game: still mock-ups of new looks for the showcase films (TNG JupyterLab only, no film).

One snapshot of one showcase galaxy, in the frame of its film (face-on rotation of snapshot 78 from
meta.json), 1920 x 1080, rendered at 3840 x 2160 and reduced (smooth edges). Real particles only.

Maps, computed once and saved (maps_<id>_<snap>.npz):
  * stellar light g, r, i: light of every star particle (the film's light table, built from the TNG
    photometry of snapshot 78), Gaussian of 0.3 x StellarHsml, at least 0.12 kpc (sharper than the opening image);
  * dust screen: tau_V = 0.5 x N_H(cold gas) x Z/Zsun / 1.87e21 cm^-2, capped at 4, with A_g, A_r, A_i =
    1.20, 0.87, 0.67 A_V; cold gas = star-forming cells or below 10^4.5 K (as the opening image);
  * gas surface density: cubic-spline kernels at the true cell size (support 1.6 x the cell radius).

Styles (A):  1 glow   - the opening image's look: asinh stretch, colours x1.2, soft glow of the brightest light;
             2 dust   - realistic: the same light dimmed by the dust screen, colours x1.1, no glow;
             3 game   - the films' look: gas density in magma with the game's fixed range, stars inset.
Contents (B, in the style given by --b-style): stars only; stars + gas inset; stars and gas in one image
(gas added as a faint magma glow under the starlight, screen blend).

Usage, from the repository root inside the TNG JupyterLab:
    nice -n 10 python -m src.game_showcase_mockups --id 395850 --snap 78
Output: game_showcase_mockups/<id>_<snap>_A1_glow.png ... _B3_blended.png and notes.json.
"""
import argparse
import json

import numpy as np

from src.config import load_config
from src.tng_extraction import lab_paths
from src.tng_game_render import (DECISION, GAS_KERNEL, RENDER_DIR, Clock, light_table, magma_lut, gas_to_uint8,
                                 open_tree, read_snapshot, splat, splat_spline, stars_to_rgb)

# Block map of this file:
#   0. SETTINGS            output size, supersampling, star and gas kernels, dust constants
#   3. RENDERING           tone(): light -> colours; maps(): reads the particles (with block 1 of
#                          tng_game_render) and computes the light, dust and gas maps; reduce(), compose():
#                          the A and B images; PALETTES, palette_lut(), gas_with_stars_inset(), palettes():
#                          the A3 look in other colour palettes
#   4. WRITING THE FILES   main(): computes or reloads the maps, saves the PNG mock-ups and notes.json
#   5. RUNNING THE SCRIPT

# =====================================================================
# 0. SETTINGS
# =====================================================================
# The size of the still, how much finer it is computed, how wide each star and gas
# cell is spread, and the dust constants (extinction per band, maximum optical depth).
OUT_SHAPE = (1080, 1920)
SS = 2                                   # supersampling factor
STAR_HSML, STAR_MIN = 0.3, 0.12          # star kernel: Gaussian of 0.3 x StellarHsml, at least 0.12 kpc
GAS_SUPPORT = 1.6                        # gas: cubic-spline support of 1.6 x the cell radius
A_BAND = np.array([1.20, 0.87, 0.67])    # g, r, i relative to V
TAU_MAX = 4.0


# =====================================================================
# 3. RENDERING: the maps and the mock-up images
# =====================================================================
# maps() reads the real particles of one snapshot and makes three maps (star light, dust,
# gas); the other functions turn those maps into the styled images compared here.
def tone(light, scale, soft, saturation, glow):
    """g, r, i light -> RGB float in 0..1 (asinh stretch of the summed light, colour from the band ratios)."""
    from scipy.ndimage import gaussian_filter
    g, r, i = light
    total = (g + r + i) / 3  # the total light, the mean of the three bands
    with np.errstate(invalid="ignore", divide="ignore"):
        # asinh stretch: linear for faint light, like a log for bright light
        lum = np.arcsinh(total / (soft * scale)) / np.arcsinh(1 / soft)
        factor = np.where(total > 0, lum / total, 0.0)  # how much each pixel is brightened
    rgb = np.stack([i * factor, r * factor, g * factor], axis=-1)  # red = i, green = r, blue = g
    mean = rgb.mean(axis=-1, keepdims=True)
    rgb = np.clip(mean + saturation * (rgb - mean), 0, None)  # I push the colours away from grey
    if glow:
        bright = np.clip(rgb - 0.7, 0, None)  # only the light above 0.7 glows
        sigma = max(rgb.shape[0] / 150, 1.0)
        # the glow is the blurred bright part, added on top
        rgb = rgb + glow * np.stack([gaussian_filter(bright[..., k], sigma) for k in range(3)], axis=-1) * 4
    # pixels brighter than 1 are scaled down, keeping their colour
    peak = rgb.max(axis=-1, keepdims=True)
    return np.clip(np.where(peak > 1, rgb / np.maximum(peak, 1e-30), rgb), 0, 1)


def maps(cfg, gid, snap, width, gas_width):
    """Stellar light, dust tau_V (same frame) and gas surface density (gas frame), at SS x the output size."""
    # the TNG reader only exists on the TNG JupyterLab
    import illustris_python as il
    from src.tng_physics_render import M_P, X_H, gas_properties
    from src.tng_game_render import periodic
    work = lab_paths(cfg)["work"]
    base = lab_paths(cfg)["base"]
    h, box = cfg["simulation"]["hubble_h"], cfg["simulation"]["box_size_ckpc_h"]
    meta = json.loads((work / RENDER_DIR / str(gid) / "meta.json").read_text())
    rotation = np.asarray(meta["rotation_disc_axes"])  # the film's face-on rotation, saved in meta.json
    row = int(meta["rows"][str(snap)])  # the galaxy's tree row at this snapshot
    clock = Clock(il.groupcat.loadHeader(base, DECISION))
    table = light_table(cfg, clock, work)
    f, tree = open_tree(cfg)
    radius = max(width, gas_width)  # I read far enough for both frames
    gas, stars, info = read_snapshot(cfg, snap, row, tree, rotation, radius, clock, table)
    centre = np.asarray(tree["SubhaloPos"][row], dtype=np.float64)  # the galaxy's centre (ckpc/h)
    group = int(tree["SubhaloGrNr"][row])  # its group, to load the group's gas for the dust
    f.close()
    shape = (OUT_SHAPE[0] * SS, OUT_SHAPE[1] * SS)  # I compute at SS times the output size

    def frame(w):
        """Width and height (16:9 like the output) of a frame w kpc wide."""
        return (w, w * shape[0] / shape[1])

    # stars: kernel STAR_HSML x StellarHsml (read_snapshot keeps 0.4 x), at least STAR_MIN kpc
    ext = frame(width)
    x, y, z = stars["pos"].T
    # stars inside the frame, with a 5 kpc margin for the blur
    keep = (np.abs(x) < ext[0] / 2 + 5) & (np.abs(y) < ext[1] / 2 + 5) & (np.abs(z) < width)
    # I undo read_snapshot's 0.4 factor and use STAR_HSML instead
    sig = np.maximum(stars["sigma"][keep] / 0.4 * STAR_HSML, STAR_MIN)
    pix = (ext[0] / shape[1]) * (ext[1] / shape[0])  # area of one pixel, in kpc^2
    # light per kpc^2 in g, r, i
    light = splat(x[keep], y[keep], sig, [stars["L_g"][keep], stars["L_r"][keep], stars["L_i"][keep]], ext, shape) / pix

    # dust: cold gas column and its metallicity, same frame
    a = info["scale_factor"]
    g = il.snapshot.loadHalo(base, snap, group, "gas", fields=["Coordinates", "Masses", "Density", "InternalEnergy",
                                                               "ElectronAbundance", "StarFormationRate", "GFM_Metallicity"])
    # positions relative to the centre, in physical kpc, turned face-on
    gp = periodic(np.asarray(g["Coordinates"], dtype=np.float64) - centre, box) * a / h @ rotation.T
    props = gas_properties(g["InternalEnergy"], g["Density"], g["ElectronAbundance"], a, h,
                           sfr=g["StarFormationRate"], metallicity=g["GFM_Metallicity"])
    # cold gas: star-forming, or colder than 10^4.5 K
    cold = (props["star_forming"] | (props["temperature_raw"] < 10 ** 4.5)) & (np.abs(gp[:, 2]) < width)
    m_g = g["Masses"][cold].astype(np.float64) * 1e10 / h * 1.98847e33  # gas mass in grams
    vol = g["Masses"][cold] / g["Density"][cold]  # cell volume
    # Gaussian of 0.8 x the cell radius, at least 0.2 kpc
    gsig = np.maximum(0.8 * (3 * vol / (4 * np.pi)) ** (1 / 3) * a / h, 0.2)
    # column of hydrogen atoms, and the same weighted by metallicity
    cols = splat(gp[cold, 0], gp[cold, 1], gsig, [m_g * X_H / M_P, m_g * X_H / M_P * props["metallicity"][cold]],
                 ext, shape)
    nh = cols[0] / (pix * 3.085678e21 ** 2)  # hydrogen column density N_H, in cm^-2
    # mean metallicity along each line of sight
    zr = np.where(cols[0] > 0, cols[1] / np.maximum(cols[0], 1e-30), 0)
    tau_v = np.minimum(0.5 * nh * zr / 1.87e21, TAU_MAX)  # tau_V from the formula of the docstring, capped
    del g, gp, props  # I free the memory

    # gas surface density in the gas frame, spline kernels at the true cell size
    gext = frame(gas_width)
    gx, gy, gz = gas["pos"].T
    gk = (np.abs(gx) < gext[0] / 2 + 5) & (np.abs(gy) < gext[1] / 2 + 5) & (np.abs(gz) < gas_width / 2)
    support = GAS_SUPPORT * gas["sigma"][gk] / GAS_KERNEL  # sigma / GAS_KERNEL is the true cell radius
    gpix = (gext[0] / shape[1]) * (gext[1] / shape[0])
    gas_map = splat_spline(gx[gk], gy[gk], support, [gas["mass"][gk]], gext, shape)[0] / gpix

    flip = lambda m: np.flip(m, axis=-2)                               # row 0 = top (+y up)
    return {"light": flip(light).astype(np.float32), "tau_v": flip(tau_v).astype(np.float32),
            "gas": flip(gas_map).astype(np.float32), "width": width, "gas_width": gas_width,
            "n_stars": int(keep.sum()), "n_gas": int(gk.sum()), "n_cold": int(cold.sum())}


def reduce(img):
    """Float RGB image in 0..1 -> 8-bit image reduced to the output size (smooth edges)."""
    from PIL import Image
    im = Image.fromarray(np.round(np.clip(img, 0, 1) * 255).astype(np.uint8))
    return im.resize((OUT_SHAPE[1], OUT_SHAPE[0]), Image.LANCZOS)


def compose(m, out, prefix, b_style):
    """Make the A and B images from the maps and save them; returns the file names and the brightness scale."""
    from PIL import Image, ImageDraw
    light, tau, gas = m["light"], m["tau_v"], m["gas"]
    nz = light.sum(0) / 3  # mean light per pixel
    scale = float(np.percentile(nz[nz > 0], 99.9))    # deep asinh stretch: the faint outer stars show
    dimmed = light * np.exp(-tau[None] * A_BAND[:, None, None])  # the light dimmed by the dust in each band
    styles = {
        "glow": tone(light, scale, soft=0.003, saturation=1.2, glow=0.08),
        "dust": tone(dimmed, scale, soft=0.003, saturation=1.1, glow=0.0),
    }
    lut = magma_lut() / 255.0
    gas_rgb = lut[gas_to_uint8(gas)]                                  # the films' colour range
    files = {}

    def save(img, name):
        """Save one image as <prefix>_<name>.png and remember its file name."""
        p = out / f"{prefix}_{name}.png"
        img.save(p)
        files[name] = p.name

    def with_inset(main, inset_rgb, label):
        """The main view with a second image inset bottom right, framed and labelled."""
        im = reduce(main)
        side = 420
        ins = reduce(inset_rgb).resize((side * 16 // 9, side), Image.LANCZOS)
        x0, y0 = OUT_SHAPE[1] - ins.width - 32, OUT_SHAPE[0] - ins.height - 32
        im.paste(ins, (x0, y0))
        d = ImageDraw.Draw(im)
        d.rectangle([x0 - 1, y0 - 1, x0 + ins.width, y0 + ins.height], outline=(200, 200, 200), width=1)
        d.text((x0 + 10, y0 + 6), label, fill=(225, 225, 225))
        return im

    # A: the three styles
    save(reduce(styles["glow"]), "A1_glow")
    save(reduce(styles["dust"]), "A2_dust")
    # A3: the films' look at its best: gas main view (spline kernels, supersampled), stars inset in the game's stretch
    st_game = stars_to_rgb(light) / 255.0
    save(with_inset(gas_rgb, st_game, f"stars, {m['width']:.0f} kpc"), "A3_game")

    # B: contents in the chosen style
    st = styles[b_style]
    save(reduce(st), f"B1_{b_style}_stars")
    save(with_inset(st, gas_rgb, f"gas, {m['gas_width']:.0f} kpc"), f"B2_{b_style}_stars_gas_inset")
    # blended: the gas map in the stars' frame (cropped from the wider gas view), faint, under the starlight
    from scipy.ndimage import zoom
    k = m["width"] / m["gas_width"]  # the stars' frame as a share of the gas frame
    H, W = gas.shape
    h0, w0 = int(round(H * (1 - k) / 2)), int(round(W * (1 - k) / 2))  # the margin to cut on each side
    crop = gas[h0:H - h0, w0:W - w0]
    # stretched back to the full size
    gas_same = zoom(crop, (H / crop.shape[0], W / crop.shape[1]), order=1)[:H, :W]
    g_rgb = lut[gas_to_uint8(gas_same)]
    blend = 1 - (1 - st) * (1 - 0.45 * g_rgb)  # screen blend: the gas adds light without darkening the stars
    save(reduce(blend), f"B3_{b_style}_blended")
    return files, scale


# colour palettes for the gas map (stops on the films' fixed range GAS_SHOW, 0 = faint, 1 = dense)
PALETTES = {
    "1_white": [(0, "#000000"), (0.35, "#141414"), (0.7, "#8a8a8a"), (1, "#ffffff")],    # black kept for the faint gas
    "2_icy": ["#000000", "#0a1a2c", "#4f86b8", "#cfe6fb", "#ffffff"],
    "3_navy_depth": ["#02030a", "#0a1640", "#2c4a8a", "#a9c2e8", "#ffffff"],
    "4_cosmic_web": ["#000000", "#08164f", "#0090c8", "#9ff0ff", "#ffffff"],
    "5_amber": ["#000000", "#2e1200", "#a85400", "#ffc65c", "#fff6e0"],
    "6_teal_violet": ["#05060c", "#1f1446", "#6a3a9e", "#38b6c2", "#effcff"],
}


def palette_lut(stops):
    """256-entry RGB table over the stored gas levels, with the colours spread over the films' range GAS_SHOW."""
    from matplotlib.colors import LinearSegmentedColormap
    from src.tng_game_render import GAS_SHOW, GAS_STORE
    lo, hi = GAS_STORE
    levels = lo + (hi - lo) * np.arange(256) / 255  # the log density of each of the 256 stored levels
    # where each level falls in the films' range
    t = np.clip((levels - GAS_SHOW[0]) / (GAS_SHOW[1] - GAS_SHOW[0]), 0, 1)
    return LinearSegmentedColormap.from_list("p", stops)(t)[:, :3]


def gas_with_stars_inset(gas_rgb, stars_rgb, label):
    """The A3 layout: gas as the main view, the stars inset bottom right on a dark frame (readable on any palette)."""
    from PIL import Image, ImageDraw
    im = reduce(gas_rgb)
    side = 420
    ins = reduce(stars_rgb).resize((side * 16 // 9, side), Image.LANCZOS)
    x0, y0 = OUT_SHAPE[1] - ins.width - 32, OUT_SHAPE[0] - ins.height - 32
    d = ImageDraw.Draw(im)
    d.rectangle([x0 - 5, y0 - 5, x0 + ins.width + 4, y0 + ins.height + 4], fill=(0, 0, 0))
    im.paste(ins, (x0, y0))
    d.rectangle([x0 - 1, y0 - 1, x0 + ins.width, y0 + ins.height], outline=(200, 200, 200), width=1)
    d.rectangle([x0, y0, x0 + 110, y0 + 24], fill=(0, 0, 0))
    d.text((x0 + 8, y0 + 6), label, fill=(225, 225, 225))
    return im


def palettes(m, out, prefix):
    """A3 in each palette of PALETTES (and the films' magma for reference)."""
    out.mkdir(parents=True, exist_ok=True)
    level = gas_to_uint8(m["gas"])
    stars_rgb = stars_to_rgb(m["light"]) / 255.0
    label = f"stars, {m['width']:.0f} kpc"
    names = {"0_magma_current": magma_lut() / 255.0, **{k: palette_lut(v) for k, v in PALETTES.items()}}
    for name, lut in names.items():
        gas_with_stars_inset(lut[level], stars_rgb, label).save(out / f"{prefix}_A3_{name}.png")
    return list(names)


# =====================================================================
# 4. WRITING THE FILES: the mock-ups of one galaxy and snapshot
# =====================================================================
# main() reads the options, computes the maps (or reloads them if already saved), then
# saves the PNG mock-ups and adds a line to notes.json.
def main():
    """Compute (or reload) the maps of one galaxy and snapshot, then save the mock-ups and notes.json."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--id", type=int, required=True)
    parser.add_argument("--snap", type=int, default=DECISION)
    parser.add_argument("--width", type=float, default=0, help="stars frame width in kpc (0 = 14 x r_half)")
    parser.add_argument("--b-style", default="glow", choices=["glow", "dust"])
    args = parser.parse_args()
    cfg = load_config()
    work = lab_paths(cfg)["work"]
    out = work / "game_showcase_mockups"
    out.mkdir(exist_ok=True)
    meta = json.loads((work / RENDER_DIR / str(args.id) / "meta.json").read_text())
    gas_width = float(meta["gas_extent_kpc"][0])  # the width of the film's gas view
    import pandas as pd
    q = pd.read_csv(work / RENDER_DIR / str(args.id) / "quantities.csv").set_index("snapshot")
    r_half = float(q.loc[DECISION, "half_mass_radius_stars_kpc"])  # stellar half-mass radius at snapshot 78
    # default stars width: 9 x r_half rounded to 5 kpc, between 30 kpc and the gas width
    width = args.width or float(np.clip(np.round(9 * r_half / 5) * 5, 30, gas_width))
    # the maps are slow to compute, so I save them and reload them the next time
    cache = out / f"maps_{args.id}_{args.snap}_{width:.0f}.npz"
    if cache.exists():
        z = np.load(cache)
        # single numbers come back as plain values
        m = {k: (z[k] if z[k].ndim else z[k].item()) for k in z.files}
    else:
        m = maps(cfg, args.id, args.snap, width, gas_width)
        np.savez_compressed(cache, **m)
    files, scale = compose(m, out, f"{args.id}_{args.snap}", args.b_style)
    notes = out / "notes.json"
    allnotes = json.loads(notes.read_text()) if notes.exists() else {}  # I add to the notes of earlier runs
    allnotes[f"{args.id}_{args.snap}"] = {"files": files, "stars_width_kpc": m["width"], "gas_width_kpc": m["gas_width"],
                                          "n_stars": m["n_stars"], "n_gas": m["n_gas"], "n_cold_gas": m["n_cold"],
                                          "brightness_scale": scale, "max_tau_v": float(m["tau_v"].max())}
    notes.write_text(json.dumps(allnotes, indent=1))
    print(json.dumps(allnotes[f"{args.id}_{args.snap}"]), flush=True)


# =====================================================================
# 5. RUNNING THE SCRIPT
# =====================================================================
# Run from the repository root on the Lab: python -m src.game_showcase_mockups --id 395850 --snap 78
if __name__ == "__main__":
    main()
