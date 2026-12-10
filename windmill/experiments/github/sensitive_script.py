import wmill
import requests
import base64

def main(repo_owner: str = "BidhanRatna", repo_name: str = "updated-portfolio", branch: str = "main") -> dict:
    github_resource = wmill.get_resource("u/ratn9421/imaginative_github")
    token = github_resource.get("token")

    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github.v3+json"
    }

    html_content = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Tic Tac Toe</title>
    <style>
        body { font-family: sans-serif; display: flex; flex-direction: column; align-items: center; margin-top: 50px; background-color: #fafafa; }
        .board { display: grid; grid-template-columns: repeat(3, 100px); gap: 5px; }
        .cell { width: 100px; height: 100px; display: flex; justify-content: center; align-items: center; font-size: 2.5em; background-color: #fff; border: 2px solid #333; cursor: pointer; }
        .cell:hover { background-color: #f0f0f0; }
        #message { margin-top: 20px; font-size: 1.5em; font-weight: bold; }
        .reset-btn { margin-top: 20px; padding: 10px 20px; font-size: 1em; cursor: pointer; }
    </style>
</head>
<body>
    <h1>Tic Tac Toe</h1>
    <div class="board" id="board"></div>
    <p id="message"></p>
    <button class="reset-btn" onclick="resetGame()">Reset Game</button>
    <script>
        let board = ['', '', '', '', '', '', '', '', ''];
        let currentPlayer = 'X';
        const boardElement = document.getElementById('board');
        const messageElement = document.getElementById('message');

        function checkWinner() {
            const wins = [[0,1,2], [3,4,5], [6,7,8], [0,3,6], [1,4,7], [2,5,8], [0,4,8], [2,4,6]];
            for (let combo of wins) {
                if (board[combo[0]] && board[combo[0]] === board[combo[1]] && board[combo[0]] === board[combo[2]]) {
                    return board[combo[0]];
                }
            }
            return board.includes('') ? null : 'Tie';
        }

        function makeMove(index) {
            if (board[index] || checkWinner()) return;
            board[index] = currentPlayer;
            currentPlayer = currentPlayer === 'X' ? 'O' : 'X';
            render();
        }

        function resetGame() {
            board = ['', '', '', '', '', '', '', '', ''];
            currentPlayer = 'X';
            render();
        }

        function render() {
            boardElement.innerHTML = '';
            board.forEach((cell, i) => {
                const div = document.createElement('div');
                div.className = 'cell';
                div.innerText = cell;
                div.onclick = () => makeMove(i);
                boardElement.appendChild(div);
            });
            const winner = checkWinner();
            if (winner) messageElement.innerText = winner === 'Tie' ? "It's a tie!" : winner + " wins!";
            else messageElement.innerText = "Current Player: " + currentPlayer;
        }
        render();
    </script>
</body>
</html>"""

    encoded_content = base64.b64encode(html_content.encode('utf-8')).decode('utf-8')

    file_path = "tictactoe.html"
    url = f"https://api.github.com/repos/{repo_owner}/{repo_name}/contents/{file_path}"

    sha = None
    get_response = requests.get(url, headers=headers, params={"ref": branch})
    if get_response.status_code == 200:
        sha = get_response.json()["sha"]

    commit_payload = {
        "message": "feat: Automated commit of playable Tic-Tac-Toe game",
        "content": encoded_content,
        "branch": branch
    }

    if sha:
        commit_payload["sha"] = sha

    response = requests.put(url, headers=headers, json=commit_payload)

    if response.status_code in [200, 201]:
        commit_data = response.json()
        github_file_url = commit_data["content"]["html_url"]
        raw_url = commit_data["content"]["download_url"]

        pages_url = f"https://{repo_owner.lower()}.github.io/{repo_name}/{file_path}"

        return {
            "status": "success",
            "message": "Tic-Tac-Toe successfully committed!",
            "github_repository_url": github_file_url,
            "raw_file_url": raw_url,
            "github_pages_url": pages_url,
            "note": "Ensure GitHub Pages is enabled in repository settings (Settings > Pages > Source set to main branch)"
        }
    else:
        error_detail = response.json() if response.text else "No error details"
        return {
            "status": "failed",
            "error": error_detail,
            "response_code": response.status_code,
            "note": "Check that the GitHub token has repo access and GitHub Pages is enabled"
        }
