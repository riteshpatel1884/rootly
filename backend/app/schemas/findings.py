from typing import Literal

from pydantic import BaseModel

Status = Literal["confirmed", "potential", "info"]
Severity = Literal["high", "medium", "low", "info"]
SEV_ORDER = {"high": 0, "medium": 1, "low": 2, "info": 3}
MAX_FINDINGS = 40


class Finding(BaseModel):
    category: str
    status: Status  # confirmed = verifiable from code/config; potential = suspected
    severity: Severity
    title: str
    file: str | None = None
    line: int | None = None
    evidence: str = ""
    suggestion: str | None = None


def build_report(tool: str, repo: str, findings: list[Finding], **extra) -> dict:
    ordered = sorted(findings, key=lambda f: (f.status != "confirmed", SEV_ORDER[f.severity]))
    counts = {s: sum(f.status == s for f in ordered) for s in ("confirmed", "potential", "info")}
    items = []
    for f in ordered[:MAX_FINDINGS]:
        d = f.model_dump(exclude_none=True)
        d["evidence"] = d.get("evidence", "")[:300]
        items.append(d)
    return {
        "tool": tool,
        "repository": repo,
        "summary": {**counts, "total": len(ordered)},
        "findings": items,
        "truncated": len(ordered) > MAX_FINDINGS,
        **extra,
    }