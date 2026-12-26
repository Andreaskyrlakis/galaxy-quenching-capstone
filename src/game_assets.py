"""Galaxy game: turn the Lab renders copied to the PC into the files the web page loads.

Input:  data/game/game_galaxies.csv, data/game/game_pool.csv, reports/final_model.json and the
        Lab output copied to data/game/lab/<initial_subfind_id>/ (quantities.csv, meta.json,
        past.mp4, future.mp4, extracts/thin_78.f32, extracts/thin_84.f32, posters).
Output: docs/game/data/game.json            (light, committed with the page)
        docs/game/media/<id>/past.mp4, future.mp4, poster_*.jpg, cloud_78.bin, cloud_84.bin
                                             (heavy, published as a release asset, not in git)

3D files (cloud_<snap>.bin): little-endian, one record of 10 bytes per particle:
int16 x, y, z (position / `cloud_scale_kpc` x 32767), uint8 kind (0 gas, 1 star),
uint8 value (gas: star-formation rate class 0 = none, 1..255 = log10 SFR from -5 to 0;
star: age class 0..255 = age 0 to 12 Gyr), uint16 size (gas cell radius or star smoothing
scale, in units of 0.01 kpc).

Usage, from the repository root on the PC:
    python -m src.game_assets
"""
import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd

from src.tng_game_render import (DECISION, FIRST, FPS, FUTURE_FRAMES, HOLD_78, HOLD_84, HOLD_START, LAST,
                                 PAST_FRAMES, BLEND_START)

# Block map of this file:
#   0. SETTINGS            folders of the Lab runs and of the page, the showcase choices
#   2. DATA PROCESSING     cloud(), frame_labels(), scale_bar(): Lab outputs turned into compact web formats
#   3. RENDERING           thumbnail(): the small still of a showcase card
#   4. WRITING THE FILES   series(), galaxy_entry(), motion_media(), main(): media copied to docs/game/media,
#                          then game.json, game_preview.json, game_motion.json and map.json
#   5. RUNNING THE SCRIPT

# =====================================================================
# 0. SETTINGS
# =====================================================================
# Where the Lab renders were copied on the PC (several runs: first, HD, sharp, motion),
# where the page lives, and a few fixed choices for the showcase galaxies.
ROOT = Path(__file__).resolve().parent.parent
QUENCHER_MIN_SHARE = 0.05
LAB = ROOT / "data" / "game" / "lab_hd"            # the 1920 x 1080 run
LAB_SHARP = ROOT / "data" / "game" / "lab_sharp"   # sharpness preview: new framing, smoothing, stars main view
LAB_MOTION = ROOT / "data" / "game" / "lab_motion" # showcase films with the particles moving (src/game_showcase_motion)
# showcase galaxies whose default films (game.json, media/) are the motion films; 395850 keeps its first film
MOTION_DEFAULT = (269639, 224668)
# showcase intro still (media/<id>/meet.jpg, 1080 x 1080 from the clean film, no text): the moment and a brightness
# gain; 395850 and 269639 at the film's first frame (their spiral discs), 224668 at the bet with its gas tail
MEET = {395850: ("start", 1.0), 269639: ("start", 1.0), 224668: ("bet", 1.4)}
OLD_INSET_720 = {"395850"}                         # motion preview films still with the 720 px stars inset
LAB_FIRST = ROOT / "data" / "game" / "lab"         # the first run (1280 x 720), used until the HD film of a galaxy exists
WEB = ROOT / "docs" / "game"


