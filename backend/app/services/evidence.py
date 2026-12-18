"""Evidence items, contradiction detection, hypothesis validation and report rendering."""
import re

from app.schemas.findings import Finding

CONF_RANK = {"low": 0, "medium": 1, "high": 2}
STATUS_RANK = {"confirmed": 0, "potential": 1, "info": 2}
PATH_RE = re.compile(r"[\w.\-]+(?:/[\w.\-]+)+\.\w+")
LIMITATIONS = [
    "Code is read from the requested ref (default branch if none was given). The deployed version may differ.",
    "Findings come from static analysis and repository history, not from running the application.",
]


def ev(kind: str, status: str, summary: str, file: str | None = None, line: int | None = None,
       relevance: int = 1, tag: str | None = None) -> dict:
    return {"kind": kind, "status": status, "summary": summary[:300], "file": file, "line": line,
            "relevance": relevance, "tag": tag}


def finding_to_evidence(f: Finding, relevance: int) -> dict:
    text = f"{f.title}. {f.evidence}".strip()
    return ev(f.category, f.status, text, f.file, f.line, relevance)


def collect_evidence(items: list[dict], max_items: int = 20) -> tuple[list[dict], list[str]]:
    seen, unique = set(), []
    for it in items:
        key = (it["kind"], it["summary"])
        if key not in seen:
            seen.add(key)
            unique.append(it)
    unique.sort(key=lambda e: (-e["relevance"], STATUS_RANK[e["status"]]))
    contradictions = []
    for e in unique:
        tag = e.get("tag") or ""
        if tag.startswith("dep_declared:"):
            name, where = tag[len("dep_declared:"):].split("|", 1)
            contradictions.append(
                f"The error says '{name}' is missing, but it is declared at {where}. The environment that failed "
                "probably installed from a different file/version than the one in the repo.")
        elif tag.startswith("file_missing:"):
            contradictions.append(
                f"The error names '{tag[len('file_missing:'):]}', which does not exist in the repo at this ref. "
                "The deployed code may be a different version.")
    out = []
    for i, e in enumerate(unique[:max_items], 1):
        e = {k: v for k, v in e.items() if k != "tag" and v is not None}
        out.append({"id": f"E{i}", **e})
    return out, contradictions


def validate_hypotheses(hyps: list[dict], evidence: list[dict], repo_paths: list[str]) -> list[dict]:
    by_id = {e["id"]: e for e in evidence}
    out = []
    for h in hyps:
        h = dict(h)
        notes = []
        ids = [i for i in dict.fromkeys(h.get("evidence_ids", [])) if i in by_id]
        if len(ids) != len(set(h.get("evidence_ids", []))):
            notes.append("Some cited evidence ids did not exist and were removed.")
        cited = [by_id[i] for i in ids]
        conf = h.get("confidence", "low")
        strong = any(e["status"] == "confirmed" and e["relevance"] >= 2 for e in cited)
        if not cited:
            conf = "low"
            notes.append("No valid evidence is cited for this hypothesis.")
        else:
            if conf == "high" and not strong:
                conf = "medium"
                notes.append("Downgraded from high: no confirmed, directly relevant evidence is cited.")
            if all(e["kind"] == "commit" for e in cited) and CONF_RANK[conf] > 0:
                conf = "low"
                notes.append("Capped at low: only commit-history leads support this.")
        unknown = [p for p in PATH_RE.findall(h.get("suggested_fix", ""))
                   if not any(r == p or r.endswith("/" + p) for r in repo_paths)]
        if unknown:
            notes.append(f"Fix mentions paths not found in the repo (may be new files): {', '.join(unknown[:3])}")
        h.update(evidence_ids=ids, confidence=conf, validation_notes=notes)
        out.append(h)
    out.sort(key=lambda h: (-CONF_RANK[h["confidence"]], -len(h["evidence_ids"])))
    return out[:3]


def fallback_hypotheses(evidence: list[dict]) -> list[dict]:
    top = [e for e in evidence if e["relevance"] >= 2 and e["status"] != "info"][:3]
    if not top:
        return []
    return [{
        "title": "Most relevant finding (rule-based, no LLM analysis)",
        "explanation": "; ".join(e["summary"] for e in top),
        "evidence_ids": [e["id"] for e in top],
        "confidence": "medium" if any(e["status"] == "confirmed" for e in top) else "low",
        "confidence_reason": "Selected by relevance score only; the language model analysis was unavailable.",
        "suggested_fix": "Review the cited evidence and address the highest-relevance item first.",
        "verification_steps": ["Reproduce the error after applying the change."],
    }]


def render_markdown(r: dict) -> str:
    L = [f"# Investigation: {r['repository']}", "", f"**What failed:** {r['what_failed']}", ""]
    rc = r.get("root_cause")
    if rc:
        L += [f"## Likely root cause ({rc['confidence']} confidence)", f"**{rc['title']}**", rc["explanation"], "",
              f"*Why this confidence:* {rc['confidence_reason']}", "",
              "## Recommended fix", rc["suggested_fix"], ""]
        if rc.get("verification_steps"):
            L += ["**Verify:**"] + [f"- {s}" for s in rc["verification_steps"]] + [""]
        for n in rc.get("validation_notes", []):
            L.append(f"> Note: {n}")
    else:
        L += ["## Likely root cause", "No root cause could be established from the available evidence.", ""]
    L += ["## Evidence"]
    L += [f"- **{e['id']}** [{e['status']}] {e['summary']}" + (f" ({e['file']}" + (f":{e['line']}" if e.get('line') else "") + ")"
          if e.get("file") else "") for e in r["evidence"]] or ["- none"]
    for title, key in (("Other hypotheses", "other_hypotheses"),):
        if r.get(key):
            L += ["", f"## {title}"] + [f"- ({h['confidence']}) **{h['title']}**: {h['explanation']}" for h in r[key]]
    for title, key in (("Contradictions / tensions", "contradictions"), ("Missing evidence", "missing_evidence"),
                       ("Limitations", "limitations")):
        if r.get(key):
            L += ["", f"## {title}"] + [f"- {x}" for x in r[key]]
    return "\n".join(L)