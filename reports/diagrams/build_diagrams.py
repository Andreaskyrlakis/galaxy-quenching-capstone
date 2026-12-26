"""Compile the TikZ diagrams of reports/diagrams/ into PDF and PNG.

Each d*.tex file holds only a tikzpicture, so the report can \\input it.
This script wraps each one in a standalone document, runs pdflatex in a
temporary folder, and writes <name>.pdf and <name>.png (300 dpi) next to it.

Needs pdflatex (with the tikz, standalone and newtx packages) and pdftoppm.
Usage, from the project folder:  python reports/diagrams/build_diagrams.py [names]
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent

WRAPPER = r"""\documentclass[border=4pt]{standalone}
\usepackage[T1]{fontenc}
\usepackage{newtxtext,newtxmath}   % Times-like, close to the STIX font of the nb19 figures
\input{diagrams_preamble}
\begin{document}
\input{NAME}
\end{document}
"""


def build(name: str) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for f in HERE.glob("*.tex"):
            shutil.copy(f, tmp / f.name)
        (tmp / "wrap.tex").write_text(WRAPPER.replace("NAME", name), encoding="utf8")
        run = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "wrap.tex"],
                             cwd=tmp, capture_output=True, text=True)
        if run.returncode != 0:
            print(run.stdout[-3000:])
            raise SystemExit(f"{name}: pdflatex failed")
        shutil.copy(tmp / "wrap.pdf", HERE / f"{name}.pdf")
        subprocess.run(["pdftoppm", "-png", "-r", "300", "-singlefile", "wrap.pdf", "wrap"],
                       cwd=tmp, check=True)
        shutil.copy(tmp / "wrap.png", HERE / f"{name}.png")
    print(f"{name}: pdf and png written")


if __name__ == "__main__":
    names = sys.argv[1:] or sorted(p.stem for p in HERE.glob("d[0-9]_*.tex"))
    for n in names:
        build(n)
