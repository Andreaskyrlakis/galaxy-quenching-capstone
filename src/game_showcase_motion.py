"""Galaxy game: films of the showcase galaxies with the particles really moving (TNG JupyterLab only).

Same timeline, framing, camera orbit, labels and file names as src.tng_game_render, but between two snapshots
the particles move instead of the images blending:

  * every gas cell and star is matched by ParticleIDs between consecutive snapshots (72..84);
  * a matched particle moves in cylindrical coordinates of the disc (radius, angle, height): it turns about
    the centre at a steady rate by the angle between its two positions plus the whole number of turns
    closest to its mean angular speed (from the velocities at both snapshots), while its radius and height
    go straight from one value to the other. So a star that turns between two snapshots turns rather than
    cutting across, and it never leaves the range of radius and height it had at the two snapshots. Close
    to the centre (R < 0.5 kpc) it goes straight in x, y, z. The velocities set only the number of turns:
    used as curve tangents they overshoot, since the 0.15 to 0.2 Gyr between snapshots is longer than the
    inner orbits and the vertical oscillations. These paths are estimates between two saved moments;
  * a particle present only at the first snapshot (a gas cell that formed a star, merged into a neighbour
    or left the region) fades out in place; one present only at the second (a new star, a cell split off a
    parent, a newcomer) fades in in place. Mass, size and light are interpolated;
  * gas: surface density with cubic-spline kernels of 1.6 x the cell radius, computed at 3840 x 2160 and
    averaged to 1920 x 1080; stars inset: g, r, i light, Gaussian of 0.4 x StellarHsml, at 1440 x 1440 averaged
    to 720 x 720, shown 540 px tall (half the film height) in the bottom-right corner on a black frame;
  * colour with meaning: the gas map is icy blue while the galaxy forms stars and turns amber as it switches
    off. The mix follows the galaxy's own specific star formation rate (interpolated in log between snapshots):
    icy above 10^-10.7 per year, amber below 10^-11.0 (the game's "switched off" line), smooth in between.

Usage, from the repository root inside the TNG JupyterLab:
    nice -n 10 python -m src.game_showcase_motion --id 269639 --preview 175 255   # frames 175..254: stills + clip
    nice -n 10 python -m src.game_showcase_motion --id 269639                     # the whole film
Output: game_render_motion/<id>/ (renders/, past.mp4, past_clean.mp4, past_stars.mp4, future..., frames.json).
"""
import argparse
import json
import shutil
import time

import numpy as np

from src.config import load_config
from src.tng_extraction import lab_paths
from src.tng_game_render import (DECISION, FIRST, GAS_SHAPE, LAST, RENDER_DIR, STAR_KERNEL, Clock,
                                 camera_angle, compose_films, gas_to_uint8, light_table, open_tree, periodic,
                                 save_png, schedule, splat, splat_spline, stars_to_rgb, stellar_light, view)

# Block map of this file:
#   0. SETTINGS            folder, supersampling, kernels, inner radius, inset size, the icy and amber palettes
#   1. DATA                load_snapshot(), empty(): the gas cells and stars of one snapshot, with ids and velocities
#   2. DATA PROCESSING     hermite(), smooth(), Pair: particles matched between two snapshots and moved in between
#   3. RENDERING           gas_image(), star_image(), palette_luts(): the gas and star images and the colour of each frame
#   4. WRITING THE FILES   render(), preview(), main(): every frame saved as PNG, then a preview clip or the whole films
#   5. RUNNING THE SCRIPT

# =====================================================================
# 0. SETTINGS
# =====================================================================
# Fixed choices of the motion films: where they are written, how fine the images are
# computed, the kernels, the size of the stars inset and the two gas palettes.
MOTION_DIR = "game_render_motion"
SS = 2                                          # supersampling
GAS_SUPPORT = 1.6                               # spline support in cell radii
KMS_TO_KPC_GYR = 1.0227
R_INNER = 0.5                                   # kpc: inside, the curve is built in x, y, z
STAR_SHAPE = (720, 720)                         # stars inset (and stars film), larger than the 480 of the other films
INSET_PX = 540                                  # its size in the 1920 x 1080 film (half the height): the gas core stays clear
ICY = ["#000000", "#0a1a2c", "#4f86b8", "#cfe6fb", "#ffffff"]
AMBER = ["#000000", "#2e1200", "#a85400", "#ffc65c", "#fff6e0"]
ICY_ABOVE, AMBER_BELOW = -10.7, -11.0           # log sSFR [1/yr]


