"""MCP server that reads one real GitHub repo. It has no write tools."""
import os
from pathlib import Path
from urllib.parse import quote

import httpx
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

load_dotenv(Path(__file__).with_name(".env"))
mcp = FastMCP("github-readonly")

def get(path, accept="application/vnd.github+json"):
    api = os.environ.get("GITHUB_API", "https://api.github.com")
    r = httpx.get(f"{api}/repos/{os.environ['GITHUB_REPO']}/{path}", timeout=30, headers={
        "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Accept": accept})
    r.raise_for_status()
    return r

@mcp.tool()
def read_issue(number: int) -> str:
    """Read a GitHub issue by its number."""
    issue = get(f"issues/{number}").json()
    return f"{issue['title']}\n\n{issue['body'] or ''}"

@mcp.tool()
def read_file(path: str) -> str:
    """Read a file from the repository, for example docs/SETUP.md."""
    if ".." in path.split("/"):
        raise ValueError("Invalid path")
    return get(f"contents/{quote(path.lstrip('/'))}", "application/vnd.github.raw+json").text

if __name__ == "__main__":
    mcp.run()