import argparse
import json
import os
import sys
import webbrowser
from pathlib import Path

import requests


CNR_URL = os.environ.get(
    "CNR_API_URL",
    "http://127.0.0.1:8000"
).rstrip("/")

GITHUB_SCRIPT = "u/ratn9421/github_file_manager"
REPO_RUNNER_SCRIPT = "u/ratn9421/github_yaml_runner"

DEFAULT_REPO_OWNER = "BidhanRatna"
DEFAULT_REPO_NAME = "updated-portfolio"
DEFAULT_BRANCH = "main"


def api_request(method, path, **kwargs):
    url = f"{CNR_URL}{path}"

    try:
        response = requests.request(
            method,
            url,
            timeout=60,
            **kwargs
        )
    except requests.RequestException as exc:
        print()
        print("Unable to reach CNR Compute:")
        print(exc)
        sys.exit(1)

    try:
        data = response.json()
    except ValueError:
        data = response.text

    if not response.ok:
        print()
        print("Request failed:")

        if isinstance(data, dict):
            print(json.dumps(data, indent=2))
        else:
            print(data)

        sys.exit(1)

    return data


def print_json(data):
    print(json.dumps(data, indent=2))


def extract_job_id(data):
    if not isinstance(data, dict):
        return None

    for key in [
        "job_id",
        "id",
        "uuid",
        "jobId"
    ]:
        if data.get(key):
            return str(data[key])

    return None


def show_submission(data, script_path=None):
    job_id = extract_job_id(data)

    print()
    print("CNR Compute")
    print("=" * 60)

    if job_id:
        print("Job submitted successfully")
        print()

        if script_path:
            print(f"Script:    {script_path}")

        print(f"Job ID:    {job_id}")
        print("Status:    submitted")
        print()
        print("Dashboard:")
        print(f"{CNR_URL}/runs/{job_id}")
    else:
        print_json(data)


def submit_job(script_path, arguments):
    result = api_request(
        "POST",
        "/api/jobs",
        json={
            "script_path": script_path,
            "arguments": arguments
        }
    )

    show_submission(
        result,
        script_path
    )

    return result


def command_run(args):
    try:
        arguments = json.loads(
            args.args
        )
    except json.JSONDecodeError as exc:
        print(
            f"Invalid JSON passed to --args: {exc}"
        )
        sys.exit(1)

    submit_job(
        args.script,
        arguments
    )



def command_repo_run(args):
    import subprocess
    from urllib.parse import urlparse

    repository = args.repository.strip()

    if repository in [".", "./"] or Path(repository).is_dir():
        local_path = Path(repository).resolve()

        if not (local_path / "cnr-job.yaml").is_file():
            print(f"No cnr-job.yaml found in {local_path}")
            sys.exit(1)

        try:
            remote = subprocess.check_output(
                ["git", "-C", str(local_path), "remote", "get-url", "origin"],
                text=True
            ).strip()
        except subprocess.CalledProcessError:
            print("Cannot find the GitHub origin for this repository.")
            sys.exit(1)

        if remote.startswith("git@github.com:"):
            repository = remote.split("git@github.com:", 1)[1]
        elif remote.startswith("ssh://git@github.com/"):
            repository = remote.split("ssh://git@github.com/", 1)[1]
        else:
            parsed = urlparse(remote)
            if parsed.hostname != "github.com":
                print("Only GitHub repositories are supported currently.")
                sys.exit(1)
            repository = parsed.path.lstrip("/")
    else:
        if repository.startswith(("https://github.com/", "http://github.com/")):
            repository = urlparse(repository).path.lstrip("/")

    repository = repository.strip("/")

    if repository.endswith(".git"):
        repository = repository[:-4]

    parts = repository.split("/")

    if len(parts) != 2 or not all(parts):
        print("Repository must be a local Git clone or owner/repository.")
        sys.exit(1)

    repo_owner, repo_name = parts

    arguments = {
        "repo_owner": repo_owner,
        "repo_name": repo_name,
        "branch": args.branch,
        "yaml_path": args.yaml
    }

    print()
    print("CNR Repository Job")
    print("=" * 60)
    print(f"Repository: {repo_owner}/{repo_name}")
    print(f"Branch:     {args.branch}")
    print(f"Job file:   {args.yaml}")
    print()

    submit_job(REPO_RUNNER_SCRIPT, arguments)



def get_job(job_id):
    return api_request(
        "GET",
        f"/api/jobs/{job_id}"
    )