# =====================================================================
# 1. DATA: the particles of one snapshot
# =====================================================================
# I read the gas cells and stars of the galaxy's group, keep those within the film's
# radius, and turn them into the disc frame with their ids, velocities, weights and sizes.
def load_snapshot(cfg, snap, row, tree, rotation, radius, clock, table):
    """Gas and stars of the galaxy's group within `radius` kpc, disc frame, with ids and velocities (km/s)."""
    import illustris_python as il
    base = lab_paths(cfg)["base"]
    h, box = cfg["simulation"]["hubble_h"], cfg["simulation"]["box_size_ckpc_h"]
    a = 1 / (1 + float(il.groupcat.loadHeader(base, snap)["Redshift"]))  # scale factor of this snapshot
    centre = np.asarray(tree["SubhaloPos"][row], dtype=np.float64)
    group, sid = int(tree["SubhaloGrNr"][row]), int(tree["SubfindID"][row])
    # the galaxy's own velocity, removed so it stands still
    v_gal = np.asarray(il.groupcat.loadSingle(base, snap, subhaloID=sid)["SubhaloVel"], dtype=np.float64)

    def place(coords, vel):
        """Positions (physical kpc, disc frame) and velocities (km/s, relative to the galaxy) inside the radius."""
        pos = periodic(np.asarray(coords, dtype=np.float64) - centre, box) * a / h
        keep = np.einsum("ij,ij->i", pos, pos) < radius ** 2  # inside the sphere of this radius
        # peculiar velocity in km/s, minus the galaxy's
        v = np.asarray(vel, dtype=np.float64)[keep] * np.sqrt(a) - v_gal
        return pos[keep] @ rotation.T, v @ rotation.T, keep

    out = {"t": float(clock.age(a)), "a": a}  # the age of the universe at this snapshot (Gyr)
    g = il.snapshot.loadHalo(base, snap, group, "gas", fields=["Coordinates", "Velocities", "Masses", "Density",
                                                               "ParticleIDs"])
    if g["count"]:
        pos, vel, keep = place(g["Coordinates"], g["Velocities"])
        m = g["Masses"][keep].astype(np.float64)
        # cell radius from volume = mass / density, in kpc
        r_cell = (3 * m / g["Density"][keep] / (4 * np.pi)) ** (1 / 3) * a / h
        out["gas"] = {"id": g["ParticleIDs"][keep].astype(np.int64), "pos": pos, "vel": vel,
                      # mass in Msun; size at least 0.2 kpc
                      "w": [m * 1e10 / h], "size": np.maximum(r_cell, 0.2)}
    else:
        out["gas"] = empty(1)
    s = il.snapshot.loadHalo(base, snap, group, "stars", fields=["Coordinates", "Velocities", "ParticleIDs",
                                                                 "GFM_InitialMass", "GFM_Metallicity",
                                                                 "GFM_StellarFormationTime", "StellarHsml"])
    if s["count"]:
        # star particles only (wind particles have a formation time <= 0)
        real = s["GFM_StellarFormationTime"] > 0
        pos, vel, keep = place(s["Coordinates"][real], s["Velocities"][real])
        born = s["GFM_StellarFormationTime"][real][keep]
        age = np.maximum(clock.age(a) - clock.age(born), 1e-4)  # star age in Gyr
        m0 = s["GFM_InitialMass"][real][keep].astype(np.float64) * 1e10 / h  # mass at birth, in Msun
        # g, r, i light from the age, metallicity and birth mass
        L = stellar_light(table, np.log10(age * 1e9), np.log10(np.maximum(s["GFM_Metallicity"][real][keep], 1e-5)), m0)
        out["stars"] = {"id": s["ParticleIDs"][real][keep].astype(np.int64), "pos": pos, "vel": vel,
                        "w": [L[0], L[1], L[2]],
                        "size": np.maximum(STAR_KERNEL * s["StellarHsml"][real][keep] * a / h, 0.15)}
    else:
        out["stars"] = empty(3)
    return out


