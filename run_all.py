"""Run all the project notebooks in order, from a clean kernel each time.

Examples (from the repository root):
    python run_all.py                      # run notebooks 00 to 16 (and 17-19 if present) in place
    python run_all.py --only 09 10         # run only notebooks 09 and 10
    python run_all.py --copy ../verify     # copy the project to ../verify and run the copy
    python run_all.py --resume             # skip the notebooks that already ran fine last time
    python run_all.py --keep-going         # do not stop at the first notebook that fails

Each notebook runs in a fresh kernel and is saved with its outputs. The time of each
notebook is written to reports/run_all_log.json (this file is also used by --resume).

Notebook 02 downloads a few galaxy images from the TNG website. It asks for my TNG API key
in a hidden box, which cannot work when nobody is typing. Here the key is read only from
the environment variable TNG_API_KEY. Without it, the notebook uses the images already saved
in data/images/, and only an image that is not on disk is shown as "not available". The key is never written in any file.
"""
import argparse
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

import nbformat
from nbclient import NotebookClient
from nbclient.exceptions import CellExecutionError, DeadKernelError

ROOT = Path(__file__).resolve().parent
LOG_FILE = Path("reports") / "run_all_log.json"


def parse_arguments(argv=None):
    """I read the command-line options."""
    parser = argparse.ArgumentParser(description="Run the project notebooks in order.")
    parser.add_argument("--only", nargs="+", metavar="NN",
                        help="run only these notebooks, given by their number (e.g. 09 10)")
    parser.add_argument("--copy", metavar="DIR",
                        help="copy the project to DIR first and run the notebooks there")
    parser.add_argument("--resume", action="store_true",
                        help="skip the notebooks that ran without error in the last run")
    parser.add_argument("--keep-going", action="store_true",
                        help="continue with the next notebook when one fails")
    parser.add_argument("--kernel", default="python3", help="Jupyter kernel name (default: python3)")
    parser.add_argument("--timeout", type=int, default=None,
                        help="maximum seconds per cell (default: no limit, some cells are long)")
    return parser.parse_args(argv)


def find_notebooks(project, only=None):
    """I list the numbered notebooks (00_..., 01_..., ...) in numeric order.

    The notebooks in notebooks/tng_lab/ are not included: they run only in the TNG JupyterLab.
    """
    notebooks = sorted((project / "notebooks").glob("[0-9][0-9]_*.ipynb"))
    if only:
        wanted = {number.zfill(2) for number in only}
        notebooks = [path for path in notebooks if path.name[:2] in wanted]
    return notebooks


def copy_project(destination, resume=False):
    """I copy the project (without git history and caches) to a new folder, like a fresh clone.

    With --resume I keep working in the copy made by the last run.
    """
    destination = Path(destination).resolve()
    if destination.exists():
        if resume:
            print(f"Resuming in the existing copy {destination}")
            return destination
        sys.exit(f"{destination} already exists: please choose a new folder.")
    # hidden folders (.git, caches, editor settings) and virtual environments are not copied
    ignore = shutil.ignore_patterns(".*", "__pycache__", "venv")
    shutil.copytree(ROOT, destination, ignore=ignore)
    print(f"Project copied to {destination}")
    return destination


def read_log(project):
    """I read the log of the last run (an empty dictionary if there is none)."""
    file = project / LOG_FILE
    if file.exists():
        return json.loads(file.read_text(encoding="utf-8"))
    return {}


def write_log(project, log):
    file = project / LOG_FILE
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(log, indent=2) + "\n", encoding="utf-8")


def uses_api_key(cell):
    """I recognise the cell of notebook 02 that asks for the TNG API key in a hidden box."""
    return cell.cell_type == "code" and "getpass(" in cell.source


def prepare_api_cells(notebook):
    """I change the API-key cells so that they can run without anybody typing.

    I return the original source of every changed cell, to put it back before saving:
    the saved notebook keeps my code exactly as I wrote it.
    """
    originals = {}
    has_key = bool(os.environ.get("TNG_API_KEY"))
    for index, cell in enumerate(notebook.cells):
        if not uses_api_key(cell):
            continue
        originals[index] = cell.source
        if has_key:
            # the key comes from the environment instead of the hidden box
            cell.source = cell.source.replace('getpass("TNG API key: ")',
                                              'os.environ["TNG_API_KEY"]')
            cell.source = "import os\n" + cell.source
        else:
            # no key: the notebook runs with an empty key and uses the images already on disk
            cell.source = cell.source.replace('getpass("TNG API key: ")', '""')
    return originals


def run_notebook(path, kernel, timeout):
    """I run one notebook in a fresh kernel and save it with its outputs.

    The notebook is saved even when a cell fails, so I can see the error in it.
    I return None if everything ran, or the error message.
    """
    notebook = nbformat.read(path, as_version=4)
    originals = prepare_api_cells(notebook)
    client = NotebookClient(notebook, kernel_name=kernel, timeout=timeout,
                            resources={"metadata": {"path": str(path.parent)}})
    error = None
    try:
        client.execute()
    except CellExecutionError as problem:
        last_line = str(problem).strip().splitlines()[-1]
        error = re.sub(r"\x1b\[[0-9;]*m", "", last_line)   # I remove the terminal colour codes
    except DeadKernelError:
        # on Nuvolos (4 GB) this usually means the kernel ran out of memory
        error = "the kernel died (out of memory?)"
    finally:
        for index, source in originals.items():
            notebook.cells[index].source = source
        nbformat.write(notebook, path)
    return error


def limit_threads():
    """Nuvolos gives 1 CPU and 4 GB: I ask numpy, PyTorch and TensorFlow to use one thread.

    The kernels inherit these variables. Too many threads on one CPU only slow things down.
    """
    for name in ["OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                 "TF_NUM_INTRAOP_THREADS", "TF_NUM_INTEROP_THREADS"]:
        os.environ.setdefault(name, "1")
    os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")   # fewer TensorFlow messages
    # I do not set MPLBACKEND: the kernels keep the inline backend, so the saved notebooks keep their figures


def main(argv=None):
    options = parse_arguments(argv)
    project = copy_project(options.copy, options.resume) if options.copy else ROOT
    notebooks = find_notebooks(project, options.only)
    if not notebooks:
        sys.exit("No notebook found.")
    limit_threads()

    log = read_log(project)
    failures = []
    for path in notebooks:
        name = path.name
        if options.resume and log.get(name, {}).get("status") == "ok":
            print(f"{name}: already done, skipped")
            continue
        print(f"{name}: running...", flush=True)
        start = time.time()
        error = run_notebook(path, options.kernel, options.timeout)
        seconds = round(time.time() - start, 1)
        log[name] = {"status": "ok" if error is None else "error", "seconds": seconds,
                     "finished": time.strftime("%Y-%m-%d %H:%M:%S")}
        if error:
            log[name]["error"] = error
        write_log(project, log)   # after every notebook, so --resume works after a crash
        print(f"{name}: {'ok' if error is None else 'FAILED (' + error + ')'} in {seconds} s")
        if error:
            failures.append(name)
            if not options.keep_going:
                break

    total = sum(entry["seconds"] for entry in log.values())
    print(f"\nTotal time in the log: {total / 60:.1f} min. Log: {project / LOG_FILE}")
    if failures:
        print("Failed:", ", ".join(failures))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
