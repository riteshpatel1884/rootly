import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException

from app.agents.investigation_graph import build_investigation_graph, run_investigation
from app.agents.rootly_agent import RootlyAgent
from app.config import settings
from app.mcp.github_client import load_github_tools
from app.schemas.chat import ChatRequest, ChatResponse
from app.schemas.investigation import InvestigationRequest
from app.services.errors import describe_exc
from app.services.github_service import GitHubService

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    agent = RootlyAgent()
    tools = await load_github_tools()
    agent.set_tools(tools)
    app.state.agent = agent
    app.state.investigator = build_investigation_graph(GitHubService(tools), agent.llm) if tools else None
    yield


app = FastAPI(title=settings.app_name, lifespan=lifespan)


@app.get("/")
def root():
    return {"name": settings.app_name, "status": "ok"}


@app.get("/health")
def health():
    agent: RootlyAgent = app.state.agent
    return {
        "status": "ok",
        "llm_model": settings.xai_model,
        "github_tools_loaded": len(agent.github_tools),
        "agent_tools": len(agent.tools),
        "investigation_ready": app.state.investigator is not None,
        "github_read_only": settings.github_read_only,
    }


@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    try:
        reply, tools_used = await asyncio.wait_for(app.state.agent.chat(req.message, req.history), timeout=150)
    except asyncio.TimeoutError:
        raise HTTPException(status_code=504, detail="The agent took longer than 150 seconds. Try a narrower question.")
    except Exception as exc:
        logging.exception("Agent error")
        detail = describe_exc(exc, 300)
        if "PermissionDeniedError" in detail:
            # The model provider (xAI) refused this prompt (403), typically its safety filter. Nothing was
            # processed, so answer politely instead of showing the user a 502.
            return ChatResponse(
                reply="I can't help with that request. Ask me about a repository instead, for example: "
                      "\"Analyze owner/repo and identify potential issues.\"",
                tools_used={})
        raise HTTPException(status_code=502, detail=f"Agent error: {detail}")
    return ChatResponse(reply=reply, tools_used=tools_used)


@app.post("/investigate")
async def investigate(req: InvestigationRequest):
    graph = app.state.investigator
    if graph is None:
        raise HTTPException(status_code=503, detail="GitHub tools are not available; check /health.")
    try:
        return await asyncio.wait_for(
            run_investigation(graph, req.repository, req.error_message, req.question, req.ref), timeout=180)
    except asyncio.TimeoutError:
        raise HTTPException(status_code=504, detail="Investigation timed out after 180 seconds.")
    except Exception as exc:
        logging.exception("Investigation error")
        raise HTTPException(status_code=502, detail=f"Investigation error: {describe_exc(exc, 300)}")