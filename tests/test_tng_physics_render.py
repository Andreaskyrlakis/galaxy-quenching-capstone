"""Tests of the gas physics formulas and the weighted projection (no simulation data needed)."""
import numpy as np
import pytest

from src.tng_physics_render import (GAMMA, K_B, KEV, M_P, X_H, gas_properties, hubble, project_maps,
                                    radial_velocity, rotate_view)

H, A = 0.6774, 0.8


def code_u_for(temperature, x_e):
    """InternalEnergy (code units, (km/s)^2) that gives `temperature` for electron abundance x_e."""
    mu = 4.0 / (1 + 3 * X_H + 4 * X_H * x_e) * M_P
    return temperature * K_B / ((GAMMA - 1) * mu) / 1e10


def test_temperature_of_ionised_and_neutral_gas():
    for x_e, mu_expected in [(1.157, 0.588), (0.0, 1.220)]:     # fully ionised / neutral primordial gas
        u = code_u_for(1e6, x_e)
        p = gas_properties([u], [1e-4], [x_e], A, H)
        assert p["temperature"][0] == pytest.approx(1e6, rel=1e-9)
        mu = 4.0 / (1 + 3 * X_H + 4 * X_H * x_e)
        assert mu == pytest.approx(mu_expected, abs=2e-3)


def test_density_units_and_entropy():
    # 1e-4 code density = 1e6 Msun/h per (ckpc/h)^3 -> physical g/cm^3
    p = gas_properties([code_u_for(1e7, 1.157)], [1e-4], [1.157], A, H)
    rho = 1e-4 * 1e10 * 1.98847e33 * H ** 2 / (3.085678e21 ** 3 * A ** 3)
    assert p["n_h"][0] == pytest.approx(X_H * rho / M_P, rel=1e-9)
    assert p["n_e"][0] == pytest.approx(1.157 * p["n_h"][0], rel=1e-9)
    assert p["entropy"][0] == pytest.approx(K_B * 1e7 / p["n_e"][0] ** (2 / 3) / KEV, rel=1e-9)
    # pressure P/k = n T with n = rho / (mu m_p)
    mu = 4.0 / (1 + 3 * X_H + 4 * X_H * 1.157) * M_P
    assert p["pressure"][0] == pytest.approx(rho / mu * 1e7, rel=1e-9)


def test_cooling_time_and_star_forming_cells():
    u = code_u_for(1e6, 1.157)
    p = gas_properties([u, u, u], [1e-4] * 3, [1.157] * 3, A, H,
                       cooling_rate=[-1e-23, 1e-23, -1e-23], sfr=[0, 0, 0.1], metallicity=[0.0127] * 3)
    rho = 1e-4 * 1e10 * 1.98847e33 * H ** 2 / (3.085678e21 ** 3 * A ** 3)
    expected = rho * u * 1e10 / (p["n_h"][0] ** 2 * 1e-23) / 3.15576e16
    assert p["cooling_time"][0] == pytest.approx(expected, rel=1e-9)
    assert np.isnan(p["cooling_time"][1])                  # net heating: left out
    assert np.isnan(p["cooling_time"][2])                  # star-forming: left out
    assert p["temperature"][2] == 1e3 and p["temperature_raw"][2] == pytest.approx(1e6)
    assert p["metallicity"][0] == pytest.approx(1.0)


def test_radial_velocity_sign_and_hubble_flow():
    pos = np.array([[10.0, 0, 0], [0, -20.0, 0]])
    vel = np.array([[100.0, 0, 0], [0, 50.0, 0]])            # first moves out, second moves in
    vr = radial_velocity(pos, vel, np.zeros(3), 0.0)
    assert vr == pytest.approx([100.0, -50.0])
    hz = hubble(0.0, H, 0.31)
    assert hz == pytest.approx(0.06774, rel=1e-6)            # 67.74 km/s/Mpc in km/s per kpc
    assert radial_velocity(pos, vel, np.zeros(3), hz)[0] == pytest.approx(100 + 10 * hz)


def test_rotate_view_edge_on_puts_disc_axis_vertical():
    x, y, z = rotate_view(np.array([[0, 0, 5.0]]), np.pi / 2)
    assert abs(x[0]) < 1e-12 and abs(y[0]) == pytest.approx(5.0) and abs(z[0]) < 1e-9


def make_cloud(n=20000, seed=0, outflow=True):
    rng = np.random.default_rng(seed)
    pos = rng.normal(0, 15, (n, 3))
    r_hat = pos / np.linalg.norm(pos, axis=1)[:, None]
    vel = (1 if outflow else -1) * 200 * r_hat
    p = gas_properties(np.full(n, code_u_for(1e6, 1.157)), np.full(n, 1e-4), np.full(n, 1.157), A, H,
                       cooling_rate=np.full(n, -1e-23), sfr=np.zeros(n), metallicity=np.full(n, 0.0127))
    gas = {"pos": pos, "vel": vel, "mass": np.full(n, 1e6), "sigma": np.full(n, 1.0), "sfr": np.zeros(n),
           "radial_velocity": radial_velocity(pos, vel, np.zeros(3), 0.0), **p}
    stars = {"pos": rng.normal(0, 3, (500, 3)), "mass": np.full(500, 1e6), "sigma": np.full(500, 0.5),
             "age_myr": np.r_[np.full(100, 50.0), np.full(400, 5000.0)]}
    return gas, stars


def test_weighted_maps_keep_constant_fields_and_show_outflow():
    gas, stars = make_cloud()
    maps = project_maps(gas, stars, (80, 80), (64, 64), np.pi / 2, arrows=8)
    t = maps["temperature"]
    assert np.nanmax(np.abs(t - 6.0)) < 1e-2                 # mass-weighted log T of a 1e6 K cloud
    assert np.nanmax(np.abs(maps["metallicity"])) < 1e-2
    centre = maps["radial_velocity"][24:40, 24:40]
    assert np.nanmean(centre) > 50                           # outflow -> positive
    inflow = project_maps(*make_cloud(outflow=False), (80, 80), (64, 64), np.pi / 2, arrows=8)
    assert np.nanmean(inflow["radial_velocity"][24:40, 24:40]) < -50
    # arrows point away from the centre: right half has vx > 0, top rows (row 0 = top) have vy > 0
    ax, ay = maps["arrow_vx"], maps["arrow_vy"]
    assert np.nanmean(ax[:, 5:]) > 0 > np.nanmean(ax[:, :3])
    assert np.nanmean(ay[:3, :]) > 0 > np.nanmean(ay[5:, :])
    # young stars are a fifth of the stellar mass
    assert maps["young_stars_column"].sum() / maps["stars_column"].sum() == pytest.approx(0.2, rel=0.05)


def test_image_orientation_top_is_positive_y():
    gas, stars = make_cloud(n=4000)
    gas["pos"] = gas["pos"] * 0.1 + np.array([0, 0, 25.0])  # a blob above the disc (disc z > 0)
    maps = project_maps(gas, stars, (80, 80), (64, 64), 0.0, arrows=8)
    col = maps["gas_column"]
    # face-on (angle 0): disc z is depth; blob at the centre
    assert np.unravel_index(np.argmax(col), col.shape) in [(31, 31), (31, 32), (32, 31), (32, 32)]
    edge = project_maps(gas, stars, (80, 80), (64, 64), np.pi / 2, arrows=8)["gas_column"]
    row = np.unravel_index(np.argmax(edge), edge.shape)[0]
    assert row != 31 and row != 32                           # edge-on: off the mid-plane
