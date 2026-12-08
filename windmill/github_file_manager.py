import base64
import requests
import wmill

GITHUB_RESOURCE = "u/ratn9421/intricate_github"
API = "https://api.github.com"

def get_token():
    resource = wmill.get_resource(GITHUB_RESOURCE)
    token = resource.get("token")
    if not token:
        raise Exception("GitHub token missing")
    return token.strip()

def headers():
    return {
        "Authorization": f"Bearer {get_token()}",
        "Accept": "application/vnd.github+json"
    }

def request(method, url, **kwargs):
    response = requests.request(
        method,
        url,
        headers=headers(),
        timeout=30,
        **kwargs
    )

    try:
        data = response.json()
    except Exception:
        data = response.text

    return response.status_code, data

def read_file(owner, repo, path, branch):
    code, data = request(
        "GET",
        f"{API}/repos/{owner}/{repo}/contents/{path}",
        params={"ref": branch}
    )

    if code != 200:
        return {
            "status": "failed",
            "operation": "read",
            "status_code": code,
            "error": data
        }

    content = base64.b64decode(
        data["content"].replace("\n", "")
    ).decode("utf-8")

    return {
        "status": "success",
        "operation": "read",
        "repository": f"{owner}/{repo}",
        "file_path": path,
        "branch": branch,
        "sha": data["sha"],
        "content": content,
        "github_url": data.get("html_url")
    }

def create_file(owner, repo, path, content, message, branch):
    encoded = base64.b64encode(content.encode()).decode()

    code, data = request(
        "PUT",
        f"{API}/repos/{owner}/{repo}/contents/{path}",
        json={
            "message": message,
            "content": encoded,
            "branch": branch
        }
    )

    if code not in (200, 201):
        return {
            "status": "failed",
            "operation": "create",
            "status_code": code,
            "error": data
        }

    return {
        "status": "success",
        "operation": "create",
        "repository": f"{owner}/{repo}",
        "file_path": path,
        "branch": branch,
        "commit_sha": data["commit"]["sha"],
        "commit_url": data["commit"].get("html_url")
    }

def update_file(owner, repo, path, content, message, branch):
    current = read_file(owner, repo, path, branch)

    if current["status"] != "success":
        return {
            "status": "failed",
            "operation": "update",
            "error": "Could not retrieve current file",
            "details": current
        }

    encoded = base64.b64encode(content.encode()).decode()

    code, data = request(
        "PUT",
        f"{API}/repos/{owner}/{repo}/contents/{path}",
        json={
            "message": message,
            "content": encoded,
            "sha": current["sha"],
            "branch": branch
        }
    )

    if code not in (200, 201):
        return {
            "status": "failed",
            "operation": "update",
            "status_code": code,
            "error": data
        }

    return {
        "status": "success",
        "operation": "update",
        "repository": f"{owner}/{repo}",
        "file_path": path,
        "branch": branch,
        "commit_sha": data["commit"]["sha"],
        "commit_url": data["commit"].get("html_url")
    }

def append_file(owner, repo, path, content, message, branch):
    current = read_file(owner, repo, path, branch)

    if current["status"] != "success":
        return current

    new_content = current["content"].rstrip() + "\n\n" + content.strip() + "\n"

    return update_file(
        owner,
        repo,
        path,
        new_content,
        message,
        branch
    )

def delete_file(owner, repo, path, message, branch):
    current = read_file(owner, repo, path, branch)

    if current["status"] != "success":
        return current

    code, data = request(
        "DELETE",
        f"{API}/repos/{owner}/{repo}/contents/{path}",
        json={
            "message": message,
            "sha": current["sha"],
            "branch": branch
        }
    )

    if code not in (200, 204):
        return {
            "status": "failed",
            "operation": "delete",
            "status_code": code,
            "error": data
        }

    return {
        "status": "success",
        "operation": "delete",
        "repository": f"{owner}/{repo}",
        "file_path": path,
        "branch": branch
    }

def repo_info(owner, repo):
    code, data = request(
        "GET",
        f"{API}/repos/{owner}/{repo}"
    )

    if code != 200:
        return {
            "status": "failed",
            "operation": "repo_info",
            "status_code": code,
            "error": data
        }

    return {
        "status": "success",
        "operation": "repo_info",
        "repository": data["full_name"],
        "default_branch": data["default_branch"],
        "private": data["private"],
        "open_issues": data["open_issues_count"],
        "github_url": data["html_url"]
    }

def list_branches(owner, repo):
    code, data = request(
        "GET",
        f"{API}/repos/{owner}/{repo}/branches"
    )

    if code != 200:
        return {
            "status": "failed",
            "operation": "list_branches",
            "status_code": code,
            "error": data
        }

    return {
        "status": "success",
        "operation": "list_branches",
        "branches": [
            {
                "name": branch["name"],
                "sha": branch["commit"]["sha"]
            }
            for branch in data
        ]
    }

def create_branch(owner, repo, branch, source_branch):
    code, source = request(
        "GET",
        f"{API}/repos/{owner}/{repo}/git/ref/heads/{source_branch}"
    )

    if code != 200:
        return {
            "status": "failed",
            "operation": "create_branch",
            "status_code": code,
            "error": source
        }

    sha = source["object"]["sha"]

    code, data = request(
        "POST",
        f"{API}/repos/{owner}/{repo}/git/refs",
        json={
            "ref": f"refs/heads/{branch}",
            "sha": sha
        }
    )

    if code != 201:
        return {
            "status": "failed",
            "operation": "create_branch",
            "status_code": code,
            "error": data
        }

    return {
        "status": "success",
        "operation": "create_branch",
        "branch": branch,
        "source_branch": source_branch,
        "sha": sha
    }