def empty(k):
    """An empty particle set with k weights (when the group has no gas or no stars)."""
    return {"id": np.zeros(0, np.int64), "pos": np.zeros((0, 3)), "vel": np.zeros((0, 3)),
            "w": [np.zeros(0)] * k, "size": np.zeros(0)}


# =====================================================================
# 2. DATA PROCESSING: moving the particles between two snapshots
# =====================================================================
# Each particle found at both snapshots (same ParticleID) turns about the disc axis
# and slides in radius and height; the others fade out or in where they are.
def hermite(q0, q1, m0, m1, s):
    """Cubic Hermite curve from q0 to q1 with tangents m0, m1, at fraction s (not used by the paths now)."""
    s2, s3 = s * s, s * s * s
    return (2 * s3 - 3 * s2 + 1) * q0 + (s3 - 2 * s2 + s) * m0 + (-2 * s3 + 3 * s2) * q1 + (s3 - s2) * m1


def smooth(u):
    """Smooth step from 0 to 1: starts and ends flat."""
    return u * u * (3 - 2 * u)


class Pair:
    """Particles of one kind at two snapshots, matched by id, ready to be placed at any fraction u."""

    def __init__(self, A, B, dt):
        self.dt = dt
        # indices of the particles present at both snapshots (same ParticleID)
        ia, ib = np.intersect1d(A["id"], B["id"], assume_unique=False, return_indices=True)[1:]
        only_a = np.setdiff1d(np.arange(len(A["id"])), ia)  # present only at the first snapshot
        only_b = np.setdiff1d(np.arange(len(B["id"])), ib)  # present only at the second
        self.A, self.B, self.ia, self.ib, self.oa, self.ob = A, B, ia, ib, only_a, only_b
        # velocities in kpc/Gyr
        pa, pb, va, vb = A["pos"][ia], B["pos"][ib], A["vel"][ia] * KMS_TO_KPC_GYR, B["vel"][ib] * KMS_TO_KPC_GYR
        Ra, Rb = np.hypot(pa[:, 0], pa[:, 1]), np.hypot(pb[:, 0], pb[:, 1])  # distance from the disc axis
        self.inner = (Ra < R_INNER) | (Rb < R_INNER)  # near the centre they go straight in x, y, z
        Ras, Rbs = np.maximum(Ra, 1e-6), np.maximum(Rb, 1e-6)  # I avoid dividing by zero
        phia, phib = np.arctan2(pa[:, 1], pa[:, 0]), np.arctan2(pb[:, 1], pb[:, 0])  # angle around the axis
        wa = (pa[:, 0] * va[:, 1] - pa[:, 1] * va[:, 0]) / Ras ** 2          # rad / Gyr
        wb = (pb[:, 0] * vb[:, 1] - pb[:, 1] * vb[:, 0]) / Rbs ** 2
        raw = np.angle(np.exp(1j * (phib - phia)))  # angle from A to B, between -pi and pi
        # I add the whole number of turns closest to (mean angular speed x time)
        turns = np.round((0.5 * (wa + wb) * dt - raw) / (2 * np.pi))
        # radius, radial steps, start angle, total angle, angular steps; only Ra, Rb, phia and
        # the total angle are used to place the particles (the velocities only set the turns)
        self.cyl = (Ra, Rb, (pa[:, 0] * va[:, 0] + pa[:, 1] * va[:, 1]) / Ras * dt,
                    (pb[:, 0] * vb[:, 0] + pb[:, 1] * vb[:, 1]) / Rbs * dt,
                    phia, raw + 2 * np.pi * turns, wa * dt, wb * dt)
        self.pa, self.pb, self.va, self.vb = pa, pb, va * dt, vb * dt  # start and end positions

    def at(self, u):
        """Positions, weights (list) and sizes of all particles shown at fraction u in [0, 1]."""
        A, B = self.A, self.B
        Ra, Rb, dRa, dRb, phia, dphi, dpa, dpb = self.cyl
        R = (1 - u) * Ra + u * Rb  # radius goes straight from Ra to Rb
        phi = phia + u * dphi  # angle turns at a steady rate
        z = (1 - u) * self.pa[:, 2] + u * self.pb[:, 2]  # height goes straight
        pos = np.column_stack([R * np.cos(phi), R * np.sin(phi), z])
        cart = (1 - u) * self.pa + u * self.pb
        pos[self.inner] = cart[self.inner]  # near the centre: a straight line in x, y, z
        fade_out, fade_in = 1 - smooth(u), smooth(u)  # particles seen only once fade smoothly
        k = len(A["w"])
        # weights of matched particles interpolated, then those fading out and those fading in
        w = [np.concatenate([(1 - u) * A["w"][j][self.ia] + u * B["w"][j][self.ib],
                             fade_out * A["w"][j][self.oa], fade_in * B["w"][j][self.ob]]) for j in range(k)]
        # sizes interpolated in log
        size = np.concatenate([np.exp((1 - u) * np.log(A["size"][self.ia]) + u * np.log(B["size"][self.ib])),
                               A["size"][self.oa], B["size"][self.ob]])
        return np.concatenate([pos, A["pos"][self.oa], B["pos"][self.ob]]), w, size