# =====================================================================
# 2. DATA PROCESSING: Lab outputs turned into compact web formats
# =====================================================================
# The page must load fast, so I pack each particle of the 3D clouds in 10 bytes, and I
# turn the frame list and the film width into the small values the page shows.
def cloud(block, radius):
    """Float records (x y z kind value mass sigma) -> compact 10-byte records."""
    # positions scaled to -32767..32767 (int16) by the cloud radius
    xyz = np.clip(np.round(block[:, :3] / radius * 32767), -32767, 32767).astype("<i2")
    kind = block[:, 3].astype(np.uint8)
    value = block[:, 4]
    # gas: log10 SFR from -5 to 0 mapped to classes 1..255, and 0 when the cell forms no stars
    gas_class = np.where(value > 0, np.clip(np.round((np.log10(np.maximum(value, 1e-5)) + 5) / 5 * 254) + 1, 1, 255), 0)
    # stars: age 0 to 12 Gyr mapped to classes 0..255
    star_class = np.clip(np.round(value / 12 * 255), 0, 255)
    # I keep the gas class for gas and the age class for stars
    v = np.where(kind == 0, gas_class, star_class).astype(np.uint8)
    # one 10-byte record per particle: 3 x int16, 2 x uint8, 1 x uint16
    out = np.zeros(len(block), dtype=[("x", "<i2"), ("y", "<i2"), ("z", "<i2"), ("k", "u1"), ("v", "u1"), ("s", "<u2")])
    out["x"], out["y"], out["z"], out["k"], out["v"] = xyz[:, 0], xyz[:, 1], xyz[:, 2], kind, v
    out["s"] = np.clip(np.round(block[:, 6] * 100), 1, 65535).astype("<u2")  # size in units of 0.01 kpc
    return out.tobytes()  # the raw bytes, read directly by the page


def frame_labels(frames):
    """Per-frame label values of each clip, as parallel lists (frame i of the clip = item i)."""
    out = {}
    for clip in ["past", "future"]:
        rows = [f for f in frames if f["clip"] == clip]  # the frames of this clip only
        out[clip] = {"snapshot_a": [f["snapshot_a"] for f in rows], "snapshot_b": [f["snapshot_b"] for f in rows],
                     "blend": [round(f["blend"], 3) for f in rows], "lookback_gyr": [round(f["lookback_gyr"], 3) for f in rows],
                     "log_stellar_mass": [round(f["log_stellar_mass"], 3) for f in rows],
                     "sfr": [float(f"{f['sfr']:.3g}") for f in rows]}
    return out


# =====================================================================
# 3. RENDERING: the thumbnail of a showcase card
# =====================================================================
# A small square still of the galaxy at the bet (snapshot 78), coloured like the films.
def scale_bar(width_kpc):
    """The scale-bar length printed on the films (same rule as src/tng_game_render.nice_bar)."""
    target = width_kpc / 5
    return min([5, 10, 20, 25, 50, 100], key=lambda b: abs(b - target))


def thumbnail(gid, view):
    """media/<id>/thumb.jpg: a 400 x 400 still at the bet (snapshot 78, face-on), no text. True when written."""
    from PIL import Image
    # I take the still from the HD run, otherwise from the first run; if neither has it, no thumbnail
    for folder in (LAB, LAB_FIRST):
        still = folder / str(gid) / "stills" / f"78_face_{view}.png"
        if still.exists():
            break
    else:
        return False
    image = Image.open(still)
    if view == "gas":                                 # grey log density -> the films' magma colours
        from matplotlib import colormaps
        from src.tng_game_render import GAS_SHOW, GAS_STORE
        # the log density of each of the 256 grey levels
        levels = GAS_STORE[0] + (GAS_STORE[1] - GAS_STORE[0]) * np.arange(256) / 255
        # the magma colour of each level
        lut = np.round(colormaps["magma"](np.clip((levels - GAS_SHOW[0]) / (GAS_SHOW[1] - GAS_SHOW[0]), 0, 1))[:, :3] * 255)
        # each grey pixel replaced by its colour
        image = Image.fromarray(lut.astype(np.uint8)[np.asarray(image)])
    media = WEB / "media" / str(gid)
    media.mkdir(parents=True, exist_ok=True)
    image.convert("RGB").resize((400, 400), Image.LANCZOS).save(media / "thumb.jpg", quality=90)
    return True


