#!/usr/bin/env python3
"""2D heat diffusion on a rectangular plate (explicit finite differences).

Runs serially, or in parallel under MPI (mpi4py + Open MPI): the plate is split
into horizontal strips, one per rank, and neighbouring ranks swap one "halo"
row every time step.

    python heat2d.py --spec examples/brake-disc.yaml --out results/
    mpirun -n 4 python heat2d.py --spec examples/brake-disc.yaml --out results/
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

import numpy as np

try:
    from mpi4py import MPI

    COMM = MPI.COMM_WORLD
    PROC_NULL = MPI.PROC_NULL
except ImportError:  # serial fallback, no MPI installed
    COMM = None
    PROC_NULL = -1

# Thermal properties at room temperature (typical handbook values).
# k = conductivity [W/(m*K)], alpha = diffusivity [m^2/s]
MATERIALS = {
    "steel": {"k": 50.0, "alpha": 1.172e-5},
    "stainless_steel": {"k": 16.2, "alpha": 4.2e-6},
    "aluminium": {"k": 205.0, "alpha": 9.7e-5},
    "copper": {"k": 385.0, "alpha": 1.11e-4},
}

# Explicit scheme is stable when r = alpha*dt/dx^2 <= 0.25. We use 0.2.
STABILITY_R = 0.2


def parse_grid(grid: str) -> tuple[int, int]:
    """'400x300' -> (ny=300, nx=400): width x height, like an image."""
    m = re.fullmatch(r"\s*(\d+)\s*x\s*(\d+)\s*", str(grid))
    if not m:
        raise ValueError(f"grid must look like '400x400', got {grid!r}")
    nx, ny = int(m.group(1)), int(m.group(2))
    if not (3 <= nx <= 4000 and 3 <= ny <= 4000):
        raise ValueError("grid sides must be between 3 and 4000 cells")
    return ny, nx


def initial_field(ny: int, nx: int, edges: dict, initial: float) -> np.ndarray:
    """Whole plate at `initial` degC, with fixed temperatures on the 4 edges."""
    u = np.full((ny, nx), float(initial))
    u[0, :] = edges.get("top", initial)
    u[-1, :] = edges.get("bottom", initial)
    u[:, 0] = edges.get("left", initial)
    u[:, -1] = edges.get("right", initial)
    return u


def row_ranges(ny: int, size: int) -> list[tuple[int, int]]:
    """Split rows 0..ny-1 into `size` contiguous strips (start, stop)."""
    bounds = np.linspace(0, ny, size + 1).round().astype(int)
    return [(int(bounds[i]), int(bounds[i + 1])) for i in range(size)]


def updatable_rows(g_start: int, n_local: int, ny: int) -> tuple[int, int]:
    """Local row indices [lo, hi) that are interior rows of the global plate.

    Local array row i (1..n_local) holds global row g_start + i - 1.
    Global rows 0 and ny-1 are fixed edges and never updated.
    """
    lo = max(1, 2 - g_start)
    hi = min(n_local, ny - 1 - g_start) + 1
    return lo, hi


def step(local: np.ndarray, r: float, lo: int, hi: int) -> np.ndarray:
    """One explicit time step on a strip with halo rows at local[0], local[-1]."""
    new = local.copy()
    if hi > lo:
        c = local[lo:hi, 1:-1]
        new[lo:hi, 1:-1] = c + r * (
            local[lo - 1 : hi - 1, 1:-1]  # row above
            + local[lo + 1 : hi + 1, 1:-1]  # row below
            + local[lo:hi, :-2]  # left
            + local[lo:hi, 2:]  # right
            - 4.0 * c
        )
    return new


def exchange_halos(local: np.ndarray, rank: int, size: int) -> None:
    """Swap edge rows with neighbours: send my first/last real row, receive halos."""
    if COMM is None or size == 1:
        return
    up = rank - 1 if rank > 0 else PROC_NULL
    down = rank + 1 if rank < size - 1 else PROC_NULL
    COMM.Sendrecv(local[1], dest=up, recvbuf=local[-1], source=down)
    COMM.Sendrecv(local[-2], dest=down, recvbuf=local[0], source=up)


def load_spec(path: str) -> dict:
    text = Path(path).read_text()
    if path.endswith((".yaml", ".yml")):
        import yaml  # only needed for YAML specs

        return yaml.safe_load(text)
    return json.loads(text)


def run(spec: dict, out_dir: Path) -> dict:
    rank = COMM.Get_rank() if COMM else 0
    size = COMM.Get_size() if COMM else 1

    p = spec["params"]
    material = p.get("material", "steel")
    if material not in MATERIALS:
        raise ValueError(f"unknown material {material!r}; known: {sorted(MATERIALS)}")
    alpha = MATERIALS[material]["alpha"]
    ny, nx = parse_grid(p["grid"])
    if size > ny:
        raise ValueError(f"{size} ranks but only {ny} rows; use fewer ranks")
    width_m = float(p["plate_size_mm"]) / 1000.0
    dx = width_m / (nx - 1)
    dt = STABILITY_R * dx * dx / alpha
    steps = int(p["time_steps"])
    sample_every = max(1, steps // 200)

    g = initial_field(ny, nx, p.get("edge_temp_c", {}), p.get("initial_temp_c", 25.0))
    g_start, g_stop = row_ranges(ny, size)[rank]
    n_local = g_stop - g_start
    local = np.zeros((n_local + 2, nx))
    local[1:-1] = g[g_start:g_stop]
    lo, hi = updatable_rows(g_start, n_local, ny)

    history = []
    t0 = time.perf_counter()
    for s in range(1, steps + 1):
        exchange_halos(local, rank, size)
        local = step(local, STABILITY_R, lo, hi)
        if s % sample_every == 0 or s == steps:
            real = local[1:-1]
            mx, total = float(real.max()), float(real.sum())
            if COMM and size > 1:
                mx = COMM.allreduce(mx, op=MPI.MAX)
                total = COMM.allreduce(total, op=MPI.SUM)
            history.append((s, s * dt, mx, total / (ny * nx)))
    runtime = time.perf_counter() - t0

    parts = COMM.gather(local[1:-1], root=0) if COMM and size > 1 else [local[1:-1]]
    if rank != 0:
        return {}

    field = np.vstack(parts)
    out_dir.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out_dir / "field.npz", temperature_c=field)
    with open(out_dir / "temps.csv", "w") as f:
        f.write("step,time_s,max_temp_c,mean_temp_c\n")
        for s, t, mx, mean in history:
            f.write(f"{s},{t:.6g},{mx:.4f},{mean:.4f}\n")
    _heatmap(field, width_m, out_dir / "heatmap.png", spec.get("name", "heat2d"))

    summary = {
        "name": spec.get("name"),
        "solver": "heat2d",
        "material": material,
        "grid": f"{nx}x{ny}",
        "cells": nx * ny,
        "ranks": size,
        "time_steps": steps,
        "dt_s": dt,
        "simulated_time_s": steps * dt,
        "max_temp_c": float(field[1:-1, 1:-1].max()),
        "mean_temp_c": float(field.mean()),
        "runtime_s": round(runtime, 3),
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2))
    return summary


def _heatmap(field: np.ndarray, width_m: float, path: Path, title: str) -> None:
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return  # images are optional; data files are always written
    ny, nx = field.shape
    h_mm = width_m * 1000 * (ny - 1) / (nx - 1)
    fig, ax = plt.subplots(figsize=(6, 5))
    im = ax.imshow(field, cmap="inferno", origin="upper",
                   extent=[0, width_m * 1000, h_mm, 0])
    fig.colorbar(im, ax=ax, label="Temperature (°C)")
    ax.set_xlabel("x (mm)")
    ax.set_ylabel("y (mm)")
    ax.set_title(title)
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--spec", required=True, help="job spec (.yaml or .json)")
    ap.add_argument("--out", default="results", help="output folder")
    args = ap.parse_args(argv)
    summary = run(load_spec(args.spec), Path(args.out))
    if summary:
        print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