# =====================================================================
# 3. RENDERING: gas image, stars image and the colour of each frame
# =====================================================================
# The particles at one moment are spread on a fine grid and averaged down (smooth
# edges); the gas colour goes from icy to amber as the galaxy stops forming stars.
def gas_image(pos, mass, size, angle, extent):
    """Gas surface density image seen at this camera angle, as the films' stored 8-bit levels."""
    shape = (GAS_SHAPE[0] * SS, GAS_SHAPE[1] * SS)  # computed SS times finer
    # positions seen from the camera, and which are in the frame
    x, y, keep = view(pos, angle, extent, extent[0])
    sums = splat_spline(x, y, GAS_SUPPORT * size[keep], [mass[keep]], extent, shape)[0]
    sigma = sums / ((extent[0] / shape[1]) * (extent[1] / shape[0]))  # mass per kpc^2
    # average of SS x SS blocks: back to the film size
    sigma = sigma.reshape(GAS_SHAPE[0], SS, GAS_SHAPE[1], SS).mean(axis=(1, 3))
    return gas_to_uint8(np.flipud(sigma))  # flipped so that y goes up


def star_image(pos, light, size, angle, extent):
    """Stars inset image: g, r, i light spread by Gaussians, turned into RGB."""
    shape = (STAR_SHAPE[0] * SS, STAR_SHAPE[1] * SS)
    x, y, keep = view(pos, angle, extent, extent[0])
    sums = splat(x, y, size[keep], [l[keep] for l in light], extent, shape)
    # light per kpc^2, flipped so that y goes up
    maps = np.flip(sums / ((extent[0] / shape[1]) * (extent[1] / shape[0])), axis=1)
    maps = maps.reshape(3, STAR_SHAPE[0], SS, STAR_SHAPE[1], SS).mean(axis=(2, 4))
    return stars_to_rgb(maps)


