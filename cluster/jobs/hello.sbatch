#!/bin/bash
#SBATCH --job-name=hello
#SBATCH --partition=compute
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --time=00:05:00
#SBATCH --output=hello-%j.out

echo "Job $SLURM_JOB_ID running on $(hostname) at $(date)"
sleep 60
echo "Done"
