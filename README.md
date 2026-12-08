k# CNR – Windmill HPC Workflow Orchestration

**University of Idaho | Research Computing Proof of Concept**

**Project contributor:** Bidhan Ratna
**Last updated:** December 2026

## 1. Project Overview

This project explores how researchers can submit computational workflows using GitHub repositories, YAML configuration files, and a terminal-based interface, with Windmill coordinating execution.

The project also includes a proof-of-concept integration with the University of Idaho's high-performance computing (HPC) infrastructure. This uses a pull-based architecture in which a Python agent on an authorized HPC host retrieves work from Windmill and submits it to the Slurm scheduler.

The implementation currently demonstrates two working but separate workflows.

## 2. System Architecture

### Workflow A — Terminal-Based Windmill Execution

```text
Researcher Terminal
       |
       v
CNR CLI (cli/cnr.py)
       |
       v
Flask Gateway (gateway/app.py)
       |
       v
Windmill YAML Runner
       |
       v
GitHub Repository + YAML
       |
       v
Execution on Windmill Worker
```

The CLI identifies the GitHub repository and YAML configuration, then submits the job through the Flask gateway to a generic Windmill runner.

### Workflow B — Windmill-to-HPC Execution

```text
Windmill Mailbox
       ^
       | HTTPS request
       |
Zaphod HPC Python Agent
       |
       v
Slurm Scheduler (sbatch)
       |
       v
HPC CPU Compute Node
```

The HPC agent contacts Windmill through its authenticated API, claims a pending job, selects an approved batch script, and submits it to Slurm.

These two workflows are not yet connected into a single end-to-end terminal-to-HPC submission system.

## 3. Repository Structure

```text
cli/
    cnr.py                   Terminal-based CNR interface

gateway/
    app.py                   Flask API and monitoring dashboard
    templates/               Dashboard HTML templates

windmill/
    github_yaml_runner.py    Generic GitHub YAML workflow runner
    cnr_hpc_mailbox.py       HPC job mailbox
    github_yaml_runner.script.yaml
    github_yaml_runner.script.lock

hpc/
    cnr_hpc_agent.py         HPC-side job retrieval agent
    jobs/
        smoke.sh             Basic Slurm test
        python_version.sh    Python environment test
```

The repository root also contains research workflow examples such as `cnr-smoke.yaml`, `cnr-validation.yaml`, `cnr-multistep.yaml`, and `cnr-job.yaml`.

## 4. Requirements

For local CLI and Flask development:

- Python 3
- Git
- Flask
- Requests
- A configured Windmill workspace and API token

For Windmill execution:

- An accessible Windmill instance
- A deployed generic YAML runner
- Appropriate access to the GitHub repository
- Python dependencies required by the Windmill scripts, including PyYAML

For HPC execution:

- University-authorized HPC account access
- Slurm commands such as `sbatch`
- Network access from the approved HPC host to the Windmill HTTPS API
- An approved location for running the HPC agent

## 5. Local Installation

Clone the repository:

```bash
git clone https://github.com/BidhanRatna/CNR---Windmill-Workflow.git
cd CNR---Windmill-Workflow
```

Create a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install flask requests
```

The root `requirements.txt` documents dependencies for the original research experiment and is not a complete installation specification for the CNR gateway.

Configure a Windmill API token in the terminal.

For macOS Zsh:

```zsh
read -rs "WM_TOKEN?Windmill API token: "
echo
export WM_TOKEN
```

Set the Windmill instance and workspace if needed:

```bash
export WINDMILL_URL="https://cnr-juniper.hpc.uidaho.edu"
export WINDMILL_WORKSPACE="bidhan"
```

Start the Flask development server:

```bash
python3 -c 'from gateway.app import app; app.run(host="127.0.0.1", port=8000, debug=False)'
```

Verify:

```bash
curl http://127.0.0.1:8000/health
```

Access the local monitoring dashboard at:

`http://127.0.0.1:8000`

The local SQLite database is initialized by the gateway and is intentionally excluded from Git.

## 6. Terminal Workflow Submission

With Flask running, open another terminal in the repository directory.

Submit a smoke-test workflow:

```bash
python3 cli/cnr.py repo run . --yaml cnr-smoke.yaml
```

The CLI uses `CNR_API_URL` to locate the Flask gateway and defaults to `http://127.0.0.1:8000`.

To use another port:

```bash
CNR_API_URL=http://127.0.0.1:8001 \
python3 cli/cnr.py repo run . --yaml cnr-smoke.yaml
```

The CLI detects repository information from the local Git remote. The Windmill runner downloads the selected branch from GitHub, so local changes must be pushed before they can be executed remotely.

The CLI prints the submitted Windmill job ID and a dashboard link. Submission alone does not establish successful execution; inspect the completed run.

