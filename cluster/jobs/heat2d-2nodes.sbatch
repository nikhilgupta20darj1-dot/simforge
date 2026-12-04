#!/bin/bash
#SBATCH --job-name=heat2d-2n
#SBATCH --partition=compute
#SBATCH --nodes=2
#SBATCH --ntasks=4
#SBATCH --ntasks-per-node=2
#SBATCH --mem=800M
#SBATCH --time=00:10:00
#SBATCH --output=%x-%j.out

source /etc/profile.d/modules.sh
module load mpi/openmpi-x86_64
source /shared/apps/venv/bin/activate

# Use only the cluster network (enp0s8); the NAT card has the same IP on every VM
export OMPI_MCA_btl_tcp_if_include=enp0s8
export OMPI_MCA_oob_tcp_if_include=enp0s8
export OMPI_MCA_pml=ob1
export OMPI_MCA_btl=self,vader,tcp

echo "Job $SLURM_JOB_ID on nodes: $SLURM_JOB_NODELIST, tasks: $SLURM_NTASKS"
mpirun -n $SLURM_NTASKS hostname
mpirun -n $SLURM_NTASKS python /shared/apps/heat2d/heat2d.py \
  --spec /shared/apps/heat2d/examples/brake-disc.yaml \
  --out /shared/jobs/heat2d-$SLURM_JOB_ID
