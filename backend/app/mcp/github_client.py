"""GitHub MCP client: connects to GitHub's hosted MCP server over HTTP (works on Vercel,
no Docker needed) and exposes its tools as LangChain tools for the agent."""
import logging

from langchain_mcp_adapters.client import MultiServerMCPClient

from app.config import settings

log = logging.getLogger("rootly.github")

GITHUB_MCP_URL = "https://api.githubcopilot.com/mcp/"


def _server_config() -> dict:
    headers = {"Authorization": f"Bearer {settings.github_personal_access_token}"}
    if settings.github_read_only:
        headers["X-MCP-Readonly"] = "true"
    return {
        "github": {
            "transport": "streamable_http",
            "url": GITHUB_MCP_URL,
            "headers": headers,
        }
    }


async def load_github_tools() -> list:
    """Return GitHub MCP tools, or [] if the server can't be reached."""
    if not settings.github_personal_access_token:
        log.warning("GITHUB_PERSONAL_ACCESS_TOKEN not set; GitHub tools disabled.")
        return []
    try:
        client = MultiServerMCPClient(_server_config())
        tools = await client.get_tools()
        log.info("Loaded %d GitHub tools: %s", len(tools), [t.name for t in tools])
        return tools
    except Exception as exc:  # bad token, network error, server unavailable, etc.
        log.error("Could not connect to GitHub MCP: %s", exc)
        return []