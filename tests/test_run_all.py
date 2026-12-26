"""Quick checks of run_all.py (options, notebook order, API-key cells). No notebook is run."""
import nbformat

import run_all


def _project_with(tmp_path, names):
    folder = tmp_path / "notebooks"
    (folder / "tng_lab").mkdir(parents=True)
    for name in names:
        (folder / name).write_text("{}")
    (folder / "tng_lab" / "lab_01_explore.ipynb").write_text("{}")
    return tmp_path


def test_options_have_safe_defaults():
    options = run_all.parse_arguments([])
    assert options.only is None and options.copy is None
    assert not options.resume and not options.keep_going
    options = run_all.parse_arguments(["--only", "9", "10", "--keep-going"])
    assert options.only == ["9", "10"] and options.keep_going


def test_notebooks_are_found_in_numeric_order(tmp_path):
    project = _project_with(tmp_path, ["10_b.ipynb", "02_a.ipynb", "17_c.ipynb", "notes.ipynb"])
    names = [path.name for path in run_all.find_notebooks(project)]
    assert names == ["02_a.ipynb", "10_b.ipynb", "17_c.ipynb"]   # no tng_lab, no unnumbered file
    names = [path.name for path in run_all.find_notebooks(project, only=["2", "17"])]
    assert names == ["02_a.ipynb", "17_c.ipynb"]


def test_api_cell_uses_saved_images_without_key(monkeypatch):
    monkeypatch.delenv("TNG_API_KEY", raising=False)
    notebook = nbformat.v4.new_notebook(cells=[
        nbformat.v4.new_code_cell('api_key = getpass("TNG API key: ")'),
        nbformat.v4.new_code_cell("x = 1"),
        nbformat.v4.new_code_cell("file = get_image(78, 1, 'stars')"),
    ])
    originals = run_all.prepare_api_cells(notebook)
    assert sorted(originals) == [0]                      # only the hidden-box cell changes
    assert notebook.cells[0].source == 'api_key = ""'    # an empty key: the saved images are used
    assert notebook.cells[1].source == "x = 1"
    assert notebook.cells[2].source == "file = get_image(78, 1, 'stars')"


def test_api_key_comes_from_the_environment(monkeypatch):
    monkeypatch.setenv("TNG_API_KEY", "dummy")
    notebook = nbformat.v4.new_notebook(cells=[
        nbformat.v4.new_code_cell('api_key = getpass("TNG API key: ")')])
    run_all.prepare_api_cells(notebook)
    assert 'os.environ["TNG_API_KEY"]' in notebook.cells[0].source
    assert "dummy" not in notebook.cells[0].source      # the key itself never enters the notebook
