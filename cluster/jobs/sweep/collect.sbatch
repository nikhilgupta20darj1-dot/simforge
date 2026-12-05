#!/bin/bash
#SBATCH --job-name=collect
#SBATCH --partition=compute
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --time=00:05:00
#SBATCH --output=/shared/jobs/sweep/logs/collect-%j.out
/shared/apps/venv/bin/python /shared/apps/sweep/collect.py /shared/jobs/sweep
