# Windmill–Zaphod HPC Integration Handoff

## Overview

This document describes the CNR proof-of-concept connection between
Windmill and the University of Idaho HPC environment.

The integration uses an HPC-side Python agent that makes outbound HTTPS
requests to Windmill. The Windmill worker does not establish an inbound
SSH connection to the HPC system.

The agent retrieves an approved script name from a Windmill mailbox and
submits the corresponding local Slurm batch script.

## Architecture

Windmill mailbox (job request)
          ^
          | Authenticated outbound HTTPS
          |
Zaphod Python agent
          |
          | sbatch
          v
Slurm scheduler
          |
          v
HPC compute node

## Windmill Configuration

Instance:
https://cnr-juniper.hpc.uidaho.edu

Workspace:
bidhan

Mailbox script:
u/ratn9421/cnr_hpc_mailbox

Mailbox variable:
u/ratn9421/cnr_hpc_mailbox

The script and variable use the same Windmill path but are different
resource types.

The mailbox variable initially contains:

    {"status":"empty"}

The mailbox script supports:

- reset
- enqueue
- claim
- status

Supported script names:

- smoke
- python_version

This is a single-slot demonstration mailbox, not a production job queue.

## Authentication and Secrets

The HPC agent authenticates using a Windmill API token.

The agent reads the token from the WM_TOKEN environment variable.
The actual credential must be provisioned separately through an
authorized Windmill account.

The token is not included in this repository.

Example configuration on an authorized HPC host:

    read -r -s -p "Windmill token: " WM_TOKEN
    echo
    export WM_TOKEN

The example above uses Bash syntax.

The Windmill mailbox variable does not contain the authentication token.
It stores job metadata and status.

Separately, the GitHub YAML runner uses a GitHub credential resource:

    u/ratn9421/intricate_github

That GitHub credential is independent of the Windmill API token.

## HPC Agent

Source:

    hpc/cnr_hpc_agent.py

Batch scripts:

    hpc/jobs/smoke.sh
    hpc/jobs/python_version.sh

The current prototype expects the agent to be installed in:

    ~/cnr-hpc-agent/cnr_hpc_agent.py

With scripts in:

    ~/cnr-hpc-agent/jobs/

The agent:

1. Reads WM_TOKEN.
2. Contacts the Windmill mailbox API.
3. Claims a queued job.
4. Reads script_name.
5. Verifies that the script is allowlisted.
6. Selects the corresponding local batch script.
7. Submits it using sbatch.

Script names are selected by Windmill, not by arbitrary shell commands
provided by the requester.

The agent is manually invoked; it is not installed as a background
service or scheduled daemon.

Do not run persistent agents on shared university login hosts without
HPC administrator approval.

## Manual Reproduction

Prerequisites:

- Authorized access to the HPC environment.
- Windmill access and a valid API token.
- An available Windmill mailbox script and variable.
- Access to sbatch on the authorized HPC host.
- Appropriate network access to the Windmill HTTPS API.

In Windmill:

1. Run u/ratn9421/cnr_hpc_mailbox with action=reset.
2. Run it with action=enqueue and script_name=smoke.
3. Verify that the returned mailbox status is queued.

On the HPC host:

1. Configure WM_TOKEN.
2. Run:

       python3 ~/cnr-hpc-agent/cnr_hpc_agent.py

3. Note the Slurm job ID printed by the agent.
4. Inspect the job using Slurm tools and its output file.

Repeat with script_name=python_version to verify dynamic script
selection without changing the Python agent.

## Verified Results

The following tests previously completed successfully:

- smoke: Slurm job 5313866, output CNR_HPC_SUCCESS
- python_version: Slurm job 5313869,
  output PYTHON_ENVIRONMENT_TEST_SUCCESS

Both jobs ran through the same Python agent using different script names.

## Limitations

- The mailbox supports only one pending job.
- Claims are not atomic across multiple agents.
- There is no durable multi-job queue.
- The agent is invoked manually.
- Only explicitly allowlisted scripts can execute.
- Script files must already exist on the HPC host.
- Slurm completion results are not automatically returned to Windmill.
- The terminal YAML runner and HPC mailbox are separate execution paths.
- Current workspace paths and the HPC agent installation layout are
  specific to this prototype.

## Recommended Next Steps

- Connect CLI YAML submissions to the HPC mailbox.
- Introduce durable, atomic multi-job claiming.
- Add Slurm status and output reporting.
- Improve error recovery and job lifecycle management.
- Make workspace paths and installation settings configurable.
- Obtain institutional approval before deploying a persistent agent.
- Reconfirm that the live Windmill scripts match the repository copies.

## Security

Never commit API tokens, secret-variable values, SSH private keys,
personal credentials, or local HPC authentication files.

Credentials and university infrastructure access must be provisioned
separately through approved institutional channels.
