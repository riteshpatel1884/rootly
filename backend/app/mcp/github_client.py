"""GitHub MCP client: runs the official GitHub MCP server in Docker (stdio)
and exposes its tools as LangChain tools for the agent."""
import logging

from langchain_mcp_adapters.client import MultiServerMCPClient

from app.config import settings

log = logging.getLogger("rootly.github")


def _server_config() -> dict:
    args = [
        "run", "-i", "--rm",
        "-e", "GITHUB_PERSONAL_ACCESS_TOKEN",
        "-e", "GITHUB_READ_ONLY",
        settings.github_mcp_image,
    ]
    return {
        "github": {
            "transport": "stdio",
            "command": "docker",
            "args": args,
            "env": {
                "GITHUB_PERSONAL_ACCESS_TOKEN": settings.github_personal_access_token,
                "GITHUB_READ_ONLY": "1" if settings.github_read_only else "0",
            },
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
    except Exception as exc:  # Docker missing, bad token, server crash, etc.
        log.error("Could not connect to GitHub MCP: %s", exc)
        return []
