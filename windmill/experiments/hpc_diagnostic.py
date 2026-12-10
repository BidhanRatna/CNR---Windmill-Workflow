
import os
import shutil
import socket
import subprocess


def check_command(name):
    path = shutil.which(name)

    if not path:
        return {"available": False}

    try:
        result = subprocess.run(
            [name, "--version"],
            capture_output=True,
            text=True,
            timeout=10
        )

        return {
            "available": True,
            "path": path,
            "exit_code": result.returncode,
            "output": (result.stdout or result.stderr)[:500]
        }
    except Exception as error:
        return {
            "available": True,
            "path": path,
            "error": str(error)
        }


def main() -> dict:
    return {
        "worker_hostname": socket.gethostname(),
        "user": os.environ.get("USER", "unknown"),
        "scheduler_tools": {
            name: check_command(name)
            for name in ["sbatch", "squeue", "sacct", "sinfo"]
        },
        "ssh_client_available": shutil.which("ssh") is not None,
        "git_available": shutil.which("git") is not None,
        "python_available": shutil.which("python3") is not None
    }