def command_status(args):
    data = get_job(
        args.job_id
    )

    if not isinstance(
        data,
        dict
    ):
        print_json(data)
        return

    status = (
        data.get("status")
        or data.get("job_status")
        or data.get("state")
    )

    if status:
        print(status)
    else:
        print_json(data)


def command_result(args):
    data = get_job(
        args.job_id
    )

    if isinstance(
        data,
        dict
    ):
        if "result" in data:
            print_json(
                data["result"]
            )
            return

        if (
            "job" in data
            and isinstance(
                data["job"],
                dict
            )
        ):
            if (
                "result"
                in data["job"]
            ):
                print_json(
                    data["job"]["result"]
                )
                return

    print_json(data)


def command_logs(args):
    try:
        data = api_request(
            "GET",
            f"/api/jobs/{args.job_id}/logs"
        )

        if isinstance(
            data,
            dict
        ):
            if "logs" in data:
                print(
                    data["logs"]
                )
            else:
                print_json(data)
        else:
            print(data)

    except SystemExit:
        data = get_job(
            args.job_id
        )

        if isinstance(
            data,
            dict
        ):
            logs = (
                data.get("logs")
                or data.get("log")
                or (
                    data.get(
                        "job",
                        {}
                    ).get("logs")
                    if isinstance(
                        data.get("job"),
                        dict
                    )
                    else None
                )
            )

            if logs is not None:
                print(logs)
                return

        print_json(data)


def command_runs(args):
    possible_paths = [
        "/api/runs",
        "/api/jobs"
    ]

    for path in possible_paths:
        try:
            data = api_request(
                "GET",
                path
            )

            print_json(data)
            return

        except SystemExit:
            continue

    print(
        "Unable to retrieve runs."
    )

    sys.exit(1)


def command_open(args):
    url = (
        f"{CNR_URL}/runs/"
        f"{args.job_id}"
    )

    print(url)

    webbrowser.open(url)


def github_base(args):
    return {
        "repo_owner":
        args.repo_owner,
        "repo_name":
        args.repo_name
    }


def github_submit(payload):
    return submit_job(
        GITHUB_SCRIPT,
        payload
    )


def github_info(args):
    payload = github_base(args)

    payload.update({
        "action":
        "repo_info"
    })

    github_submit(payload)


def github_read(args):
    payload = github_base(args)

    payload.update({
        "action":
        "read",
        "file_path":
        args.file_path,
        "branch":
        args.branch
    })

    github_submit(payload)


def github_create(args):
    payload = github_base(args)

    if args.from_file:
        local_path = Path(
            args.from_file
        )

        if not local_path.exists():
            print(
                f"Local file not found: "
                f"{local_path}"
            )
            sys.exit(1)

        content = local_path.read_text(
            encoding="utf-8"
        )
    else:
        content = args.content

    payload.update({
        "action":
        "create",
        "file_path":
        args.file_path,
        "branch":
        args.branch,
        "content":
        content,
        "commit_message":
        args.message
    })

    github_submit(payload)


def github_update(args):
    payload = github_base(args)

    if args.from_file:
        local_path = Path(
            args.from_file
        )

        if not local_path.exists():
            print(
                f"Local file not found: "
                f"{local_path}"
            )
            sys.exit(1)

        content = local_path.read_text(
            encoding="utf-8"
        )
    else:
        content = args.content

    payload.update({
        "action":
        "update",
        "file_path":
        args.file_path,
        "branch":
        args.branch,
        "content":
        content,
        "commit_message":
        args.message
    })

    github_submit(payload)


def github_append(args):
    payload = github_base(args)

    payload.update({
        "action":
        "append",
        "file_path":
        args.file_path,
        "branch":
        args.branch,
        "content":
        args.content,
        "commit_message":
        args.message
    })

    github_submit(payload)


def github_delete(args):
    payload = github_base(args)

    payload.update({
        "action":
        "delete",
        "file_path":
        args.file_path,
        "branch":
        args.branch,
        "commit_message":
        args.message
    })

    github_submit(payload)


def github_push(args):
    local_path = Path(
        args.local_file
    )

    if not local_path.exists():
        print(
            f"Local file not found: "
            f"{local_path}"
        )
        sys.exit(1)

    if not local_path.is_file():
        print(
            f"Not a file: "
            f"{local_path}"
        )
        sys.exit(1)

    content = local_path.read_text(
        encoding="utf-8"
    )

    if args.remote_path:
        remote_path = (
            args.remote_path
        )
    else:
        remote_path = str(
            local_path
        )

        if local_path.is_absolute():
            remote_path = (
                local_path.name
            )

    payload = github_base(args)

    payload.update({
        "action":
        "update",
        "file_path":
        remote_path,
        "branch":
        args.branch,
        "content":
        content,
        "commit_message":
        args.message
    })

    print()
    print(
        f"Local file:   "
        f"{local_path}"
    )
    print(
        f"GitHub path:  "
        f"{remote_path}"
    )
    print(
        f"Branch:       "
        f"{args.branch}"
    )
    print()

    github_submit(payload)


