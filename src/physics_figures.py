"""Figures and films drawn from the physics maps made in the TNG Lab (src/tng_physics_render.py).

Runs on any computer with numpy, matplotlib and Pillow (films also need ffmpeg). One colour scale
per quantity, the same in the report figure and the films:

  quantity          colour map    range shown                 weight along the line of sight
  stars             greys         log Sigma_* 5.5 .. 9.5      sum (Msun / kpc^2); young stars (< 100 Myr) in blue
  temperature       Spectral_r    log T 4.0 .. 7.0 K          gas mass (star-forming cells at 10^3 K)
  entropy           plasma_r      log K -1 .. 3 keV cm^2      gas mass
  cooling time      viridis_r     log t_cool -2.5 .. 2.5 Gyr    mass of cooling, non-star-forming gas
  radial velocity   RdBu_r        -400 .. +400 km/s           gas mass; red = outflow, blue = inflow
  density           YlGnBu_r      log n_H -5 .. -1.5 cm^-3      gas mass
  pressure          PuRd          log P/k_B 1.5 .. 3.5 K cm^-3  gas mass
  metallicity       YlOrBr        log Z/Zsun -1.5 .. 0.5      gas mass
  star formation    magma         log Sigma_SFR -4 .. -0.5    sum (Msun / yr / kpc^2)
Arrows: mass-weighted gas velocity in the image plane, relative to the galaxy.

Group image (dark): colour = mass-weighted log T 4.5 .. 7.2 K (blue cold, violet, orange, pale yellow hot)
or line-of-sight velocity -600 .. +600 km/s (RdBu_r); brightness = log gas column 5.2 .. 7.8 Msun/kpc^2;
green = gas that belonged to the satellite at the tag snapshot (found again by ParticleIDs).
All maps show the gas of the host halo and of the FoF groups near it (loaded group by group): diffuse gas
outside every FoF group is not drawn, so the outer parts of the wide views look emptier than the simulation.
"""
import json
import subprocess
from pathlib import Path

import numpy as np

QUENCHED_COLOUR = "#B0172F"     # same colours as the other report figures (notebook 19)
ACTIVE_COLOUR = "#4A7BA6"
GREY = "#6B6B6B"

PANELS = {
    "stars": {"title": r"stars", "unit": r"log $\Sigma_\star$ [M$_\odot$ kpc$^{-2}$]", "cmap": "Greys_r",
              "range": (5.5, 9.5), "key": "stars_column", "log": True},
    "temperature": {"title": "temperature", "unit": "log T [K]", "cmap": "Spectral_r", "range": (4.0, 7.0),
                    "key": "temperature"},
    "entropy": {"title": "entropy", "unit": r"log K [keV cm$^2$]", "cmap": "plasma_r", "range": (-1.0, 3.0),
                "key": "entropy"},
    "cooling_time": {"title": "cooling time", "unit": r"log t$_\mathrm{cool}$ [Gyr]", "cmap": "viridis_r",
                     "range": (-2.5, 2.5), "key": "cooling_time"},
    "radial_velocity": {"title": "radial velocity", "unit": r"v$_r$ [km s$^{-1}$]  (red: out, blue: in)",
                        "cmap": "RdBu_r", "range": (-400.0, 400.0), "key": "radial_velocity"},
    "density": {"title": "density", "unit": r"log n$_\mathrm{H}$ [cm$^{-3}$]", "cmap": "YlGnBu_r",
                "range": (-5.0, -1.5), "key": "density"},
    "pressure": {"title": "pressure", "unit": r"log P/k$_B$ [K cm$^{-3}$]", "cmap": "PuRd", "range": (1.5, 3.5),
                 "key": "pressure"},
    "metallicity": {"title": "metallicity", "unit": r"log Z/Z$_\odot$", "cmap": "YlOrBr", "range": (-1.5, 0.5),
                    "key": "metallicity"},
    "sfr": {"title": "star formation", "unit": r"log $\Sigma_\mathrm{SFR}$ [M$_\odot$ yr$^{-1}$ kpc$^{-2}$]",
            "cmap": "magma", "range": (-4.0, -0.5), "key": "sfr_column", "log": True},
}
REPORT_PANELS = ["temperature", "entropy", "cooling_time", "radial_velocity"]
FILM_PANELS = ["stars", "temperature", "pressure", "metallicity", "density", "entropy", "sfr", "radial_velocity"]
ARROW_PANELS = ("radial_velocity", "temperature")


