# SimForge

A small simulation job platform that mirrors a real engineering-simulation stack:
a web app/API, a Slurm cluster with Open MPI, shared storage, and an AI track.

## Layout
- `workloads/heat2d/` – 2D heat-diffusion solver (serial or MPI)
- `services/api/` – FastAPI job API (MariaDB/SQLite)

## Run the heat solver
```bash
cd workloads/heat2d
module load mpi/openmpi-x86_64          # mpicc must be on PATH to build mpi4py
python3.12 -m venv ~/venvs/simforge && source ~/venvs/simforge/bin/activate
pip install -r requirements.txt
python heat2d.py --spec examples/brake-disc.yaml --out results/serial
mpirun -n 4 python heat2d.py --spec examples/brake-disc.yaml --out results/mpi4
```