def github_create_from_local(args):
    local_path = Path(
        args.local_file
    )

    if not local_path.exists():
        print(
            f"Local file not found: "
            f"{local_path}"
        )
        sys.exit(1)

    content = local_path.read_text(
        encoding="utf-8"
    )

    remote_path = (
        args.remote_path
        or local_path.name
    )

    payload = github_base(args)

    payload.update({
        "action":
        "create",
        "file_path":
        remote_path,
        "branch":
        args.branch,
        "content":
        content,
        "commit_message":
        args.message
    })

    github_submit(payload)


def github_branches(args):
    payload = github_base(args)

    payload.update({
        "action":
        "list_branches"
    })

    github_submit(payload)


def github_branch_create(args):
    payload = github_base(args)

    payload.update({
        "action":
        "create_branch",
        "branch":
        args.branch,
        "source_branch":
        args.source
    })

    github_submit(payload)


def github_branch_delete(args):
    payload = github_base(args)

    payload.update({
        "action":
        "delete_branch",
        "branch":
        args.branch
    })

    github_submit(payload)


def github_issue_create(args):
    payload = github_base(args)

    payload.update({
        "action":
        "create_issue",
        "title":
        args.title,
        "body":
        args.body
    })

    github_submit(payload)


def github_issue_comment(args):
    payload = github_base(args)

    payload.update({
        "action":
        "comment_issue",
        "issue_number":
        args.issue_number,
        "body":
        args.body
    })

    github_submit(payload)


def github_issue_close(args):
    payload = github_base(args)

    payload.update({
        "action":
        "close_issue",
        "issue_number":
        args.issue_number
    })

    github_submit(payload)


def github_pr_create(args):
    payload = github_base(args)

    payload.update({
        "action":
        "create_pr",
        "title":
        args.title,
        "body":
        args.body,
        "head":
        args.head,
        "base":
        args.base
    })

    github_submit(payload)


def github_pr_merge(args):
    payload = github_base(args)

    payload.update({
        "action":
        "merge_pr",
        "pull_number":
        args.pull_number,
        "commit_message":
        args.message
    })

    github_submit(payload)


def add_repo_arguments(parser):
    parser.add_argument(
        "--repo-owner",
        default=DEFAULT_REPO_OWNER
    )

    parser.add_argument(
        "--repo-name",
        default=DEFAULT_REPO_NAME
    )


