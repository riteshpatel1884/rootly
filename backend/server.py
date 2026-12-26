import json
from pathlib import Path
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("fake-github")
ISSUES = json.loads((Path(__file__).parent / "issues.json").read_text())

@mcp.tool()
def read_issue(number: int) -> str:
    """Read a GitHub issue by its number."""
    issue = ISSUES.get(str(number))
    return f"{issue['title']}\n\n{issue['body']}" if issue else "Issue not found."

if __name__ == "__main__":
    mcp.run()