# ---------------------------------------------------------------- reading the maps

def load_maps(path):
    z = np.load(path)
    maps = {k: z[k].astype(np.float32) for k in z.files if k != "meta"}
    return maps, json.loads(str(z["meta"]))


def panel_values(maps, name):
    spec = PANELS[name]
    if spec["key"] not in maps:
        return None
    v = maps[spec["key"]]
    if spec.get("log"):
        with np.errstate(divide="ignore"):
            v = np.where(v > 0, np.log10(np.maximum(v, 1e-30)), np.nan)
    return v


def to_rgb(maps, name, background=(0, 0, 0)):
    """uint8 RGB image of one panel with the fixed colour scale; empty pixels get the background colour."""
    from matplotlib import colormaps
    spec = PANELS[name]
    v = panel_values(maps, name)
    lo, hi = spec["range"]
    t = np.clip((v - lo) / (hi - lo), 0, 1)
    rgb = colormaps[spec["cmap"]](np.nan_to_num(t))[..., :3]
    rgb[~np.isfinite(v)] = np.asarray(background) / 255.0
    if name == "stars" and "young_stars_column" in maps:                    # young stars in blue on top
        young = maps["young_stars_column"]
        with np.errstate(divide="ignore"):
            a = np.clip((np.log10(np.maximum(young, 1e-30)) - 5.5) / 2.5, 0, 1)
        rgb = rgb * (1 - a[..., None]) + a[..., None] * np.array([0.25, 0.65, 1.0])
    return np.round(rgb * 255).astype(np.uint8)