def delete_branch(owner, repo, branch):
    code, data = request(
        "DELETE",
        f"{API}/repos/{owner}/{repo}/git/refs/heads/{branch}"
    )

    if code != 204:
        return {
            "status": "failed",
            "operation": "delete_branch",
            "status_code": code,
            "error": data
        }

    return {
        "status": "success",
        "operation": "delete_branch",
        "branch": branch
    }

def create_issue(owner, repo, title, body):
    code, data = request(
        "POST",
        f"{API}/repos/{owner}/{repo}/issues",
        json={
            "title": title,
            "body": body
        }
    )

    if code != 201:
        return {
            "status": "failed",
            "operation": "create_issue",
            "status_code": code,
            "error": data
        }

    return {
        "status": "success",
        "operation": "create_issue",
        "issue_number": data["number"],
        "title": data["title"],
        "github_url": data["html_url"]
    }

def comment_issue(owner, repo, issue_number, body):
    code, data = request(
        "POST",
        f"{API}/repos/{owner}/{repo}/issues/{issue_number}/comments",
        json={
            "body": body
        }
    )

    if code != 201:
        return {
            "status": "failed",
            "operation": "comment_issue",
            "status_code": code,
            "error": data
        }

    return {
        "status": "success",
        "operation": "comment_issue",
        "issue_number": issue_number,
        "github_url": data["html_url"]
    }

def close_issue(owner, repo, issue_number):
    code, data = request(
        "PATCH",
        f"{API}/repos/{owner}/{repo}/issues/{issue_number}",
        json={
            "state": "closed"
        }
    )

    if code != 200:
        return {
            "status": "failed",
            "operation": "close_issue",
            "status_code": code,
            "error": data
        }

    return {
        "status": "success",
        "operation": "close_issue",
        "issue_number": issue_number,
        "state": data["state"]
    }

def create_pr(owner, repo, title, body, head, base):
    code, data = request(
        "POST",
        f"{API}/repos/{owner}/{repo}/pulls",
        json={
            "title": title,
            "body": body,
            "head": head,
            "base": base
        }
    )

    if code != 201:
        return {
            "status": "failed",
            "operation": "create_pr",
            "status_code": code,
            "error": data
        }

    return {
        "status": "success",
        "operation": "create_pr",
        "pull_number": data["number"],
        "title": data["title"],
        "github_url": data["html_url"]
    }

def merge_pr(owner, repo, pull_number, message):
    code, data = request(
        "PUT",
        f"{API}/repos/{owner}/{repo}/pulls/{pull_number}/merge",
        json={
            "commit_message": message
        }
    )

    if code != 200:
        return {
            "status": "failed",
            "operation": "merge_pr",
            "status_code": code,
            "error": data
        }

    return {
        "status": "success" if data.get("merged") else "failed",
        "operation": "merge_pr",
        "pull_number": pull_number,
        "merged": data.get("merged"),
        "message": data.get("message"),
        "sha": data.get("sha")
    }

def main(
    action: str,
    repo_owner: str = "BidhanRatna",
    repo_name: str = "updated-portfolio",
    file_path: str = "",
    branch: str = "main",
    source_branch: str = "main",
    content: str = "",
    commit_message: str = "Update through CNR Compute",
    title: str = "",
    body: str = "",
    issue_number: int = 0,
    pull_number: int = 0,
    head: str = "",
    base: str = "main"
) -> dict:

    action = action.strip().lower()

    if action == "read":
        return read_file(repo_owner, repo_name, file_path, branch)

    if action == "create":
        return create_file(
            repo_owner,
            repo_name,
            file_path,
            content,
            commit_message,
            branch
        )

    if action == "update":
        return update_file(
            repo_owner,
            repo_name,
            file_path,
            content,
            commit_message,
            branch
        )

    if action == "append":
        return append_file(
            repo_owner,
            repo_name,
            file_path,
            content,
            commit_message,
            branch
        )

    if action == "delete":
        return delete_file(
            repo_owner,
            repo_name,
            file_path,
            commit_message,
            branch
        )

    if action == "repo_info":
        return repo_info(repo_owner, repo_name)

    if action == "list_branches":
        return list_branches(repo_owner, repo_name)

    if action == "create_branch":
        return create_branch(
            repo_owner,
            repo_name,
            branch,
            source_branch
        )

    if action == "delete_branch":
        return delete_branch(
            repo_owner,
            repo_name,
            branch
        )

    if action == "create_issue":
        return create_issue(
            repo_owner,
            repo_name,
            title,
            body
        )

    if action == "comment_issue":
        return comment_issue(
            repo_owner,
            repo_name,
            issue_number,
            body
        )

    if action == "close_issue":
        return close_issue(
            repo_owner,
            repo_name,
            issue_number
        )

    if action == "create_pr":
        return create_pr(
            repo_owner,
            repo_name,
            title,
            body,
            head,
            base
        )

    if action == "merge_pr":
        return merge_pr(
            repo_owner,
            repo_name,
            pull_number,
            commit_message
        )

    return {
        "status": "failed",
        "error": f"Unknown action: {action}"
    }
