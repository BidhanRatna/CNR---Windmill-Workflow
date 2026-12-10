# Windmill HPC Integration Experiments

These scripts document the experiments performed during the development of the CNR Windmill HPC orchestration prototype.

They are historical diagnostic and benchmarking tools, not components of the final HPC agent execution path.

## Experiments

### HPC Diagnostic
- File: `hpc_diagnostic.py`
- Checks available Slurm commands, SSH, Git, and Python on a Windmill worker.
- Helps determine whether the worker has direct HPC execution capabilities.

### HPC Network Check
- File: `hpc_network_check.py`
- Tests DNS resolution and TCP port 22 connectivity to configured HPC hosts.
- Configure the target hosts using `CNR_HPC_HOSTS`, as a comma-separated list.

### HPC Connection Test
- File: `hpc_connection_test.py`
- Checks DNS resolution, SSH availability, and TCP port 22 connectivity.
- Configure the target host using `CNR_HPC_HOST`.

### Research Benchmark
- File: `research_benchmark.py`
- Runs a Monte Carlo estimation of pi.
- Reports execution time, throughput, Python version, and hostname.
- Supports configurable sample counts, batches, and random seed.

## Windmill Metadata

Each experiment includes:
- A `.py` source file.
- A `.script.yaml` file containing its original Windmill configuration.
- A `.script.lock` file recording its Python runtime.

The configuration files reference their original Windmill paths under `u/ratn9421/`. These are historical exports and may require adjustments before redeployment.

## Security and Deployment

HPC hostnames are supplied through environment variables rather than hard-coded in the Python files.

Run connectivity tests only against systems you are authorized to access.

These scripts are provided for research documentation and reproducibility. They are not a replacement for the CNR HPC agent or its approved Slurm scripts.
