import os
from typing import Any
import httpx
from mcp.server import MCPServer

mcp = MCPServer("github-readonly")
GITHUB_API = "https://api.github.com"


def _headers() -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = os.getenv("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


async def _get(path: str, params: dict[str, Any] | None = None) -> tuple[int, Any]:
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(f"{GITHUB_API}{path}", headers=_headers(), params=params)
        if resp.status_code == 409:
            return 409, []
        resp.raise_for_status()
        return resp.status_code, resp.json()


@mcp.tool()
async def list_repos(username: str, limit: int = 10) -> dict[str, Any]:
    """List repositories for a GitHub user."""
    limit = max(1, min(limit, 30))
    _, data = await _get(f"/users/{username}/repos", {"sort": "updated", "per_page": limit})
    repos = [
        {
            "name": r["name"],
            "private": r["private"],
            "language": r.get("language"),
            "updated_at": r.get("updated_at"),
            "open_issues": r.get("open_issues_count"),
        }
        for r in data
    ]
    return {"count": len(repos), "repos": repos}


@mcp.tool()
async def list_recent_commits(owner: str, repo: str, limit: int = 5) -> dict[str, Any]:
    """List recent commits on a repository. Returns empty list if repo has no commits yet."""
    limit = max(1, min(limit, 20))
    status, data = await _get(f"/repos/{owner}/{repo}/commits", {"per_page": limit})
    if status == 409 or not data:
        return {"commits": [], "note": "Repository has no commits yet."}
    commits = [
        {
            "sha": c["sha"][:7],
            "message": c["commit"]["message"].splitlines()[0],
            "author": c["commit"]["author"]["name"],
            "date": c["commit"]["author"]["date"],
        }
        for c in data
    ]
    return {"count": len(commits), "commits": commits}


@mcp.tool()
async def list_open_issues(owner: str, repo: str, limit: int = 10) -> dict[str, Any]:
    """List open issues and pull requests for a repository."""
    limit = max(1, min(limit, 25))
    _, data = await _get(f"/repos/{owner}/{repo}/issues", {"state": "open", "per_page": limit})
    issues = [
        {
            "number": i["number"],
            "title": i["title"],
            "is_pr": "pull_request" in i,
            "url": i["html_url"],
        }
        for i in data
    ]
    return {"count": len(issues), "issues": issues}


if __name__ == "__main__":
    mcp.run(transport="stdio")