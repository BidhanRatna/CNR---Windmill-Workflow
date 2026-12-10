import wmill
import requests


def main(
    repo_owner: str = "BidhanRatna",
    repo_name: str = "greencorp"
) -> dict:

    github_resource = wmill.get_resource(
        "u/ratn9421/intricate_github"
    )

    token = github_resource.get("token")

    if not token:
        return {
            "status": "failed",
            "message": "GitHub token is missing."
        }

    headers = {
        "Authorization": f"Bearer {token.strip()}",
        "Accept": "application/vnd.github+json"
    }

    url = (
        f"https://api.github.com/repos/"
        f"{repo_owner}/{repo_name}/issues"
    )

    payload = {
        "title": "Windmill API Test",
        "body": "This issue was created automatically from Windmill."
    }

    response = requests.post(
        url,
        headers=headers,
        json=payload,
        timeout=30
    )

    try:
        response_data = response.json()
    except Exception:
        response_data = response.text

    return {
        "status_code": response.status_code,
        "required_permissions": response.headers.get(
            "X-Accepted-GitHub-Permissions"
        ),
        "response": response_data
    }