# =====================================================================
# 4. WRITING THE FILES: media folders, game.json, map.json
# =====================================================================
# For each galaxy I copy its films, posters and 3D clouds into docs/game/media/<id>/ and
# build its game.json entry; main() then adds the boxes and the showcase and writes the JSON files.
def series(quantities, sf_gas_file=None):
    """The time series of one galaxy for game.json: one list per quantity, with short names."""
    # column of quantities.csv -> short name used by the page
    keep = {"snapshot": "snap", "lookback_gyr": "lookback", "stellar_mass": "mstar", "gas_mass": "mgas",
            "sfr": "sfr", "ssfr": "ssfr", "bh_mass": "bh_mass", "bh_accretion": "bh_accretion",
            "bh_cumegyinjection_rm_particles": "e_kinetic", "bh_cumegyinjection_qm_particles": "e_thermal",
            "is_central": "is_central", "halo_m200c": "halo_mass"}
    q = quantities[list(keep)].rename(columns=keep)
    # 5 significant digits keep the file small
    out = {c: [float(f"{v:.5g}") for v in q[c]] for c in q.columns}
    if sf_gas_file is not None and Path(sf_gas_file).exists():          # star-forming (cold) gas bound to the galaxy
        extra = pd.read_csv(sf_gas_file).set_index("snapshot")

        def column(name):                                              # null where missing (e.g. centrals)
            # the value at each snapshot of the film
            values = [extra[name].get(int(s), float("nan")) for s in q["snap"]]
            return [None if pd.isna(v) else float(f"{v:.5g}") for v in values]

        out["mgas_sf"] = column("star_forming_gas_mass")
        if "host_dist_kpc" in extra:                                   # distance to the group's central galaxy
            out["host_dist_kpc"] = column("host_dist_kpc")
            out["host_dist_r200"] = column("host_dist_r200")
    return out


def galaxy_entry(g, src, media_root):
    """game.json entry of one galaxy from its Lab folder; copies its films and 3D files to media_root/<id>/."""
    gid = int(g["initial_subfind_id"])
    meta = json.loads((src / "meta.json").read_text())
    media = media_root / str(gid)
    media.mkdir(parents=True, exist_ok=True)
    for film in sorted(src.glob("*.mp4")):          # with labels, *_clean (gas only), *_stars (stars alone)
        shutil.copy2(film, media / film.name)
    for poster in sorted(src.glob("poster_*.png")):
        from PIL import Image
        Image.open(poster).convert("RGB").save(media / poster.with_suffix(".jpg").name, quality=88)
    radius = float(meta["radius_kpc"])
    steps = []
    for t in sorted((src / "extracts").glob("cloud_t_*.f32")):     # 3D timeline: media/<id>/cloud_<snap>.bin
        snap = int(t.stem.split("_")[-1])
        # 7 floats per particle
        (media / f"cloud_{snap}.bin").write_bytes(cloud(np.fromfile(t, dtype=np.float32).reshape(-1, 7), radius))
        steps.append(snap)
    for snap in (DECISION, LAST):
        full = src / "extracts" / f"cloud_full_{snap}.f32"     # up to 300,000 particles, for full screen
        if full.exists():
            (media / f"cloud_full_{snap}.bin").write_bytes(cloud(np.fromfile(full, dtype=np.float32).reshape(-1, 7), radius))
        if snap in steps:                                      # the timeline file of that snapshot is already written
            continue
        path = src / "extracts" / f"cloud_{snap}.f32"
        if path.exists():
            block = np.fromfile(path, dtype=np.float32).reshape(-1, 7)
        else:                                          # first-run files have no particle sizes: 0.5 kpc each
            block = np.fromfile(src / "extracts" / f"thin_{snap}.f32", dtype=np.float32).reshape(-1, 6)
            block = np.column_stack([block, np.full(len(block), 0.5, dtype=np.float32)])
        (media / f"cloud_{snap}.bin").write_bytes(cloud(block, radius))
    return {
        "hd": src.parent == LAB,  # True when the films come from the HD run
        "id": gid, "role": g["role"], "model_probability": float(g["model_probability"]),
        "quenched": int(g["quenched"]), "is_central": int(g["is_central"]),
        "log_mass": float(g["log_mass"]), "log_gas_fraction": float(g["log_gas_fraction"]),
        "map_x": float(g["log_mass"]), "map_y": float(g["log_gas_fraction"]),
        "gas_view_kpc": meta["gas_extent_kpc"], "stars_view_kpc": meta["star_extent_kpc"][0],
        "cloud_scale_kpc": radius,
        "posters": sorted(p.with_suffix(".jpg").name for p in src.glob("poster_*.png")),
        "series": series(pd.read_csv(src / "quantities.csv"), src / "sf_gas.csv"),
        "films": sorted(f.stem for f in src.glob("*.mp4")),
        "clean": (src / "past_clean.mp4").exists() and (src / "future_clean.mp4").exists(),
        "cloud_steps": sorted(set(steps) | {DECISION, LAST}),     # media/<id>/cloud_<snap>.bin, one scale for all
        "cloud_full_steps": [s for s in (DECISION, LAST) if (src / "extracts" / f"cloud_full_{s}.f32").exists()],
        "cloud_full": all((src / "extracts" / f"cloud_full_{s}.f32").exists() for s in (DECISION, LAST)),
        "labels": frame_labels(json.loads((src / "frames.json").read_text())),
        "scale_bar_kpc": scale_bar(meta["gas_extent_kpc"][0]),
    }


