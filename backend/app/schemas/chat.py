from typing import Literal

from pydantic import BaseModel, Field


class ChatTurn(BaseModel):
    """One earlier message in the conversation. The browser sends these back on every request."""
    role: Literal["user", "assistant", "bot"]
    content: str = ""


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    history: list[ChatTurn] = Field(default_factory=list, description="Earlier turns, oldest first")


class ChatResponse(BaseModel):
    reply: str
    tools_used: dict[str, int] = {}