## 7. Windmill Setup

The prototype uses the following scripts in workspace `bidhan`:

- `u/ratn9421/github_yaml_runner`
- `u/ratn9421/cnr_hpc_mailbox`

The generic YAML runner uses a GitHub credential resource previously configured at `u/ratn9421/intricate_github`.

The mailbox uses a Windmill variable at `u/ratn9421/cnr_hpc_mailbox`, initially containing:

```json
{"status":"empty"}
```

The mailbox script supports four operations:

| Action | Purpose |
|---|---|
| `enqueue` | Store a supported script name as a pending job |
| `claim` | Retrieve and mark a pending job as claimed |
| `status` | Display the mailbox contents |
| `reset` | Clear the mailbox |

The `script_name` argument currently supports `smoke` and `python_version`.

Credentials must be created and configured separately. Do not commit API tokens or other secrets to the repository.

## 8. HPC Agent and Slurm

The HPC agent is located in:

`hpc/cnr_hpc_agent.py`

On an approved HPC host, place the agent and its `jobs/` directory together under the user's `~/cnr-hpc-agent/` directory, as expected by the current prototype.

The agent requires the `WM_TOKEN` environment variable and access to the Windmill API.

To run a manual test:

1. In Windmill, run the mailbox with `action = reset`.
2. Run it again with `action = enqueue` and `script_name = smoke` or `python_version`.
3. Confirm the response contains `"success": true` and `"status": "queued"`.
4. On the HPC host, configure the API token and execute:

```bash
python3 ~/cnr-hpc-agent/cnr_hpc_agent.py
```

The agent claims the job, selects the locally installed approved `.sh` script and submits it using `sbatch`.

To check the submitted job, use its returned Slurm job ID:

```bash
squeue -j JOB_ID
cat ~/cnr-hpc-agent/jobs/cnr-JOB_ID.out
```

Replace `JOB_ID` with the actual number.

The agent currently runs manually. Do not operate it as a persistent service on a shared HPC login host without administrator approval.

## 9. Verified Results

### Terminal → Flask → Windmill

A smoke-test workflow submitted using `cnr-smoke.yaml` completed successfully through the GitHub YAML runner.

Example Windmill job ID:

`01a25424-6a26-f826-9a18-6f0b8f230a24`

### Windmill → HPC → Slurm

Two different approved scripts were successfully selected from Windmill and executed through the same HPC agent.

| Script | Slurm Job ID | Verification |
|---|---|---|
| `smoke` | `5313866` | `CNR_HPC_SUCCESS` |
| `python_version` | `5313869` | `PYTHON_ENVIRONMENT_TEST_SUCCESS` |

These tests demonstrate dynamic script-name selection without modifying the HPC agent between jobs.

## 10. Original Triangle Attack Workload

The repository originally explored using Windmill to launch a computationally intensive Triangle Attack research workload.

Relevant files include:

- `triangle_attack.py`
- `cnr-job.yaml`
- `requirements.txt`

The original reduced test configuration used one model, two adversarial-training epochs, 10 samples and a 2,000-query attack budget.

The expected pretrained weights are located at:

`models/mnist_vgg16.pth`

This model file must be obtained and installed separately if it is not included in the repository.

Expected research outputs include `results/`, `defended_models/` and `checkpoints/`.

The Triangle Attack workload has not been verified as an end-to-end job through the new HPC pull-based agent.

## 11. Current Limitations

The project is a research prototype, not a production-ready, multi-user orchestration system.

Current limitations include:

- Terminal submission and HPC pull-based submission remain separate.
- The HPC mailbox handles only one job at a time.
- Mailbox claims are not atomic and are not safe for multiple concurrent agents.
- Jobs support only explicitly approved script names.
- Batch scripts are stored locally on the HPC host.
- The agent does not yet report Slurm completion status and output back to Windmill.
- Agent execution is manual.
- The current configuration uses project-specific Windmill paths and an HPC-specific working directory.
- The local Flask gateway is intended for development and should not be exposed publicly without production authentication, authorization and deployment controls.

## 12. Recommended Future Development

Future development should focus on integrating repository YAML submissions with the HPC mailbox, implementing a durable multi-job queue with atomic claiming and failure recovery, adding Slurm job status reporting, and supporting secure deployment of the HPC agent at a university-approved location.

Additional priorities include configurable paths, automated tests, documented credential provisioning, and multi-user authorization.

## 13. Project Handoff

This repository preserves the source code and examples developed during the Fall 2026 prototype work.

The next contributor should first reproduce the local Flask smoke test, then verify the Windmill mailbox and HPC agent independently before attempting to combine them into a unified workflow.

All Windmill credentials, HPC accounts, administrative permissions, and institutional access must be provisioned separately through approved channels.
