#!/bin/bash
#SBATCH --job-name=memhog
#SBATCH --ntasks=1
#SBATCH --mem=200M
#SBATCH --time=00:05:00
#SBATCH --output=memhog-%j.out

python3 -c '
import time
data = b"x" * (500 * 1024 * 1024)
print("allocated 500 MB, holding it for 35 s", flush=True)
time.sleep(35)
print("still alive at the end")
'