def arrow_segments(maps, size_px, max_speed=400.0, every=1):
    """Start and end points (pixels) of the velocity arrows of a panel drawn size_px wide (every k-th grid cell)."""
    vx, vy = maps["arrow_vx"], maps["arrow_vy"]
    ny, nx = vx.shape
    step = size_px / nx
    segs = []
    for j in range(every // 2, ny, every):
        for i in range(every // 2, nx, every):
            if not (np.isfinite(vx[j, i]) and np.isfinite(vy[j, i])):
                continue
            speed = np.hypot(vx[j, i], vy[j, i])
            if speed < 5:
                continue
            length = 0.9 * every * step * min(speed / max_speed, 1.3)
            cx, cy = (i + 0.5) * step, (j + 0.5) * step
            dx, dy = vx[j, i] / speed * length, -vy[j, i] / speed * length      # image rows grow downwards
            segs.append((cx - dx / 2, cy - dy / 2, cx + dx / 2, cy + dy / 2))
    return segs


# ---------------------------------------------------------------- report figure (light theme)

def report_figure(maps_dir, quencher, active, out_base, snaps=(78, 84), panel_in=1.47):
    """4 x 4 panels: rows = quencher at 78, 84, then active galaxy at 78, 84; columns = REPORT_PANELS."""
    import matplotlib.pyplot as plt
    from matplotlib.cm import ScalarMappable
    from matplotlib.colors import Normalize
    plt.rcParams.update({"font.family": "serif", "font.serif": ["STIXGeneral", "DejaVu Serif"],
                         "mathtext.fontset": "stix", "font.size": 8, "pdf.fonttype": 42,
                         "figure.facecolor": "white", "savefig.facecolor": "white"})
    rows = [(quencher, s) for s in snaps] + [(active, s) for s in snaps]
    ncol = len(REPORT_PANELS)
    left_in, gap_in, right_in = 1.08, 0.05, 0.04                       # inches
    top_in, between_in, bottom_in = 0.24, 0.14, 0.58
    W = left_in + ncol * panel_in + (ncol - 1) * gap_in + right_in
    H = top_in + 4 * panel_in + 2 * gap_in + between_in + bottom_in
    fig = plt.figure(figsize=(W, H))

    def box(x_in, y_top_in, w_in, h_in):                                # inches from the top-left corner
        return [x_in / W, 1 - (y_top_in + h_in) / H, w_in / W, h_in / H]

    for r, (gid, snap) in enumerate(rows):
        maps, meta = load_maps(Path(maps_dir) / str(gid) / f"{snap}.npz")
        y_top = top_in + r * (panel_in + gap_in) + (between_in - gap_in if r >= 2 else 0)
        colour = QUENCHED_COLOUR if gid == quencher else ACTIVE_COLOUR
        n = maps["temperature"].shape[0]
        for c, name in enumerate(REPORT_PANELS):
            ax = fig.add_axes(box(left_in + c * (panel_in + gap_in), y_top, panel_in, panel_in))
            ax.imshow(to_rgb(maps, name, background=(235, 235, 235)), interpolation="none")
            ax.set_xticks([])
            ax.set_yticks([])
            for side in ax.spines.values():
                side.set_linewidth(0.4)
                side.set_color(GREY)
            if name == "radial_velocity":
                for x0, y0, x1, y1 in arrow_segments(maps, n, every=2):
                    ax.annotate("", xy=(x1, y1), xytext=(x0, y0),
                                arrowprops={"arrowstyle": "-|>", "color": "black", "lw": 0.4,
                                            "mutation_scale": 4, "shrinkA": 0, "shrinkB": 0})
            if name == "cooling_time" and "cooling_time" not in maps:
                ax.text(0.5, 0.5, "no cooling rate\nin this snapshot", transform=ax.transAxes, ha="center")
            if r == 0:
                ax.set_title(PANELS[name]["title"], fontsize=8.5, pad=3)
            if c == 0:
                width = meta["width_kpc"]
                bar = 50 if width >= 200 else 20
                px = bar / width * n
                ax.plot([0.06 * n, 0.06 * n + px], [0.93 * n] * 2, color="black", lw=1.0)
                ax.text(0.06 * n + px / 2, 0.905 * n, f"{bar} kpc", ha="center", va="bottom", fontsize=6)
                state = (f"snapshot {snap}\n{meta['lookback_gyr']:.2f} Gyr ago\n"
                         f"SFR {meta['sfr']:.2g}" + r" M$_\odot$/yr")
                ax.text(-0.05, 0.5, state, transform=ax.transAxes, ha="right", va="center", fontsize=6.4,
                        color=colour, linespacing=1.3)
        if r % 2 == 0:                                                 # galaxy label, vertical, spanning its two rows
            verdict = "quenches by 84" if gid == quencher else "keeps forming stars"
            fig.text(0.12 / W, 1 - (y_top + panel_in + gap_in / 2) / H, f"galaxy {gid}\n{verdict}", rotation=90,
                     ha="center", va="center", fontsize=7.6, color=colour, fontweight="bold", linespacing=1.2)
    # colour bars under each column
    for c, name in enumerate(REPORT_PANELS):
        spec = PANELS[name]
        cax = fig.add_axes(box(left_in + c * (panel_in + gap_in) + 0.1, H - bottom_in + 0.1, panel_in - 0.2, 0.07))
        bar = fig.colorbar(ScalarMappable(Normalize(*spec["range"]), cmap=spec["cmap"]), cax=cax,
                           orientation="horizontal")
        bar.ax.tick_params(labelsize=6, length=2, width=0.4, pad=1)
        bar.outline.set_linewidth(0.4)
        bar.set_label(spec["unit"], fontsize=6.3, labelpad=1)
    out_base = Path(out_base)
    out_base.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_base.with_suffix(".pdf"))
    fig.savefig(out_base.with_suffix(".png"), dpi=220)
    plt.close(fig)
    return out_base


# ---------------------------------------------------------------- films (dark theme, 1920 x 1080)

FILM_W, FILM_H = 1920, 1080
PANEL_PX, MARGIN, GAP = 440, 40, 40
HEADER, TITLE, BAR = 70, 30, 35
FPS, STEP_FRAMES = 30, 30
HOLDS = {"start": 30, 78: 60, 84: 60, "end": 60}


def panel_origin(k):
    """Top-left pixel of film panel k (0..7, two rows of four)."""
    r, c = divmod(k, 4)
    return MARGIN + c * (PANEL_PX + GAP), HEADER + r * (TITLE + PANEL_PX + BAR) + TITLE


def film_overlay(panels=FILM_PANELS):
    """Static layer (RGBA): panel titles and colour bars, drawn once with matplotlib."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.cm import ScalarMappable
    from matplotlib.colors import Normalize
    plt.rcParams.update({"font.family": "DejaVu Sans", "mathtext.fontset": "dejavusans"})
    fig = plt.figure(figsize=(FILM_W / 100, FILM_H / 100), dpi=100)
    fig.patch.set_alpha(0)
    for k, name in enumerate(panels):
        x, y = panel_origin(k)
        spec = PANELS[name]
        text = (f"{spec['title']}   {spec['unit']}" if name != "stars" else
                r"stars   log $\Sigma$ [M$_\odot$ kpc$^{-2}$], young stars in blue")
        if name == "radial_velocity":
            text = r"radial velocity   v$_r$ [km s$^{-1}$]: red out, blue in"
        fig.text((x + PANEL_PX / 2) / FILM_W, 1 - (y - 8) / FILM_H, text, ha="center", va="bottom",
                 color="#E6E6E6", fontsize=12.5)
        cax = fig.add_axes([(x + 30) / FILM_W, 1 - (y + PANEL_PX + 14) / FILM_H, (PANEL_PX - 60) / FILM_W, 9 / FILM_H])
        bar = fig.colorbar(ScalarMappable(Normalize(*spec["range"]), cmap=spec["cmap"]), cax=cax,
                           orientation="horizontal")
        bar.outline.set_edgecolor("#888888")
        bar.ax.tick_params(colors="#BBBBBB", labelsize=9, length=2, pad=1)
        bar.ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(5))
    fig.canvas.draw()
    layer = np.asarray(fig.canvas.buffer_rgba()).copy()
    plt.close(fig)
    return layer


def blend_weight(u, hold=0.2):
    x = np.clip((u - hold) / (1 - hold), 0, 1)
    return x * x * (3 - 2 * x)


def film_schedule(snaps):
    """List of (snapshot a, snapshot b, u, w) for every frame."""
    frames = [(snaps[0], snaps[0], 0.0, 0.0)] * HOLDS["start"]
    for a, b in zip(snaps[:-1], snaps[1:]):
        if a in HOLDS:
            frames += [(a, a, 0.0, 0.0)] * HOLDS[a]
        frames += [(a, b, i / STEP_FRAMES, blend_weight(i / STEP_FRAMES)) for i in range(STEP_FRAMES)]
    frames += [(snaps[-1], snaps[-1], 0.0, 0.0)] * HOLDS["end"]
    return frames


def compose_film(gal_dir, out_mp4, label="", poster=None, panels=FILM_PANELS):
    """Multi-panel film of one galaxy from its per-snapshot maps (cross-fade between real snapshots)."""
    from matplotlib import font_manager
    from PIL import Image, ImageDraw, ImageFont
    gal_dir = Path(gal_dir)
    snaps = sorted(int(p.stem) for p in gal_dir.glob("*.npz"))
    images, arrows, metas = {}, {}, {}
    for s in snaps:
        maps, meta = load_maps(gal_dir / f"{s}.npz")
        metas[s] = meta
        images[s] = []
        for name in panels:
            img = Image.fromarray(to_rgb(maps, name)).resize((PANEL_PX, PANEL_PX), Image.LANCZOS)
            images[s].append(np.asarray(img, dtype=np.float32))
        arrows[s] = arrow_segments(maps, PANEL_PX)
    overlay = Image.fromarray(film_overlay(panels), "RGBA")
    font_path = font_manager.findfont("DejaVu Sans")
    big, small = ImageFont.truetype(font_path, 30), ImageFont.truetype(font_path, 21)
    info_font = ImageFont.truetype(font_path, 15)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{FILM_W}x{FILM_H}",
           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-preset", "slow",
           "-map_metadata", "-1", "-movflags", "+faststart", str(out_mp4)]
    enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    frames = film_schedule(snaps)
    width_kpc = metas[snaps[0]]["width_kpc"]
    bar_kpc = 50 if width_kpc >= 200 else 20
    poster_frame = None
    for f, (a, b, u, w) in enumerate(frames):
        canvas = Image.new("RGB", (FILM_W, FILM_H), (0, 0, 0))
        for k in range(len(panels)):
            img = images[a][k] if w == 0 else (1 - w) * images[a][k] + w * images[b][k]
            canvas.paste(Image.fromarray(np.round(img).astype(np.uint8)), panel_origin(k))
        canvas.paste(overlay, (0, 0), overlay)
        draw = ImageDraw.Draw(canvas, "RGBA")
        for k, name in enumerate(panels):
            if name not in ARROW_PANELS:
                continue
            x0, y0 = panel_origin(k)
            for snap, alpha in ([(a, 1.0)] if w == 0 else [(a, 1 - w), (b, w)]):
                col = (255, 255, 255, int(150 * alpha)) if name == "radial_velocity" else (30, 30, 30, int(150 * alpha))
                for sx, sy, ex, ey in arrows[snap]:
                    draw.line([(x0 + sx, y0 + sy), (x0 + ex, y0 + ey)], fill=col, width=1)
                    ang = np.arctan2(ey - sy, ex - sx)
                    for side in (2.6, -2.6):
                        draw.line([(x0 + ex, y0 + ey), (x0 + ex + 4 * np.cos(ang + side), y0 + ey + 4 * np.sin(ang + side))],
                                  fill=col, width=1)
        x0, y0 = panel_origin(0)
        px = bar_kpc / width_kpc * PANEL_PX
        draw.line([(x0 + 18, y0 + 22), (x0 + 18 + px, y0 + 22)], fill=(235, 235, 235), width=3)
        draw.text((x0 + 18, y0 + 28), f"{bar_kpc} kpc", font=small, fill=(235, 235, 235))
        A, B = metas[a], metas[b]
        lookback = (1 - u) * A["lookback_gyr"] + u * B["lookback_gyr"]
        mstar = 10 ** ((1 - u) * np.log10(max(A["stellar_mass"], 1)) + u * np.log10(max(B["stellar_mass"], 1)))
        sfr = (1 - u) * A["sfr"] + u * B["sfr"]
        draw.text((MARGIN, 18), label, font=big, fill=(240, 240, 240))
        when = f"{lookback:.2f} billion years ago"
        draw.text((FILM_W - MARGIN, 18), when, font=big, fill=(240, 240, 240), anchor="ra")
        snap_text = f"snapshot {a}" if w == 0 else f"snapshot {a} → {b}"
        info = (f"log M★ = {np.log10(mstar):.2f}    SFR = " + (f"{sfr:.2g} M☉/yr" if sfr >= 0.01 else "< 0.01 M☉/yr")
                + f"    {snap_text}")
        right = FILM_W - MARGIN - draw.textlength(when, font=big) - 36          # same line, left of the date
        draw.text((right, 36), info, font=info_font, fill=(170, 170, 170), anchor="rm")
        frame = np.asarray(canvas)
        enc.stdin.write(frame.tobytes())
        if poster is not None and a == 84 and w == 0 and poster_frame is None:
            poster_frame = frame
    enc.stdin.close()
    enc.wait()
    if poster is not None and poster_frame is not None:
        Image.fromarray(poster_frame).save(poster)
    return len(frames)


# ---------------------------------------------------------------- group image (dark, cinematic)

def cinematic(values, column, vrange, crange, cmap, gamma=0.8):
    """Colour from a quantity, brightness from the gas column (log), as in TNG press images."""
    from matplotlib import colormaps
    t = np.clip((values - vrange[0]) / (vrange[1] - vrange[0]), 0, 1)
    with np.errstate(divide="ignore"):
        lum = np.clip((np.log10(np.maximum(column, 1e-30)) - crange[0]) / (crange[1] - crange[0]), 0, 1) ** gamma
    cmap = colormaps[cmap] if isinstance(cmap, str) else cmap
    rgb = cmap(np.nan_to_num(t))[..., :3] * lum[..., None]
    return rgb


def group_rgb(maps, kind="temperature", show_satellite_gas=True):
    """Temperature (or line-of-sight velocity) of the group gas; the satellite's own gas (tagged at the
    tag snapshot) in green. Temperature colours: cold gas blue, warm violet, hot orange to pale yellow."""
    from matplotlib.colors import LinearSegmentedColormap
    col = maps["gas_column"]
    if kind == "temperature":
        cmap = LinearSegmentedColormap.from_list("group_temperature", ["#3D6FE0", "#8A3FB0", "#E0602A", "#FFE9A8"])
        rgb = cinematic(maps["temperature"], col, (4.5, 7.2), (5.2, 7.8), cmap, gamma=0.75)
    else:
        rgb = cinematic(maps["radial_velocity"], col, (-600, 600), (5.2, 7.8), "RdBu_r", gamma=0.9)
    if show_satellite_gas and "satellite_gas_column" in maps:
        with np.errstate(divide="ignore"):
            s = np.clip((np.log10(np.maximum(maps["satellite_gas_column"], 1e-30)) - 4.5) / 2.5, 0, 1)
        rgb = rgb * (1 - 0.9 * s[..., None]) + 0.9 * s[..., None] * np.array([0.45, 1.0, 0.55])
    return np.round(np.clip(rgb, 0, 1) * 255).astype(np.uint8)


def group_figure(group_dir, out_base, snaps=(78, 84), kind="temperature"):
    """Two panels (before and after) of the satellite's host group, for the report (dark panels, light page)."""
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "serif", "font.serif": ["STIXGeneral", "DejaVu Serif"],
                         "mathtext.fontset": "stix", "font.size": 8, "pdf.fonttype": 42})
    fig, axes = plt.subplots(1, len(snaps), figsize=(7.1, 7.1 / len(snaps) * 9 / 16 + 0.55))
    fig.subplots_adjust(left=0.01, right=0.99, top=0.9, bottom=0.03, wspace=0.03)
    for ax, snap in zip(np.atleast_1d(axes), snaps):
        maps, meta = load_maps(Path(group_dir) / f"{snap}.npz")
        ext = meta["extent_kpc"]
        ax.imshow(group_rgb(maps, kind), extent=[-ext[0] / 2, ext[0] / 2, -ext[1] / 2, ext[1] / 2],
                  interpolation="none")
        theta = np.linspace(0, 2 * np.pi, 200)
        r200 = meta["host_r200c_kpc"]
        hx, hy = meta.get("host_xy_kpc", (0.0, 0.0))
        ax.plot(hx + r200 * np.cos(theta), hy + r200 * np.sin(theta), color="white", lw=0.5, ls=":", alpha=0.7)
        sx, sy = meta["satellite_xy_kpc"]
        ax.plot(sx, sy, marker="o", ms=9, mfc="none", mec="white", mew=0.6)
        bar = 200 if ext[0] > 1500 else 100
        ax.plot([-ext[0] / 2 * 0.92, -ext[0] / 2 * 0.92 + bar], [-ext[1] / 2 * 0.85] * 2, color="white", lw=1)
        ax.text(-ext[0] / 2 * 0.92 + bar / 2, -ext[1] / 2 * 0.8, f"{bar} kpc", color="white", ha="center",
                va="bottom", fontsize=6)
        ax.set_title(f"snapshot {snap}, {meta['lookback_gyr']:.2f} Gyr ago: satellite SFR {meta['sfr']:.2g}"
                     + r" M$_\odot$/yr", fontsize=7.5)
        ax.set_xlim(-ext[0] / 2, ext[0] / 2)
        ax.set_ylim(-ext[1] / 2, ext[1] / 2)
        ax.axis("off")
    out_base = Path(out_base)
    out_base.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_base.with_suffix(".pdf"))
    fig.savefig(out_base.with_suffix(".png"), dpi=300)
    plt.close(fig)
    return meta