def motion_media(src, media):
    """Films, posters and card thumbnail of a motion run (src.game_showcase_motion) copied to media; entry fields."""
    import subprocess
    from PIL import Image
    media.mkdir(parents=True, exist_ok=True)
    for film in sorted(src.glob("*.mp4")):
        shutil.copy2(film, media / film.name)
    for poster in sorted(src.glob("poster_*.png")):
        Image.open(poster).convert("RGB").save(media / poster.with_suffix(".jpg").name, quality=88)
    # card thumbnail: the last frame of past_clean (the bet, snapshot 78), a centre square 1.2 x the width
    # of the stars view (the galaxy fills the small card even when it is small in the gas view), no text
    meta = json.loads((src / "meta.json").read_text())
    share = min(1.0, 1.2 * meta["star_extent_kpc"][0] / meta["gas_extent_kpc"][1])
    # ffmpeg: -sseof -0.1 seeks to the last frame of the film
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-sseof", "-0.1", "-i", str(src / "past_clean.mp4"),
                    "-frames:v", "1", "-vf", f"crop=ih*{share:.3f}:ih*{share:.3f},scale=400:400:flags=lanczos",
                    "-q:v", "3", str(media / "thumb.jpg")], check=True)
    fields = dict(style="motion", films=sorted(f.stem for f in src.glob("*.mp4")),
                  posters=sorted(p.with_suffix(".jpg").name for p in src.glob("poster_*.png")),
                  labels=frame_labels(json.loads((src / "frames.json").read_text())))
    if (src / "palette_mix.json").exists():
        fields["palette_mix"] = json.loads((src / "palette_mix.json").read_text())
    return fields


