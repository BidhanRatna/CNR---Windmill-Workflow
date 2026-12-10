def main(logs: list) -> dict:
    failed_attempts = {}
    flagged_ips = []

    for entry in logs:
        if entry.get("status") == "failed":
            ip = entry.get("ip")
            failed_attempts[ip] = failed_attempts.get(ip, 0) + 1

    for ip, count in failed_attempts.items():
        if count > 1:
            flagged_ips.append({"ip": ip, "failures": count})

    return {
        "pipeline_status": "analyzed",
        "total_flagged": len(flagged_ips),
        "threat_details": flagged_ips
    }
