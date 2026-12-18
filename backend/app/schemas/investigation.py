from typing import Literal

from pydantic import BaseModel, Field


class InvestigationRequest(BaseModel):
    repository: str = Field(..., pattern=r"^[\w.\-]+/[\w.\-]+$", description="owner/repo")
    error_message: str = Field(..., min_length=3, description="Error text, traceback or log excerpt")
    question: str = "Why is my application failing?"
    ref: str | None = Field(None, description="Branch, tag or commit SHA (default branch if omitted)")


class Plan(BaseModel):
    steps: list[str]
    focus_files: list[str]


class Hypothesis(BaseModel):
    title: str
    explanation: str
    evidence_ids: list[str]
    confidence: Literal["low", "medium", "high"]
    confidence_reason: str
    suggested_fix: str
    verification_steps: list[str]


class RootCauseOutput(BaseModel):
    what_failed: str
    hypotheses: list[Hypothesis]
    missing_evidence: list[str]