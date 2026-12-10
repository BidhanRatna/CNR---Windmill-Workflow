import os
import socket
import time


def main() -> dict:
    hosts = [
        host.strip()
        for host in os.environ.get("CNR_HPC_HOSTS", "localhost").split(",")
        if host.strip()
    ]

    results = {}

    for host in hosts:
        result = {
            "dns_resolved": False,
            "ssh_reachable": False
        }

        try:
            result["ip"] = socket.gethostbyname(host)
            result["dns_resolved"] = True

            start = time.monotonic()

            with socket.create_connection((host, 22), timeout=5):
                result["ssh_reachable"] = True

            result["latency_ms"] = round(
                (time.monotonic() - start) * 1000, 2
            )

        except OSError as error:
            result["error"] = str(error)

        results[host] = result

    return {
        "worker": socket.gethostname(),
        "connections": results
    }