def group_still(group_dir, snap, out_png, kind="temperature"):
    """Full HD still for the game: no axes, small labels."""
    from matplotlib import font_manager
    from PIL import Image, ImageDraw, ImageFont
    maps, meta = load_maps(Path(group_dir) / f"{snap}.npz")
    img = Image.fromarray(group_rgb(maps, kind))
    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype(font_manager.findfont("DejaVu Sans"), 24)
    ext = meta["extent_kpc"]
    px_per_kpc = img.width / ext[0]
    sx, sy = meta["satellite_xy_kpc"]
    cx, cy = img.width / 2 + sx * px_per_kpc, img.height / 2 - sy * px_per_kpc
    draw.ellipse([cx - 28, cy - 28, cx + 28, cy + 28], outline=(255, 255, 255), width=2)
    bar = 200 if ext[0] > 1500 else 100
    draw.line([(40, img.height - 50), (40 + bar * px_per_kpc, img.height - 50)], fill=(240, 240, 240), width=3)
    draw.text((40, img.height - 44), f"{bar} kpc", font=font, fill=(240, 240, 240))
    draw.text((img.width - 40, 30), f"{meta['lookback_gyr']:.2f} billion years ago", font=font,
              fill=(240, 240, 240), anchor="ra")
    img.save(out_png)
    return meta


