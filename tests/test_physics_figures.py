"""Tests of the drawing helpers (colour scales, arrows, film timeline)."""
import numpy as np
import pytest

pytest.importorskip("matplotlib")
from src import physics_figures as pf


def test_film_schedule_holds_and_order():
    snaps = [72, 78, 79, 84, 85]
    frames = pf.film_schedule(snaps)
    starts = [a for a, b, u, w in frames]
    assert starts == sorted(starts)                                         # time only moves forward
    held_78 = sum(1 for a, b, u, w in frames if a == 78 and w == 0 and u == 0)
    assert held_78 >= pf.HOLDS[78]
    assert frames[-1][0] == 85 and frames[-1][3] == 0
    assert all(0 <= w <= 1 for *_, w in frames)


def test_to_rgb_fixed_scale_and_background():
    v = np.array([[4.0, 7.5], [np.nan, 5.75]], dtype=np.float32)
    rgb = pf.to_rgb({"temperature": v}, "temperature", background=(10, 20, 30))
    assert rgb.shape == (2, 2, 3) and rgb.dtype == np.uint8
    assert tuple(rgb[1, 0]) == (10, 20, 30)
    assert not np.array_equal(rgb[0, 0], rgb[0, 1])                         # both ends of the scale differ


def test_arrow_segments_follow_velocity():
    vx = np.array([[100.0, np.nan]], dtype=np.float32)
    vy = np.array([[0.0, 0.0]], dtype=np.float32)
    segs = pf.arrow_segments({"arrow_vx": vx, "arrow_vy": vy}, 200)
    assert len(segs) == 1
    x0, y0, x1, y1 = segs[0]
    assert x1 > x0 and y1 == pytest.approx(y0)
    up = pf.arrow_segments({"arrow_vx": np.zeros((1, 1)), "arrow_vy": np.full((1, 1), 100.0)}, 100)
    assert up[0][3] < up[0][1]                                              # +vy points up the image