def main():
    """Write game.json, map.json and the preview JSON files, with the media of every galaxy."""
    # --- reading the tables: the box galaxies, the showcase, the pool, the model card ---
    chosen = pd.read_csv(ROOT / "data" / "game" / "game_galaxies.csv")
    showcase = pd.read_csv(ROOT / "data" / "game" / "game_showcase.csv")
    pool_all = pd.read_csv(ROOT / "data" / "game" / "game_pool.csv").set_index("initial_subfind_id")
    # the showcase galaxies that are not already box galaxies get their own rows, taken from the pool
    extra = pd.DataFrame([{"initial_subfind_id": int(r.initial_subfind_id), "role": "showcase",
                           "model_probability": pool_all.loc[r.initial_subfind_id, "model_probability"],
                           "quenched": pool_all.loc[r.initial_subfind_id, "quenched"],
                           "is_central": int(pool_all.loc[r.initial_subfind_id, "place"] == "alone"),
                           "log_mass": pool_all.loc[r.initial_subfind_id, "log_mass"],
                           "log_gas_fraction": pool_all.loc[r.initial_subfind_id, "log_gas_fraction"]}
                          for r in showcase.itertuples() if r.initial_subfind_id not in set(chosen["initial_subfind_id"])])
    chosen = pd.concat([chosen, extra], ignore_index=True)
    pool = pd.read_csv(ROOT / "data" / "game" / "game_pool.csv")
    # the final model's card (its decision threshold)
    card = json.loads((ROOT / "reports" / "final_model.json").read_text())
    (WEB / "data").mkdir(parents=True, exist_ok=True)

    # --- one entry per galaxy whose Lab output exists (the HD run first, otherwise the first run) ---
    galaxies, missing = {}, []
    for _, g in chosen.iterrows():
        gid = int(g["initial_subfind_id"])
        src = LAB / str(gid)
        if not (src / "quantities.csv").exists():
            src = LAB_FIRST / str(gid)
        if not (src / "quantities.csv").exists():
            missing.append(gid)
            continue
        galaxies[str(gid)] = galaxy_entry(g, src, WEB / "media")

    # --- one entry per box: its real counts and the films the game can play ---
    boxes = []
    for (size, gas, wind, place), box in pool.groupby(["size", "gas", "wind", "place"]):
        # the films of this box
        ids = chosen[(chosen["size"] == size) & (chosen["gas"] == gas) & (chosen["wind"] == wind)
                     & (chosen["place"] == place)]
        ready = ids[ids["initial_subfind_id"].astype(str).isin(galaxies)]  # only those already rendered
        films = ready[["initial_subfind_id", "role", "quenched"]].to_dict("records")
        share = float(box["quenched"].mean())
        # the film that keeps forming stars and the one that switches off: the typical galaxy is one of the two
        keeper = [int(f["initial_subfind_id"]) for f in films if f["quenched"] == 0 and f["role"] != "typical_quencher"]
        quencher = [int(f["initial_subfind_id"]) for f in films if f["quenched"] == 1]
        typical = [int(f["initial_subfind_id"]) for f in films if f["role"] == "typical"]
        boxes.append({"size": size, "gas": gas, "wind": wind, "place": place, "n": int(len(box)),
                      "n_quenched": int(box["quenched"].sum()),
                      "quenched_share": round(float(box["quenched"].mean()), 4),
                      "mean_model_probability": round(float(box["model_probability"].mean()), 4),
                      # the game plays the box's typical switched-off galaxy with a chance equal to the box's real
                      # share when that share is above 5 %, otherwise the typical galaxy that keeps forming stars
                      "typical": typical[0] if typical else None,
                      "keeper": keeper[0] if keeper else None,
                      "quencher": quencher[0] if (quencher and share > QUENCHER_MIN_SHARE) else None,
                      "galaxies": [int(f["initial_subfind_id"]) for f in films]})

    # --- game.json: the timeline of the films, the model threshold, the boxes, the galaxies ---
    game = {
        "snapshots": list(range(FIRST, LAST + 1)), "decision_snapshot": DECISION, "fps": FPS,
        "timeline": {"hold_start": HOLD_START, "past_frames": PAST_FRAMES, "hold_78": HOLD_78,
                     "future_frames": FUTURE_FRAMES, "hold_84": HOLD_84, "blend_start": BLEND_START},
        "quenched_ssfr": 1e-11,
        "threshold": card["thresholds"]["balanced_best_f1"],  # the model's decision threshold (best F1)
        "pool": {"n": int(len(pool)), "quenched_share": round(float(pool["quenched"].mean()), 4)},
        "boxes": boxes, "galaxies": galaxies,
        # "Meet three remarkable galaxies": training galaxies only, with a one-line story each
        "showcase": [dict({"key": r.key, "id": int(r.initial_subfind_id), "title": r.title, "story": r.story,
                           "ready": str(int(r.initial_subfind_id)) in galaxies},
                          **({"thumb": "thumb.jpg"} if thumbnail(int(r.initial_subfind_id), r.thumb_view) else {}))
                     for r in showcase.itertuples() if r.shown],
    }
    # opening image of the home page (rendered by the physics-visuals work): data/game/hero/hero.json
    # = {"id": <initial_subfind_id>, "file": "<image path relative to the repository>"}
    hero_spec = ROOT / "data" / "game" / "hero" / "hero.json"
    if hero_spec.exists():
        hero = json.loads(hero_spec.read_text())
        hid = int(hero["id"])                    # any pool (training) galaxy: it is a point of map.json
        if hid in set(pool["initial_subfind_id"]) and (ROOT / hero["file"]).exists():
            (WEB / "media" / str(hid)).mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / hero["file"], WEB / "media" / str(hid) / "hero.jpg")
            row = pool.set_index("initial_subfind_id").loc[hid]
            game["hero"] = {"id": hid, "image": "hero.jpg", "in_galaxies": str(hid) in galaxies,
                            "map_x": round(float(row["log_mass"]), 3), "map_y": round(float(row["log_gas_fraction"]), 3),
                            "snapshot": hero.get("snapshot"), "caption": hero.get("caption", "")}
    for gid in map(str, MOTION_DEFAULT):          # these play their motion films by default, from media/<id>/
        if gid in galaxies and (LAB_MOTION / gid / "frames.json").exists():
            galaxies[gid].update(motion_media(LAB_MOTION / gid, WEB / "media" / gid))
            game.setdefault("motion_ids", []).append(int(gid))   # the page explains these films' estimated paths
    # intro still of each showcase card (meet.jpg)
    for card in game["showcase"]:
        if card["id"] in MEET and str(card["id"]) in galaxies:
            at, gain = MEET[card["id"]]
            media = WEB / "media" / str(card["id"])
            import subprocess
            # "bet" = last frame of the past film, "start" = its first frame
            seek = ["-sseof", "-0.1"] if at == "bet" else ["-ss", "0"]
            # a centre square of 1080 x 1080, brightened by the gain
            subprocess.run(["ffmpeg", "-v", "error", "-y", *seek, "-i", str(media / "past_clean.mp4"), "-frames:v", "1",
                            "-vf", f"crop=1080:1080,lutrgb=r=val*{gain}:g=val*{gain}:b=val*{gain}", "-q:v", "2",
                            str(media / "meet.jpg")], check=True)
            card["meet"] = "meet.jpg"
    (WEB / "data" / "game.json").write_text(json.dumps(game, separators=(",", ":")))
    # sharpness preview: the same game, with the galaxies rendered in the new style replacing theirs
    sharp = [g for _, g in chosen.iterrows() if (LAB_SHARP / str(int(g["initial_subfind_id"])) / "quantities.csv").exists()]
    if sharp:
        preview = json.loads(json.dumps(game))  # a deep copy of game
        for g in sharp:
            entry = galaxy_entry(g, LAB_SHARP / str(int(g["initial_subfind_id"])), WEB / "media_sharp")
            preview["galaxies"][str(entry["id"])] = dict(entry, media_dir="media_sharp/", style="sharp")
        preview["preview_ids"] = [int(g["initial_subfind_id"]) for g in sharp]
        (WEB / "data" / "game_preview.json").write_text(json.dumps(preview, separators=(",", ":")))
    # showcase films with real particle motion: data/game_motion.json is game.json with these galaxies' films
    # taken from media_motion/<id>/ (the 3D files are copied there too); in game.json only MOTION_DEFAULT use them
    motion = [p.parent for p in sorted(LAB_MOTION.glob("*/frames.json"))] if LAB_MOTION.exists() else []
    if motion:
        moving = json.loads(json.dumps(game))  # a deep copy of game
        for src in motion:
            gid = src.name
            if gid not in moving["galaxies"]:
                continue
            media = WEB / "media_motion" / gid
            media.mkdir(parents=True, exist_ok=True)
            for b in sorted((WEB / "media" / gid).glob("cloud*.bin")):
                shutil.copy2(b, media / b.name)
            moving["galaxies"][gid].update(media_dir="media_motion/", **motion_media(src, media))
            if gid in OLD_INSET_720:                   # composed before the inset went to 540 px: the page box follows
                moving["galaxies"][gid]["stars_inset_px"] = 720
        moving["motion_ids"] = [int(p.name) for p in motion if p.name in moving["galaxies"]]
        (WEB / "data" / "game_motion.json").write_text(json.dumps(moving, separators=(",", ":")))
    # --- map.json: every pool galaxy as one point ---
    # the number of each box, so each map point knows its box
    box_index = {(b["size"], b["gas"], b["wind"], b["place"]): k for k, b in enumerate(boxes)}
    # map of all training galaxies of the pool (never the test set): mass, gas per star, model chance, truth
    ordered = pool.sort_values("model_probability")                # likely quenchers drawn last, on top
    galaxy_map = {
        "x_label": "log10 stellar mass at snapshot 78 [Msun]",
        "y_label": "log10 gas mass / stellar mass at snapshot 78",
        # the boxes are tertiles of the pool (pandas qcut) in log M* and log gas/stars; these are the cut values
        "edges": {"size": [round(float(v), 4) for v in pool["log_mass"].quantile([1 / 3, 2 / 3])],
                  "gas": [round(float(v), 4) for v in pool["log_gas_fraction"].quantile([1 / 3, 2 / 3])]},
        "fields": ["x", "y", "chance", "quenched", "is_central", "id", "wind", "box"],
        "points": [[round(float(r.log_mass), 3), round(float(r.log_gas_fraction), 3), round(float(r.model_probability), 4),
                    int(r.quenched), int(r.place == "alone"), int(r.initial_subfind_id), int(r.kinetic_mode_on),
                    box_index[(r.size, r.gas, r.wind, r.place)]] for r in ordered.itertuples()],
    }
    (WEB / "data" / "map.json").write_text(json.dumps(galaxy_map, separators=(",", ":")))
    print(f"{len(galaxies)} galaxies written, {len(missing)} missing: {missing}")


# =====================================================================
# 5. RUNNING THE SCRIPT
# =====================================================================
# Run from the repository root on the PC: python -m src.game_assets
if __name__ == "__main__":
    main()