# ---------------------------------------------------------------- galleries

def stamps_figure(stamps_dir, selection, out_base, snap=84, ncol=6):
    """Quenched galaxies (top block) above their mass-matched star-forming partners (bottom block)."""
    import matplotlib.pyplot as plt
    from PIL import Image
    plt.rcParams.update({"font.family": "serif", "font.serif": ["STIXGeneral", "DejaVu Serif"],
                         "mathtext.fontset": "stix", "font.size": 8, "pdf.fonttype": 42,
                         "figure.facecolor": "white", "savefig.facecolor": "white"})
    sel = selection.sort_values(["pair", "kind"])
    pairs = sorted(sel["pair"].unique())
    nrow = int(np.ceil(len(pairs) / ncol))
    size, gap, head, between = 1.15, 0.03, 0.26, 0.3
    W = ncol * size + (ncol - 1) * gap + 0.1
    H = 2 * (head + nrow * size + (nrow - 1) * gap) + between + 0.05
    fig = plt.figure(figsize=(W, H))
    for b, (kind, colour, title) in enumerate([("quenched", QUENCHED_COLOUR, "quenched between snapshots 78 and 84"),
                                               ("active", ACTIVE_COLOUR, "still forming stars at 84 (same stellar mass at snapshot 78)")]):
        y_block = b * (head + nrow * (size + gap) + between)
        fig.text(0.05 / W, 1 - (y_block + head * 0.55) / H, title, color=colour, fontweight="bold", fontsize=8.5,
                 va="center")
        for k, p in enumerate(pairs):
            row = sel[(sel["pair"] == p) & (sel["kind"] == kind)].iloc[0]
            gid = int(row["initial_subfind_id"])
            r, c = divmod(k, ncol)
            x = 0.05 + c * (size + gap)
            y = y_block + head + r * (size + gap)
            ax = fig.add_axes([x / W, 1 - (y + size) / H, size / W, size / H])
            ax.imshow(Image.open(Path(stamps_dir) / f"{gid}_{snap}.png"))
            ax.set_xticks([])
            ax.set_yticks([])
            for side in ax.spines.values():
                side.set_color(colour)
                side.set_linewidth(1.0)
            meta = json.loads((Path(stamps_dir) / f"{gid}_{snap}.json").read_text())
            ax.text(0.04, 0.96, f"{np.log10(meta['stellar_mass']):.1f}", transform=ax.transAxes, color="white",
                    fontsize=6.5, va="top")
            ax.text(0.96, 0.96, "central" if row["is_central"] else "satellite", transform=ax.transAxes,
                    color="#DDDDDD", fontsize=5.5, va="top", ha="right")
            if k == 0 and b == 1:
                ax.plot([0.06, 0.06 + 10 / 60], [0.08, 0.08], transform=ax.transAxes, color="white", lw=1)
                ax.text(0.06 + 5 / 60, 0.11, "10 kpc", transform=ax.transAxes, color="white", fontsize=5.5,
                        ha="center")
    out_base = Path(out_base)
    out_base.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_base.with_suffix(".pdf"), dpi=300)
    fig.savefig(out_base.with_suffix(".png"), dpi=250)
    plt.close(fig)
    return out_base


