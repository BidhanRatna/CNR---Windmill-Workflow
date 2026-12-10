import random

def main(num_events: int = 15) -> dict:
    ips = ["192.168.1.10", "10.0.0.42", "172.16.0.5", "192.168.1.200"]

    generated_logs = []

    for _ in range(num_events):
        log = {
            "ip": random.choice(ips),
            "status": random.choices(["success", "failed"], weights=[0.6, 0.4])[0]
        }
        generated_logs.append(log)

    return {
        "pipeline_status": "ingested",
        "total_events": num_events,
        "logs": generated_logs
    }
