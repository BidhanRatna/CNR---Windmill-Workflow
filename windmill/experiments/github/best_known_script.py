import wmill
import requests

def main(repo_owner: str = "windmill-labs", repo_name: str = "windmill") -> dict:
    # 1. Fetch the saved resource securely using the Windmill SDK
    github_resource = wmill.get_resource("u/ratn9421/imaginative_github")

    # 2. Extract the actual token string from that resource
    token = github_resource.get("token")

    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github.v3+json"
    }

    # 3. Call the GitHub API to get recent commits
    url = f"https://api.github.com/repos/{repo_owner}/{repo_name}/commits"
    response = requests.get(url, headers=headers)

    if response.status_code == 200:
        commits = response.json()
        # Parse out just the top 3 most recent commits
        recent_commits = [{"message": c["commit"]["message"], "author": c["commit"]["author"]["name"]} for c in commits[:3]]
        return {"status": "success", "recent_commits": recent_commits}
    else:
        return {"status": "failed", "error": response.text}
