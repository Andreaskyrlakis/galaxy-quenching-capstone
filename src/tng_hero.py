"""Hero images of one TNG100 galaxy in stellar light, for the game's opening (TNG JupyterLab for the reading).

Light: g, r, i luminosity of every star particle from GFM_StellarPhotometrics (snapshot 84, a full
snapshot), spread with a Gaussian of 0.5 x StellarHsml (adaptive smoothing), shown as i -> red,
r -> green, g -> blue. Young stars are bluer and old stars redder by their own photometry; nothing
is painted by hand.

Optional dust (approximate, stated in the caption): a screen in front of the stars with
  tau_V = 0.5 x N_H(cold gas, column through the whole galaxy) x (Z / Zsun) / 1.87e21 cm^-2,
  A_band / A_V = 1.20 (g), 0.87 (r), 0.67 (i)  (Bohlin et al. 1978; Cardelli et al. 1989),
where "cold gas" = star-forming cells or cells below 10^4.5 K, and the factor 0.5 says that on
average half of the gas lies in front of the stars. Light from each pixel is dimmed by exp(-tau_band),
with tau_V capped at 4. Star kernels are at least 0.25 kpc wide (TNG100 resolution).

Tone mapping: asinh stretch of the summed light with a per-image brightness scale (99.5th percentile,
saved with the image; 99.9th for edge-on views), colour saturation x1.6 (x1.4 edge-on), then a soft glow (blur of the brightest light), as in
press images. The raw light maps are saved next to each image (_light.npz).

Usage in the Lab:
    python -m src.tng_hero --previews            # small previews of the candidates, three views each
    python -m src.tng_hero --render ID --view face|inclined|edge
"""
import argparse
import json
from pathlib import Path

import numpy as np

# candidates: initial_subfind_id at 78 (training sample) -> subfind id of the descendant at 84
# (descendant_subfind_id in data/processed/galaxies_prepared.csv)
CANDIDATES = {395850: 413565, 274028: 275448, 232625: 246718, 209806: 225987, 379674: 400868}
SNAP = 84
VIEWS = {"face": 0.0, "inclined": np.radians(60), "edge": np.radians(87)}
A_BAND = {"g": 1.20, "r": 0.87, "i": 0.67}
TAU_MAX = 4.0           # cap: dense centres of small satellites would otherwise turn into black pits


def tone_map(maps, scale, soft=0.05, glow=0.08, saturation=1.35):
    """g, r, i surface brightness -> RGB uint8: asinh stretch of the summed light, colour from the band
    ratios (saturation boosted by a fixed factor), and a soft glow around the brightest light."""
    from scipy.ndimage import gaussian_filter
    g, r, i = maps
    total = (g + r + i) / 3
    with np.errstate(invalid="ignore", divide="ignore"):
        lum = np.arcsinh(total / (soft * scale)) / np.arcsinh(1 / soft)
        factor = np.where(total > 0, lum / total, 0.0)
    rgb = np.stack([i * factor, r * factor, g * factor], axis=-1)
    mean = rgb.mean(axis=-1, keepdims=True)
    rgb = np.clip(mean + saturation * (rgb - mean), 0, None)
    bright = np.clip(rgb - 0.7, 0, None)
    sigma = max(rgb.shape[0] / 150, 1.0)
    rgb = rgb + glow * np.stack([gaussian_filter(bright[..., k], sigma) for k in range(3)], axis=-1) * 4
    peak = rgb.max(axis=-1, keepdims=True)
    rgb = np.where(peak > 1, rgb / np.maximum(peak, 1e-30), rgb)
    return np.round(np.clip(rgb, 0, 1) * 255).astype(np.uint8)


def dust_screen(cold_column_nh, metal_column_ratio):
    """tau_V of a screen holding half of the cold gas (see the module text)."""
    return 0.5 * cold_column_nh * metal_column_ratio / 1.87e21


