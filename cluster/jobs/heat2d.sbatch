#!/bin/bash
#SBATCH --job-name=heat2d
#SBATCH --partition=compute
#SBATCH --nodes=1
#SBATCH --ntasks=2
#SBATCH --mem=800M
#SBATCH --time=00:10:00
#SBATCH --output=%x-%j.out

source /etc/profile.d/modules.sh
module load mpi/openmpi-x86_64
source /shared/apps/venv/bin/activate
export OMPI_MCA_pml=ob1
export OMPI_MCA_btl=self,vader,tcp

echo "Job $SLURM_JOB_ID on $SLURM_JOB_NODELIST with $SLURM_NTASKS tasks"
mpirun -n $SLURM_NTASKS python /shared/apps/heat2d/heat2d.py \
  --spec /shared/apps/heat2d/examples/brake-disc.yaml \
  --out /shared/jobs/heat2d-$SLURM_JOB_ID
