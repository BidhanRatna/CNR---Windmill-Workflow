
import json
import os
import subprocess
import urllib.request
from pathlib import Path

BASE_URL = "https://cnr-juniper.hpc.uidaho.edu"
MAILBOX_SCRIPT = "u/ratn9421/cnr_hpc_mailbox"
JOBS_DIR = Path.home() / "cnr-hpc-agent" / "jobs"

ALLOWED_SCRIPTS = {
    "smoke": "smoke.sh",
    "python_version": "python_version.sh"
}


def claim_job():
    token = os.environ["WM_TOKEN"]

    request = urllib.request.Request(
        f"{BASE_URL}/api/w/bidhan/jobs/run_wait_result/p/{MAILBOX_SCRIPT}",
        data=json.dumps({"action": "claim"}).encode(),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        },
        method="POST"
    )

    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def main():
    result = claim_job()

    if not result.get("success"):
        print("No pending job:", result.get("message"))
        return

    job = result["job"]

    if job.get("type") != "slurm_script":
        raise ValueError("Unsupported job type")

    script_name = job.get("script_name")

    if script_name not in ALLOWED_SCRIPTS:
        raise ValueError("Script name not allowed")

    script_path = JOBS_DIR / ALLOWED_SCRIPTS[script_name]

    if not script_path.is_file() or script_path.is_symlink():
        raise FileNotFoundError("Approved script file not found")

    completed = subprocess.run(
        [
            "sbatch",
            "--parsable",
            "--chdir", str(JOBS_DIR),
            "--output", str(JOBS_DIR / "cnr-%j.out"),
            str(script_path)
        ],
        check=True,
        capture_output=True,
        text=True
    )

    print("Windmill job:", job["job_id"])
    print("Selected script:", script_name)
    print("Slurm job submitted:", completed.stdout.strip())


if __name__ == "__main__":
    main()