def render(cfg, gid, view, shape, width_kpc, out, dust=True, wide=False, scale=None):
    import illustris_python as il
    from src.tng_extraction import lab_paths
    from src.tng_galleries import band_luminosity, face_on, _periodic
    from src.tng_physics_render import M_P, X_H, rotate_view, splat
    base = lab_paths(cfg)["base"]
    h, box = cfg["simulation"]["hubble_h"], cfg["simulation"]["box_size_ckpc_h"]
    sid = CANDIDATES[gid]
    a = 1 / (1 + float(il.groupcat.loadHeader(base, SNAP)["Redshift"]))
    sub = il.groupcat.loadSingle(base, SNAP, subhaloID=sid)
    centre = np.asarray(sub["SubhaloPos"], dtype=np.float64)
    r_half = float(sub["SubhaloHalfmassRadType"][4]) * a / h
    fields = ["Coordinates", "Velocities", "Masses", "GFM_StellarFormationTime", "GFM_StellarPhotometrics",
              "StellarHsml"]
    st = (il.snapshot.loadHalo(base, SNAP, int(sub["SubhaloGrNr"]), "stars", fields=fields) if wide
          else il.snapshot.loadSubhalo(base, SNAP, sid, "stars", fields=fields))
    real = st["GFM_StellarFormationTime"] > 0
    pos = _periodic(st["Coordinates"][real] - centre, box) * a / h
    vel = st["Velocities"][real] * np.sqrt(a)
    mass = st["Masses"][real].astype(np.float64)
    near = np.linalg.norm(pos, axis=1) < 4 * r_half
    rot = face_on(pos[near], vel[near], mass[near], r_half)
    x, y, z = rotate_view(pos @ rot.T, VIEWS[view])
    ext = (width_kpc, width_kpc * shape[0] / shape[1])
    keep = (np.abs(x) < ext[0] / 2 + 5) & (np.abs(y) < ext[1] / 2 + 5)
    L = band_luminosity(st["GFM_StellarPhotometrics"][real][keep])
    sigma = np.maximum(0.5 * st["StellarHsml"][real][keep] * a / h, 0.25)     # at least 0.25 kpc: no single-particle dots
    light = splat(x[keep], y[keep], sigma, L, ext, shape)
    pix = (ext[0] / shape[1]) * (ext[1] / shape[0])
    light = light / pix
    tau_v = np.zeros(shape)
    if dust:
        gas = il.snapshot.loadHalo(base, SNAP, int(sub["SubhaloGrNr"]), "gas",
                                   fields=["Coordinates", "Masses", "Density", "InternalEnergy", "ElectronAbundance",
                                           "StarFormationRate", "GFM_Metallicity"])
        from src.tng_physics_render import gas_properties
        gp = _periodic(gas["Coordinates"] - centre, box) * a / h
        props = gas_properties(gas["InternalEnergy"], gas["Density"], gas["ElectronAbundance"], a, h,
                               sfr=gas["StarFormationRate"], metallicity=gas["GFM_Metallicity"])
        cold = props["star_forming"] | (props["temperature_raw"] < 10 ** 4.5)
        gx, gy, _ = rotate_view(gp[cold] @ rot.T, VIEWS[view])
        m_g = gas["Masses"][cold].astype(np.float64) * 1e10 / h * 1.98847e33           # grams
        vol = gas["Masses"][cold] / gas["Density"][cold]
        gsig = np.maximum(0.8 * (3 * vol / (4 * np.pi)) ** (1 / 3) * a / h, 0.2)
        cols = splat(gx, gy, gsig, [m_g * X_H / M_P, m_g * X_H / M_P * props["metallicity"][cold]], ext, shape)
        area = pix * 3.085678e21 ** 2
        nh = cols[0] / area
        zr = np.where(cols[0] > 0, cols[1] / np.maximum(cols[0], 1e-30), 0)
        tau_v = np.minimum(dust_screen(nh, zr), TAU_MAX)
        light = light * np.exp(-tau_v[None] * np.array([A_BAND[b] for b in "gri"])[:, None, None])
    light = np.flip(light, axis=1)                                     # row 0 = top (+y up)
    pct, soft, sat = (99.9, 0.05, 1.4) if view == "edge" else (99.5, 0.03, 1.6)      # chosen on the previews
    scale = scale or float(np.percentile((light.sum(0) / 3)[light.sum(0) > 0], pct))
    np.savez_compressed(str(out).replace(".png", "_light.npz"), light=light.astype(np.float32),
                        tau_v=tau_v.astype(np.float32))
    from PIL import Image
    image = Image.fromarray(tone_map(light, scale, soft=soft, saturation=sat))
    image.save(out)
    image.save(str(out).replace(".png", ".jpg"), quality=93)
    meta = {"initial_subfind_id": gid, "subfind_id_84": sid, "snapshot": SNAP, "view": view,
            "width_kpc": width_kpc, "shape": list(shape), "brightness_scale_lsun_kpc2": scale,
            "dust": dust, "max_tau_v": float(tau_v.max()), "n_stars": int(keep.sum()),
            "stellar_mass": float(sub["SubhaloMassType"][4]) * 1e10 / h, "sfr": float(sub["SubhaloSFR"]),
            "r_half_kpc": r_half, "wide_field_with_group_stars": wide,
            "tone": {"percentile": pct, "soft": soft, "saturation": sat},
            "credit": "Rendered from IllustrisTNG TNG100-1 data"}
    Path(str(out).replace(".png", ".json")).write_text(json.dumps(meta, indent=1))
    return meta


def main():
    from src.config import load_config
    from src.tng_extraction import lab_paths
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--previews", action="store_true")
    parser.add_argument("--render", type=int)
    parser.add_argument("--view", default="inclined")
    parser.add_argument("--width", type=float, default=0)
    parser.add_argument("--px", type=int, default=3840)
    parser.add_argument("--wide", action="store_true")
    parser.add_argument("--no-dust", action="store_true")
    parser.add_argument("--square", action="store_true", help="square image (px x px) instead of 16:9")
    parser.add_argument("--scale", type=float, default=0, help="brightness scale [Lsun/kpc^2] (0 = from the image)")
    args = parser.parse_args()
    cfg = load_config()
    out = lab_paths(cfg)["work"] / "physics_maps" / "hero"
    out.mkdir(parents=True, exist_ok=True)
    if args.previews:
        for gid in CANDIDATES:
            for view in VIEWS:
                p = out / f"preview_{gid}_{view}.png"
                if not Path(str(p).replace(".png", "_light.npz")).exists():
                    m = render(cfg, gid, view, (360, 640), 80.0, p)
                    print(gid, view, f"{m['n_stars']:,} stars, max tau_V {m['max_tau_v']:.1f}", flush=True)
    else:
        w = args.width or (240.0 if args.wide else 80.0)
        shape = (args.px, args.px) if args.square else (args.px * 9 // 16, args.px)
        tag = ("wide" if args.wide else "close") + ("_square" if args.square else "")
        m = render(cfg, args.render, args.view, shape, w, out / f"hero_{args.render}_{args.view}_{tag}.png",
                   dust=not args.no_dust, wide=args.wide, scale=args.scale or None)
        print(json.dumps(m), flush=True)


if __name__ == "__main__":
    main()
