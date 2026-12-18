import json

from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from app.services.errors import describe_exc
from app.services.github_service import GitHubService
from app.tools.code_reviewer import review_repository
from app.tools.commit_analyzer import analyze_commits
from app.tools.dependency_analyzer import analyze_dependencies
from app.tools.issue_analyzer import analyze_issue_tracker
from app.tools.repository_analyzer import analyze_repository


class RepoArgs(BaseModel):
    owner: str = Field(description="GitHub user or organisation, the repository owner, as given by the user")
    repo: str = Field(description="Repository name, as given by the user")
    ref: str | None = Field(None, description="Branch, tag or commit SHA. Omit for the default branch.")


class CommitArgs(RepoArgs):
    limit: int = Field(8, ge=1, le=15, description="How many recent commits to inspect")
    focus_files: list[str] | None = Field(None, description="File paths mentioned in the error/question")


class ReviewArgs(RepoArgs):
    paths: list[str] | None = Field(None, description="Specific .py files to review. Omit to auto-select up to 25.")


class IssueArgs(BaseModel):
    owner: str
    repo: str


def _safe(fn):
    async def run(**kwargs):
        try:
            return json.dumps(await fn(**kwargs), default=str)
        except Exception as exc:
            return json.dumps({"error": describe_exc(exc)})
    return run


def build_investigation_tools(svc: GitHubService) -> list[StructuredTool]:
    def make(fn, name, description, schema):
        async def bound(**kw):
            return await fn(svc, **kw)
        return StructuredTool.from_function(coroutine=_safe(bound), name=name, description=description, args_schema=schema)

    return [
        make(analyze_repository, "analyze_repository_structure",
             "Understand a repo: languages, frameworks, databases, entry points, API routes, config/Docker/CI files.", RepoArgs),
        make(analyze_dependencies, "analyze_dependencies",
             "Check dependency files, Dockerfile and env vars for missing/conflicting/undocumented items. Returns confirmed vs potential findings.", RepoArgs),
        make(review_repository, "review_python_code",
             "Static review of Python files: undefined names, syntax errors, hard-coded secrets, risky patterns. Returns confirmed vs potential findings with file:line.", ReviewArgs),
        make(analyze_commits, "analyze_recent_commits",
             "Inspect recent commits and rank which are most likely to have introduced problems (with reasons). Pass focus_files when an error names files.", CommitArgs),
        make(analyze_issue_tracker, "analyze_open_issues",
             "Summarise open GitHub issues: which look like bugs, mentioned files, error types.", IssueArgs),
    ]