def build_parser():
    parser = argparse.ArgumentParser(
        prog="cnr.py",
        description=(
            "CNR Compute terminal client"
        )
    )

    subparsers = parser.add_subparsers(
        dest="command",
        required=True
    )

    run_parser = (
        subparsers.add_parser(
            "run",
            help=(
                "Run a Windmill script"
            )
        )
    )

    run_parser.add_argument(
        "script"
    )

    run_parser.add_argument(
        "--args",
        default="{}"
    )

    run_parser.set_defaults(
        func=command_run
    )

    repo_parser = (
        subparsers.add_parser(
            "repo",
            help=(
                "Run repository-defined "
                "workloads"
            )
        )
    )

    repo_subparsers = (
        repo_parser.add_subparsers(
            dest="repo_command",
            required=True
        )
    )

    repo_run_parser = (
        repo_subparsers.add_parser(
            "run",
            help=(
                "Run a repository using "
                "its YAML job definition"
            )
        )
    )

    repo_run_parser.add_argument(
        "repository"
    )

    repo_run_parser.add_argument(
        "--branch",
        default=DEFAULT_BRANCH
    )

    repo_run_parser.add_argument(
        "--yaml",
        default="cnr-job.yaml"
    )

    repo_run_parser.set_defaults(
        func=command_repo_run
    )

    status_parser = (
        subparsers.add_parser(
            "status",
            help=(
                "Get Windmill job status"
            )
        )
    )

    status_parser.add_argument(
        "job_id"
    )

    status_parser.set_defaults(
        func=command_status
    )

    result_parser = (
        subparsers.add_parser(
            "result",
            help=(
                "Get Windmill job result"
            )
        )
    )

    result_parser.add_argument(
        "job_id"
    )

    result_parser.set_defaults(
        func=command_result
    )

    logs_parser = (
        subparsers.add_parser(
            "logs",
            help=(
                "Get Windmill job logs"
            )
        )
    )

    logs_parser.add_argument(
        "job_id"
    )

    logs_parser.set_defaults(
        func=command_logs
    )

    runs_parser = (
        subparsers.add_parser(
            "runs",
            help=(
                "List CNR runs"
            )
        )
    )

    runs_parser.set_defaults(
        func=command_runs
    )

    open_parser = (
        subparsers.add_parser(
            "open",
            help=(
                "Open a run in the "
                "CNR dashboard"
            )
        )
    )

    open_parser.add_argument(
        "job_id"
    )

    open_parser.set_defaults(
        func=command_open
    )

    github_parser = (
        subparsers.add_parser(
            "github",
            help=(
                "GitHub operations "
                "through Windmill"
            )
        )
    )

    github_subparsers = (
        github_parser.add_subparsers(
            dest="github_command",
            required=True
        )
    )

    info_parser = (
        github_subparsers.add_parser(
            "info",
            help=(
                "Show repository "
                "information"
            )
        )
    )

    add_repo_arguments(
        info_parser
    )

    info_parser.set_defaults(
        func=github_info
    )

    read_parser = (
        github_subparsers.add_parser(
            "read",
            help=(
                "Read a GitHub file"
            )
        )
    )

    read_parser.add_argument(
        "file_path"
    )

    read_parser.add_argument(
        "--branch",
        default=DEFAULT_BRANCH
    )

    add_repo_arguments(
        read_parser
    )

    read_parser.set_defaults(
        func=github_read
    )

    create_parser = (
        github_subparsers.add_parser(
            "create",
            help=(
                "Create a GitHub file"
            )
        )
    )

    create_parser.add_argument(
        "file_path"
    )

    create_content = (
        create_parser
        .add_mutually_exclusive_group(
            required=True
        )
    )

    create_content.add_argument(
        "--content"
    )

    create_content.add_argument(
        "--from-file"
    )

    create_parser.add_argument(
        "--message",
        default=(
            "Create file through "
            "CNR Compute"
        )
    )

    create_parser.add_argument(
        "--branch",
        default=DEFAULT_BRANCH
    )

    add_repo_arguments(
        create_parser
    )

    create_parser.set_defaults(
        func=github_create
    )

    update_parser = (
        github_subparsers.add_parser(
            "update",
            help=(
                "Replace an existing "
                "GitHub file"
            )
        )
    )

    update_parser.add_argument(
        "file_path"
    )

    update_content = (
        update_parser
        .add_mutually_exclusive_group(
            required=True
        )
    )

    update_content.add_argument(
        "--content"
    )

    update_content.add_argument(
        "--from-file"
    )

    update_parser.add_argument(
        "--message",
        default=(
            "Update file through "
            "CNR Compute"
        )
    )

    update_parser.add_argument(
        "--branch",
        default=DEFAULT_BRANCH
    )

    add_repo_arguments(
        update_parser
    )

    update_parser.set_defaults(
        func=github_update
    )

    append_parser = (
        github_subparsers.add_parser(
            "append",
            help=(
                "Append content to an "
                "existing GitHub file"
            )
        )
    )

    append_parser.add_argument(
        "file_path"
    )

    append_parser.add_argument(
        "--content",
        required=True
    )

    append_parser.add_argument(
        "--message",
        default=(
            "Append file through "
            "CNR Compute"
        )
    )

    append_parser.add_argument(
        "--branch",
        default=DEFAULT_BRANCH
    )

    add_repo_arguments(
        append_parser
    )

    append_parser.set_defaults(
        func=github_append
    )

    delete_parser = (
        github_subparsers.add_parser(
            "delete",
            help=(
                "Delete a GitHub file"
            )
        )
    )

    delete_parser.add_argument(
        "file_path"
    )

    delete_parser.add_argument(
        "--message",
        default=(
            "Delete file through "
            "CNR Compute"
        )
    )

    delete_parser.add_argument(
        "--branch",
        default=DEFAULT_BRANCH
    )

    add_repo_arguments(
        delete_parser
    )

    delete_parser.set_defaults(
        func=github_delete
    )

    push_parser = (
        github_subparsers.add_parser(
            "push",
            help=(
                "Push an existing local "
                "file through Windmill"
            )
        )
    )

    push_parser.add_argument(
        "local_file"
    )

    push_parser.add_argument(
        "--remote-path"
    )

    push_parser.add_argument(
        "--message",
        default=(
            "Push local file through "
            "CNR Compute"
        )
    )

    push_parser.add_argument(
        "--branch",
        default=DEFAULT_BRANCH
    )

    add_repo_arguments(
        push_parser
    )

    push_parser.set_defaults(
        func=github_push
    )

    create_local_parser = (
        github_subparsers.add_parser(
            "create-local",
            help=(
                "Create a new GitHub "
                "file using a local file"
            )
        )
    )

    create_local_parser.add_argument(
        "local_file"
    )

    create_local_parser.add_argument(
        "--remote-path"
    )

    create_local_parser.add_argument(
        "--message",
        default=(
            "Create local file through "
            "CNR Compute"
        )
    )

    create_local_parser.add_argument(
        "--branch",
        default=DEFAULT_BRANCH
    )

    add_repo_arguments(
        create_local_parser
    )

    create_local_parser.set_defaults(
        func=github_create_from_local
    )

    branches_parser = (
        github_subparsers.add_parser(
            "branches",
            help=(
                "List GitHub branches"
            )
        )
    )

    add_repo_arguments(
        branches_parser
    )

    branches_parser.set_defaults(
        func=github_branches
    )

    branch_create_parser = (
        github_subparsers.add_parser(
            "branch-create",
            help=(
                "Create a GitHub branch"
            )
        )
    )

    branch_create_parser.add_argument(
        "branch"
    )

    branch_create_parser.add_argument(
        "--source",
        default=DEFAULT_BRANCH
    )

    add_repo_arguments(
        branch_create_parser
    )

    branch_create_parser.set_defaults(
        func=github_branch_create
    )

    branch_delete_parser = (
        github_subparsers.add_parser(
            "branch-delete",
            help=(
                "Delete a GitHub branch"
            )
        )
    )

    branch_delete_parser.add_argument(
        "branch"
    )

    add_repo_arguments(
        branch_delete_parser
    )

    branch_delete_parser.set_defaults(
        func=github_branch_delete
    )

    issue_create_parser = (
        github_subparsers.add_parser(
            "issue-create",
            help=(
                "Create a GitHub issue"
            )
        )
    )

    issue_create_parser.add_argument(
        "--title",
        required=True
    )

    issue_create_parser.add_argument(
        "--body",
        default=""
    )

    add_repo_arguments(
        issue_create_parser
    )

    issue_create_parser.set_defaults(
        func=github_issue_create
    )

    issue_comment_parser = (
        github_subparsers.add_parser(
            "issue-comment",
            help=(
                "Comment on a GitHub issue"
            )
        )
    )

    issue_comment_parser.add_argument(
        "issue_number",
        type=int
    )

    issue_comment_parser.add_argument(
        "--body",
        required=True
    )

    add_repo_arguments(
        issue_comment_parser
    )

    issue_comment_parser.set_defaults(
        func=github_issue_comment
    )

    issue_close_parser = (
        github_subparsers.add_parser(
            "issue-close",
            help=(
                "Close a GitHub issue"
            )
        )
    )

    issue_close_parser.add_argument(
        "issue_number",
        type=int
    )

    add_repo_arguments(
        issue_close_parser
    )

    issue_close_parser.set_defaults(
        func=github_issue_close
    )

    pr_create_parser = (
        github_subparsers.add_parser(
            "pr-create",
            help=(
                "Create a GitHub pull "
                "request"
            )
        )
    )

    pr_create_parser.add_argument(
        "head"
    )

    pr_create_parser.add_argument(
        "--base",
        default=DEFAULT_BRANCH
    )

    pr_create_parser.add_argument(
        "--title",
        required=True
    )

    pr_create_parser.add_argument(
        "--body",
        default=""
    )

    add_repo_arguments(
        pr_create_parser
    )

    pr_create_parser.set_defaults(
        func=github_pr_create
    )

    pr_merge_parser = (
        github_subparsers.add_parser(
            "pr-merge",
            help=(
                "Merge a GitHub pull "
                "request"
            )
        )
    )

    pr_merge_parser.add_argument(
        "pull_number",
        type=int
    )

    pr_merge_parser.add_argument(
        "--message",
        default=(
            "Merge through CNR Compute"
        )
    )

    add_repo_arguments(
        pr_merge_parser
    )

    pr_merge_parser.set_defaults(
        func=github_pr_merge
    )

    return parser


def main():
    parser = build_parser()

    args = parser.parse_args()

    args.func(args)


if __name__ == "__main__":
    main()
