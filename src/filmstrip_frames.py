"""Copy a few rendered frames of the galaxy game into the repo, for the filmstrip figure (notebook 19).

The galaxy game renders every galaxy in the TNG Lab, snapshot by snapshot (768 x 768 PNG, face-on).
The figure needs only a few snapshots, small, so this script copies them shrunk to 256 x 256:

- `<snap>_stars.png`: the stellar light (g, r, i), cropped to the central half, where the stars are;
- `<snap>_gas.png`: the gas surface density (grey levels: log10 Sigma = 3.0 + 6.5 * value / 255);
- `quantities.csv` and `meta.json` of the galaxy, unchanged.

Run once on the PC that holds the renders, for example:
    python -m src.filmstrip_frames "<galaxy game>/data/game/lab" reports/filmstrip_frames 224668 399931
"""
import shutil
import sys
from pathlib import Path

from PIL import Image

SNAPSHOTS = [72, 74, 76, 78, 80, 82, 84]
SIZE = 256


def copy_galaxy(source, target, galaxy, snapshots=SNAPSHOTS):
    """Copy the frames, quantities and meta data of one galaxy; return the number of images written."""
    renders = Path(source) / str(galaxy)
    out = Path(target) / str(galaxy)
    out.mkdir(parents=True, exist_ok=True)
    written = 0
    for snap in snapshots:
        stars = Image.open(renders / "stills" / f"{snap}_face_stars.png").convert("RGB")
        width, height = stars.size
        centre = stars.crop((width // 4, height // 4, 3 * width // 4, 3 * height // 4))   # the stars inset width
        centre.resize((SIZE, SIZE), Image.LANCZOS).save(out / f"{snap}_stars.png")

        gas = Image.open(renders / "stills" / f"{snap}_face_gas.png").convert("L")
        gas.resize((SIZE, SIZE), Image.LANCZOS).save(out / f"{snap}_gas.png")
        written += 2
    for name in ["quantities.csv", "meta.json"]:
        shutil.copy(renders / name, out / name)
    return written


if __name__ == "__main__":
    source, target, *galaxies = sys.argv[1:]
    for galaxy in galaxies:
        print(galaxy, copy_galaxy(source, target, galaxy), "images")
