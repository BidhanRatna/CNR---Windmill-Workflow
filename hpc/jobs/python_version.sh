#!/bin/bash
#SBATCH --partition=nine
#SBATCH --cpus-per-task=1
#SBATCH --mem=1G
#SBATCH --time=00:02:00

hostname
python3 --version
echo PYTHON_ENVIRONMENT_TEST_SUCCESS