def palette_luts(frames, infos):
    """Colour table of every frame: icy <-> amber from the galaxy's specific star formation rate."""
    from matplotlib.colors import LinearSegmentedColormap
    from src.tng_game_render import GAS_SHOW, GAS_STORE
    lo, hi = GAS_STORE
    # where each stored gas level falls in the films' range
    t = np.clip((lo + (hi - lo) * np.arange(256) / 255 - GAS_SHOW[0]) / (GAS_SHOW[1] - GAS_SHOW[0]), 0, 1)
    icy = LinearSegmentedColormap.from_list("icy", ICY)(t)[:, :3]
    amber = LinearSegmentedColormap.from_list("amber", AMBER)(t)[:, :3]
    # log sSFR of the galaxy at each snapshot
    by = {i["snapshot"]: np.log10(max(i["sfr"], 1e-6) / i["stellar_mass"]) for i in infos}
    luts, mix = [], []
    for clip, sa, sb, u, w in frames:
        lv = (1 - u) * by[sa] + u * by[sb]  # log sSFR interpolated between the two snapshots
        # 0 = icy (forming stars), 1 = amber (switched off), smooth in between
        q = float(smooth(np.clip((ICY_ABOVE - lv) / (ICY_ABOVE - AMBER_BELOW), 0, 1)))
        # this frame's mix of the two palettes
        luts.append(np.round(((1 - q) * icy + q * amber) * 255).astype(np.uint8))
        mix.append(round(q, 4))
    return luts, mix


# =====================================================================
# 4. WRITING THE FILES: the frames, the preview and the films
# =====================================================================
# render() saves the gas and stars image of every frame as PNG; preview() makes a short
# test clip, and main() hands the frames to tng_game_render to assemble the films.
def render(cfg, gid, first=0, last=None):
    """Render the gas and stars PNG of frames first..last-1 with moving particles (frames already done are skipped)."""
    # the TNG reader only exists on the TNG JupyterLab
    import illustris_python as il
    import pandas as pd
    work = lab_paths(cfg)["work"]
    src_dir, out = work / RENDER_DIR / str(gid), work / MOTION_DIR / str(gid)
    (out / "renders").mkdir(parents=True, exist_ok=True)
    # I reuse the files of this galaxy's normal film
    for name in ("meta.json", "quantities.csv", "sf_gas.csv"):
        shutil.copy2(src_dir / name, out / name)
    meta = json.loads((out / "meta.json").read_text())
    infos = pd.read_csv(out / "quantities.csv").to_dict("records")
    rotation = np.asarray(meta["rotation_disc_axes"])
    gas_extent, star_extent = tuple(meta["gas_extent_kpc"]), tuple(meta["star_extent_kpc"])
    radius = 1.2 * meta["radius_kpc"]  # a bit beyond the film radius, so particles moving in are there
    base = lab_paths(cfg)["base"]
    clock = Clock(il.groupcat.loadHeader(base, DECISION))
    table = light_table(cfg, clock, work)
    f_tree, tree = open_tree(cfg)
    frames = schedule()  # each frame: clip, the two snapshots, the fraction u between them
    n = len(frames)
    last = n if last is None else last
    cache, pairs = {}, {}

    def snap(s):
        """The particles of snapshot s, read once and kept while needed."""
        if s not in cache:
            # I keep at most the previous snapshot in memory
            for old in [k for k in cache if k < s - 1]:
                del cache[old]
            cache[s] = load_snapshot(cfg, s, int(meta["rows"][str(s)]), tree, rotation, radius, clock, table)
            print(f"  {gid} snap {s} read ({len(cache[s]['gas']['id']):,} gas, {len(cache[s]['stars']['id']):,} stars)",
                  flush=True)
        return cache[s]

    t0 = time.time()
    for f in range(first, last):
        clip, sa, sb, u, w = frames[f]
        gpath, spath = out / "renders" / f"gas_m_{f:04d}.png", out / "renders" / f"stars_m_{f:04d}.png"
        need_gas, need_stars = not gpath.exists(), not spath.exists()
        if not (need_gas or need_stars):  # already rendered: a stopped run can continue
            continue
        if sa == sb or u == 0:  # exactly at a snapshot: nothing moves
            A = snap(sa)
            parts = {k: (A[k]["pos"], A[k]["w"], A[k]["size"]) for k in ("gas", "stars")}
        else:
            if (sa, sb) not in pairs:  # first frame of a new pair: I match the particles once
                pairs.clear()
                A, B = snap(sa), snap(sb)
                pairs[(sa, sb)] = {k: Pair(A[k], B[k], B["t"] - A["t"]) for k in ("gas", "stars")}
            parts = {k: p.at(u) for k, p in pairs[(sa, sb)].items()}
        angle = camera_angle(f, n)  # the slow camera orbit of the films
        if need_gas:
            pos, wts, size = parts["gas"]
            save_png(gas_image(pos, wts[0], size, angle, gas_extent), gpath)
        if need_stars:
            pos, wts, size = parts["stars"]
            save_png(star_image(pos, wts, size, angle, star_extent), spath)
        if f % 20 == 0:
            print(f"  {gid} frame {f}/{n} ({time.time() - t0:.0f} s)", flush=True)
    f_tree.close()
    return out, infos, frames, meta


