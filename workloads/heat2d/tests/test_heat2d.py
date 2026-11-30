import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import heat2d  # noqa: E402

EDGES = {"left": 300.0, "right": 25.0, "top": 25.0, "bottom": 25.0}


def serial(ny, nx, steps):
    u = heat2d.initial_field(ny, nx, EDGES, 25.0)
    local = np.zeros((ny + 2, nx))
    local[1:-1] = u
    lo, hi = heat2d.updatable_rows(0, ny, ny)
    for _ in range(steps):
        local = heat2d.step(local, heat2d.STABILITY_R, lo, hi)
    return local[1:-1]


def split(ny, nx, steps, ranks):
    """Simulate MPI: strips with halo rows exchanged by hand each step."""
    u = heat2d.initial_field(ny, nx, EDGES, 25.0)
    strips, meta = [], []
    for g0, g1 in heat2d.row_ranges(ny, ranks):
        loc = np.zeros((g1 - g0 + 2, nx))
        loc[1:-1] = u[g0:g1]
        strips.append(loc)
        meta.append(heat2d.updatable_rows(g0, g1 - g0, ny))
    for _ in range(steps):
        for i in range(ranks):  # exchange halos, as Sendrecv does
            if i > 0:
                strips[i][0] = strips[i - 1][-2]
            if i < ranks - 1:
                strips[i][-1] = strips[i + 1][1]
        strips = [heat2d.step(s, heat2d.STABILITY_R, *m) for s, m in zip(strips, meta)]
    return np.vstack([s[1:-1] for s in strips])


@pytest.mark.parametrize("ranks", [2, 3, 7])
def test_split_matches_serial(ranks):
    ny, nx, steps = 41, 30, 300
    assert np.allclose(split(ny, nx, steps, ranks), serial(ny, nx, steps))


def test_edges_stay_fixed_and_values_bounded():
    u = serial(30, 30, 500)
    assert np.all(u[:, 0] == 300.0) and np.all(u[:, -1] == 25.0)
    assert u.min() >= 25.0 - 1e-9 and u.max() <= 300.0 + 1e-9


def test_heat_flows_from_hot_edge():
    u = serial(30, 30, 2000)
    row = u[15]
    assert row[1] > row[10] > row[20] > 25.0  # falls off away from the hot edge


def test_reaches_linear_steady_state():
    # Left 300, right 25, top/bottom held on the same linear profile -> exact
    # steady state is a straight line across the plate.
    ny, nx = 12, 12
    lin = np.linspace(300.0, 25.0, nx)
    u = np.tile(lin, (ny, 1))
    u[1:-1, 1:-1] = 25.0
    local = np.zeros((ny + 2, nx))
    local[1:-1] = u
    lo, hi = heat2d.updatable_rows(0, ny, ny)
    for _ in range(5000):
        local = heat2d.step(local, heat2d.STABILITY_R, lo, hi)
    assert np.allclose(local[1:-1], np.tile(lin, (ny, 1)), atol=1e-3)


def test_parse_grid():
    assert heat2d.parse_grid("400x300") == (300, 400)
    with pytest.raises(ValueError):
        heat2d.parse_grid("400 by 300")


def test_full_run_writes_outputs(tmp_path):
    spec = {
        "name": "unit-test",
        "params": {"plate_size_mm": 50, "grid": "40x40", "material": "copper",
                   "edge_temp_c": EDGES, "time_steps": 400},
    }
    summary = heat2d.run(spec, tmp_path)
    for f in ("summary.json", "temps.csv", "field.npz"):
        assert (tmp_path / f).exists()
    assert json.loads((tmp_path / "summary.json").read_text())["cells"] == 1600
    assert 25.0 < summary["max_temp_c"] < 300.0


def test_unknown_material_rejected(tmp_path):
    spec = {"params": {"plate_size_mm": 50, "grid": "10x10", "material": "unobtanium",
                       "time_steps": 10}}
    with pytest.raises(ValueError):
        heat2d.run(spec, tmp_path)