def jellyfish_figure(jelly_dir, picks, out_base, ncol=4, gas_range=(5.0, 8.5)):
    """Gas surface density around ram-pressure-stripped satellites; each moves to the right in its panel."""
    import matplotlib.pyplot as plt
    from matplotlib import colormaps
    plt.rcParams.update({"font.family": "serif", "font.serif": ["STIXGeneral", "DejaVu Serif"],
                         "mathtext.fontset": "stix", "font.size": 8, "pdf.fonttype": 42,
                         "figure.facecolor": "white", "savefig.facecolor": "white"})
    n = len(picks)
    nrow = int(np.ceil(n / ncol))
    size, gap, label = 1.7, 0.04, 0.3
    W = ncol * size + (ncol - 1) * gap + 0.1
    H = nrow * (size + label) + (nrow - 1) * gap + 0.1
    fig = plt.figure(figsize=(W, H))
    cmap = colormaps["magma"]
    for k, (_, p) in enumerate(picks.iterrows()):
        maps, meta = load_maps(Path(jelly_dir) / f"{int(p['initial_subfind_id'])}_{int(p['snapshot'])}.npz")
        col = maps["gas_column"]
        with np.errstate(divide="ignore"):
            t = np.clip((np.log10(np.maximum(col, 1e-30)) - gas_range[0]) / (gas_range[1] - gas_range[0]), 0, 1)
        r, c = divmod(k, ncol)
        x = 0.05 + c * (size + gap)
        y = 0.05 + r * (size + label + gap) + label
        ax = fig.add_axes([x / W, 1 - (y + size) / H, size / W, size / H])
        ax.imshow(cmap(t)[..., :3], interpolation="none")
        ax.set_xticks([])
        ax.set_yticks([])
        npx = col.shape[0]
        ax.annotate("", xy=(0.93 * npx, 0.08 * npx), xytext=(0.75 * npx, 0.08 * npx),
                    arrowprops={"arrowstyle": "-|>", "color": "white", "lw": 0.8, "mutation_scale": 6})
        ax.text(0.74 * npx, 0.08 * npx, f"{meta['speed_through_host_kms']:.0f} km/s ", color="white", fontsize=5.5,
                ha="right", va="center")
        hx, hy = meta["host_centre_in_image_kpc"]                    # direction to the host centre
        d = np.hypot(hx, hy)
        cx, cy = npx / 2 + 0.42 * npx * hx / d, npx / 2 - 0.42 * npx * hy / d
        ax.plot(cx, cy, marker="+", color="#7FE0FF", ms=6, mew=0.9)
        if k == 0:
            px = 20 / meta["width_kpc"] * npx
            ax.plot([0.06 * npx, 0.06 * npx + px], [0.92 * npx] * 2, color="white", lw=1)
            ax.text(0.06 * npx + px / 2, 0.895 * npx, "20 kpc", color="white", fontsize=5.5, ha="center", va="bottom")
        colour = QUENCHED_COLOUR if meta["quenched"] else ACTIVE_COLOUR
        verdict = "quenches by 84" if meta["quenched"] else "keeps forming"
        for side in ax.spines.values():
            side.set_color(colour)
            side.set_linewidth(1.0)
        fig.text((x + 0.02) / W, 1 - (y - 0.03) / H,
                 f"{meta['initial_subfind_id']} (snap {meta['snapshot']}): {verdict}\n"
                 + rf"log M$_\star$ {np.log10(meta['stellar_mass']):.1f}, host {meta['host_m200c']:.0e} M$_\odot$,"
                 + f" {meta['host_distance_kpc'] / meta['host_r200c_kpc']:.2f} R200",
                 fontsize=5.6, color=colour, va="bottom", linespacing=1.2)
    out_base = Path(out_base)
    out_base.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_base.with_suffix(".pdf"), dpi=300)
    fig.savefig(out_base.with_suffix(".png"), dpi=250)
    plt.close(fig)
    return out_base
