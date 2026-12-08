
import json
import wmill

MAILBOX = "u/ratn9421/cnr_hpc_mailbox"
ALLOWED_SCRIPTS = ("smoke", "python_version")


def main(action: str, script_name: str = "smoke"):
    if action not in ("enqueue", "claim", "status", "reset"):
        raise ValueError("Unsupported action")

    current = json.loads(wmill.get_variable(MAILBOX))

    if action == "status":
        return current

    if action == "reset":
        wmill.set_variable(MAILBOX, json.dumps({"status": "empty"}))
        return {"success": True, "message": "Mailbox reset"}

    if action == "enqueue":
        if script_name not in ALLOWED_SCRIPTS:
            raise ValueError("Unsupported script name")

        if current.get("status") != "empty":
            return {"success": False, "message": "Mailbox already occupied"}

        job = {
            "job_id": "cnr-demo-" + script_name,
            "status": "queued",
            "type": "slurm_script",
            "script_name": script_name
        }

        wmill.set_variable(MAILBOX, json.dumps(job))
        return {"success": True, "job": job}

    if current.get("status") != "queued":
        return {"success": False, "message": "No pending job"}

    current["status"] = "claimed"
    wmill.set_variable(MAILBOX, json.dumps(current))

    return {"success": True, "job": current}