def preview(out, infos, frames, meta, first, last):
    """Stills and a short clip of frames first..last-1 in the final look (gas, palette, framed stars inset)."""
    import subprocess
    from PIL import Image, ImageDraw
    luts, mix = palette_luts(frames, infos)
    k = GAS_SHAPE[0] / 720  # scale of the film compared with 720 px
    inset = INSET_PX
    # ffmpeg reads raw RGB frames from a pipe and writes an mp4
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{GAS_SHAPE[1]}x{GAS_SHAPE[0]}",
           "-r", "30", "-i", "-", "-vf", "noise=alls=1:allf=t,format=yuv420p", "-c:v", "libx264", "-crf", "17",
           "-preset", "slow", "-tune", "grain", "-threads", "2", "-movflags", "+faststart",
           str(out / f"preview_{first}_{last}.mp4")]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    picks = {first, (first + last) // 2, last - 1}  # the frames also saved as stills: first, middle, last
    for f in range(first, last):
        gas = np.asarray(Image.open(out / "renders" / f"gas_m_{f:04d}.png"))
        st = Image.open(out / "renders" / f"stars_m_{f:04d}.png").resize((inset, inset), Image.LANCZOS)
        img = Image.fromarray(luts[f][gas])  # the gas levels coloured with this frame's palette
        # corner of the inset
        x0, y0 = GAS_SHAPE[1] - inset - round(24 * k), GAS_SHAPE[0] - inset - round(24 * k)
        d = ImageDraw.Draw(img)
        # black frame behind the inset
        d.rectangle([x0 - 5, y0 - 5, x0 + inset + 4, y0 + inset + 4], fill=(0, 0, 0))
        img.paste(st, (x0, y0))
        d.rectangle([x0 - 1, y0 - 1, x0 + inset, y0 + inset], outline=(200, 200, 200), width=1)
        p.stdin.write(np.asarray(img).tobytes())  # the frame goes to ffmpeg
        if f in picks:
            img.save(out / f"preview_{f:04d}.png")
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError("ffmpeg failed for the preview")
    print("palette mix (0 icy, 1 amber):", mix[first], "->", mix[last - 1], flush=True)


def main():
    """Render one showcase galaxy: a preview of some frames, or the whole films."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--id", type=int, required=True)
    parser.add_argument("--preview", type=int, nargs=2, metavar=("FIRST", "LAST"))
    parser.add_argument("--inset", type=int, default=INSET_PX, help="stars inset size in the film (px)")
    args = parser.parse_args()
    cfg = load_config()
    if args.preview:
        out, infos, frames, meta = render(cfg, args.id, *args.preview)
        preview(out, infos, frames, meta, *args.preview)
        return
    out, infos, frames, meta = render(cfg, args.id)
    luts, mix = palette_luts(frames, infos)
    # the films are assembled by tng_game_render, with this palette and inset
    compose_films(out, infos, frames, meta, luts=luts, motion=True, inset_px=args.inset, star_shape=STAR_SHAPE)
    (out / "palette_mix.json").write_text(json.dumps(mix))
    (out / "DONE").write_text("motion films\n")
    print(f"{args.id}: motion films done", flush=True)


# =====================================================================
# 5. RUNNING THE SCRIPT
# =====================================================================
# Run from the repository root on the Lab: python -m src.game_showcase_motion --id 269639
if __name__ == "__main__":
    main()
