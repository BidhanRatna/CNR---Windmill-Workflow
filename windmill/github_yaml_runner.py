
import io
import os
import re
import shutil
import stat
import subprocess
import tempfile
import time
import zipfile
from pathlib import Path

import requests
import yaml
import wmill


GITHUB_RESOURCE = "u/ratn9421/intricate_github"
TRUSTED_OWNER = "BidhanRatna"
MAX_ARCHIVE_BYTES = 20_000_000
MAX_EXTRACTED_BYTES = 60_000_000
MAX_FILES = 1000


def get_token():
    resource = wmill.get_resource(GITHUB_RESOURCE)

    for key in ("token", "access_token", "github_token", "pat"):
        if resource.get(key):
            return resource[key]

    raise ValueError("GitHub token was not found")


def download_repository(owner, repo, branch, token, destination):
    url = f"https://api.github.com/repos/{owner}/{repo}/zipball/{branch}"

    with requests.get(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json"
        },
        timeout=45,
        stream=True
    ) as response:
        response.raise_for_status()
        archive_bytes = bytearray()

        for chunk in response.iter_content(chunk_size=65536):
            archive_bytes.extend(chunk)
            if len(archive_bytes) > MAX_ARCHIVE_BYTES:
                raise ValueError("Repository archive is too large")

    root = Path(destination).resolve()

    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        members = archive.infolist()

        if len(members) > MAX_FILES:
            raise ValueError("Repository contains too many files")

        if sum(item.file_size for item in members) > MAX_EXTRACTED_BYTES:
            raise ValueError("Repository extraction is too large")

        for item in members:
            parts = Path(item.filename).parts

            if len(parts) < 2:
                continue

            relative = Path(*parts[1:])
            target = (root / relative).resolve()

            if not target.is_relative_to(root):
                raise ValueError("Unsafe repository path")

            file_type = stat.S_IFMT(item.external_attr >> 16)

            if file_type not in (0, stat.S_IFREG, stat.S_IFDIR):
                raise ValueError("Unsupported archive entry")

            if item.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue

            target.parent.mkdir(parents=True, exist_ok=True)

            with archive.open(item) as source, target.open("wb") as output:
                shutil.copyfileobj(source, output)

    return root


def validate_config(config):
    if not isinstance(config, dict) or config.get("version") != 1:
        raise ValueError("Unsupported CNR YAML version")

    job = config.get("job")
    steps = config.get("steps")
    resources = config.get("resources")

    if not isinstance(job, dict) or not isinstance(job.get("name"), str):
        raise ValueError("job.name is required")

    if not isinstance(steps, list) or not steps:
        raise ValueError("steps must be a nonempty list")

    if not isinstance(resources, dict):
        raise ValueError("resources must be an object")

    if type(resources.get("cpus")) is not int or resources["cpus"] != 1:
        raise ValueError("Current test worker allows 1 CPU")

    if type(resources.get("gpus")) is not int or resources["gpus"] != 0:
        raise ValueError("Current test worker does not support GPUs")

    memory = resources.get("memory", "")
    match = re.fullmatch(r"(\d+)(MB|GB)", str(memory))

    if not match:
        raise ValueError("Invalid memory specification")

    memory_mb = int(match.group(1)) * (1024 if match.group(2) == "GB" else 1)

    if memory_mb > 1024 or memory_mb < 1:
        raise ValueError("Test memory request must be 1MB to 1GB")

    duration = resources.get("time")

    if not isinstance(duration, str) or not re.fullmatch(r"\d{2}:\d{2}:\d{2}", duration):
        raise ValueError("Invalid execution time")

    hours, minutes, seconds = map(int, duration.split(":"))

    if minutes > 59 or seconds > 59:
        raise ValueError("Invalid execution time")

    timeout = hours * 3600 + minutes * 60 + seconds

    if timeout < 1 or timeout > 120:
        raise ValueError("Test jobs must finish within 120 seconds")

    for step in steps:
        if not isinstance(step, dict):
            raise ValueError("Each step must be an object")

        command = step.get("command")

        if not isinstance(command, list) or not command:
            raise ValueError("Every step needs a command array")

        if not all(isinstance(arg, str) and arg for arg in command):
            raise ValueError("Command arguments must be nonempty strings")

    outputs = config.get("outputs", {})

    if not isinstance(outputs, dict) or not isinstance(outputs.get("paths", []), list):
        raise ValueError("outputs.paths must be a list")

    return timeout


def collect_outputs(root, paths):
    collected = {}

    for name in paths:
        if not isinstance(name, str):
            raise ValueError("Output path must be a string")

        path = (root / name).resolve()

        if not path.is_relative_to(root):
            raise ValueError("Output path escapes repository")

        if path.is_file() and not path.is_symlink():
            if path.stat().st_size <= 20000:
                try:
                    collected[name] = path.read_text()
                except UnicodeDecodeError:
                    collected[name] = "Binary output"
            else:
                collected[name] = "Output exceeds preview limit"

    return collected


def main(
    repo_owner: str,
    repo_name: str,
    branch: str = "main",
    yaml_path: str = "cnr-job.yaml"
) -> dict:
    if repo_owner != TRUSTED_OWNER:
        raise ValueError("Repository owner is not approved for this prototype")

    if not re.fullmatch(r"[A-Za-z0-9_.-]+", repo_name):
        raise ValueError("Invalid repository name")

    if not re.fullmatch(r"[A-Za-z0-9_./-]+", yaml_path):
        raise ValueError("Invalid YAML path")

    token = get_token()

    with tempfile.TemporaryDirectory(prefix="cnr-") as directory:
        root = download_repository(
            repo_owner, repo_name, branch, token, directory
        )

        config_path = (root / yaml_path).resolve()

        if not config_path.is_relative_to(root) or not config_path.is_file():
            raise ValueError("YAML file not found in repository")

        config = yaml.safe_load(config_path.read_text())
        timeout = validate_config(config)

        environment = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": directory,
            "LANG": "C.UTF-8"
        }

        results = []
        started = time.monotonic()

        for step in config["steps"]:
            command = step["command"]
            remaining = timeout - (time.monotonic() - started)

            if remaining <= 0:
                raise TimeoutError("Workload exceeded its time limit")

            try:
                result = subprocess.run(
                    command,
                    cwd=root,
                    env=environment,
                    capture_output=True,
                    text=True,
                    timeout=remaining
                )
            except subprocess.TimeoutExpired:
                raise TimeoutError("Workload exceeded its time limit")

            record = {
                "name": step.get("name", "Unnamed step"),
                "command": command,
                "exit_code": result.returncode,
                "stdout": result.stdout[-12000:],
                "stderr": result.stderr[-12000:]
            }

            results.append(record)

            if result.returncode != 0:
                raise RuntimeError(
                    f"Step failed: {record['name']}\n"
                    f"Exit code: {result.returncode}\n"
                    f"{record['stderr']}"
                )

        return {
            "executed": True,
            "success": True,
            "repository": f"{repo_owner}/{repo_name}",
            "branch": branch,
            "job_name": config["job"]["name"],
            "steps": results,
            "outputs": collect_outputs(
                root, config.get("outputs", {}).get("paths", [])
            )
        }
