#!/bin/bash -l
#SBATCH --job-name=sweep
#SBATCH --partition=compute
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --time=00:30:00
#SBATCH --array=0-3
#SBATCH --output=/shared/jobs/sweep/logs/sweep-%A_%a.out
module load mpi/openmpi-x86_64
set -eo pipefail
PY=/shared/apps/venv/bin/python
OUT=/shared/jobs/sweep/case-$SLURM_ARRAY_TASK_ID
mkdir -p "$OUT"
$PY /shared/apps/sweep/make_case.py /shared/jobs/sweep/cases.csv "$SLURM_ARRAY_TASK_ID" "$OUT/spec.yaml"
cd /shared/apps/heat2d
$PY heat2d.py --spec "$OUT/spec.yaml" --out "$OUT"
