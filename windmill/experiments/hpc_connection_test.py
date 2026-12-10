import os
import socket
import shutil
import subprocess
import time


def main() -> dict:
    host = os.environ.get("CNR_HPC_HOST", "localhost")

    result = {
        "worker_hostname": socket.gethostname(),
        "target_host": host,
        "ssh_available": shutil.which("ssh") is not None,
        "dns_resolved": False,
        "ssh_port_reachable": False
    }

    try:
        result["target_ip"] = socket.gethostbyname(host)
        result["dns_resolved"] = True
    except Exception as error:
        result["dns_error"] = str(error)
        return result

    try:
        start = time.monotonic()

        with socket.create_connection((host, 22), timeout=10):
            result["ssh_port_reachable"] = True

        result["connection_time_ms"] = round(
            (time.monotonic() - start) * 1000, 2
        )

    except Exception as error:
        result["connection_error"] = str(error)

    if result["ssh_available"]:
        process = subprocess.run(
            ["ssh", "-V"],
            capture_output=True,
            text=True
        )

        result["ssh_version"] = process.stderr.strip()

    return result
