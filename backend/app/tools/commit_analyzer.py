import re

from app.services.github_service import GitHubService

DEP_FILES = re.compile(r"(^|/)(requirements[^/]*\.txt|pyproject\.toml|package(-lock)?\.json|yarn\.lock|poetry\.lock|uv\.lock)$")
CONFIG_FILES = re.compile(r"(^|/)(Dockerfile|docker-compose[^/]*\.ya?ml|\.env[^/]*|railway\.(json|toml)|vercel\.json|Procfile|\.github/workflows/.+)$")
RISKY_MSG = re.compile(r"\b(wip|temp|hack|quick|oops|try|trying|test|tmp|fix(es|ed)?|hotfix)\b", re.I)
REMOVED_IMPORT = re.compile(r"^-\s*(import\s+\w|from\s+\S+\s+import\s)", re.M)
REMOVED_DEF = re.compile(r"^-\s*(async\s+)?def\s+\w+", re.M)
ADDED_ENV = re.compile(r"^\+.*(getenv|environ)", re.M)


def score_commit(commit: dict, focus_files: list[str] | None = None) -> dict:
    msg = (commit.get("commit") or {}).get("message", "") or commit.get("message", "")
    files = commit.get("files") or []
    stats = commit.get("stats") or {}
    adds = stats.get("additions", sum(f.get("additions", 0) for f in files))
    dels = stats.get("deletions", sum(f.get("deletions", 0) for f in files))
    names = [f.get("filename", "") for f in files]
    patches = "\n".join((f.get("patch") or "")[:4000] for f in files)
    score, reasons = 0, []

    def hit(points, why):
        nonlocal score
        score += points
        reasons.append(why)

    if (d := [n for n in names if DEP_FILES.search(n)]):
        hit(2, f"changes dependency files: {', '.join(d[:3])}")
    if (c := [n for n in names if CONFIG_FILES.search(n)]):
        hit(2, f"changes build/config files: {', '.join(c[:3])}")
    if dels > 30 and dels > adds * 2:
        hit(2, f"mostly removes code (+{adds}/-{dels})")
    if adds + dels > 300:
        hit(2, f"very large change ({adds + dels} lines)")
    elif adds + dels > 100:
        hit(1, f"large change ({adds + dels} lines)")
    if len(names) > 15:
        hit(1, f"touches {len(names)} files")
    if re.search(r"\brevert\b", msg, re.I):
        hit(2, "is a revert")
    elif RISKY_MSG.search(msg):
        hit(1, "message suggests a quick/experimental change")
    if REMOVED_IMPORT.search(patches):
        hit(2, "removes import statements (check for broken references)")
    if REMOVED_DEF.search(patches):
        hit(1, "removes function definitions (check for remaining callers)")
    if ADDED_ENV.search(patches):
        hit(1, "adds new environment variable reads (needs deployment config)")
    if focus_files:
        overlap = [n for n in names if any(n.endswith(f) or f.endswith(n) for f in focus_files)]
        if overlap:
            hit(3, f"touches file(s) named in the investigation: {', '.join(overlap[:3])}")

    return {
        "sha": (commit.get("sha") or "")[:10],
        "message": msg.splitlines()[0][:120] if msg else "",
        "author": ((commit.get("commit") or {}).get("author") or {}).get("name"),
        "date": ((commit.get("commit") or {}).get("author") or {}).get("date"),
        "risk_score": score,
        "status": "potential",
        "reasons": reasons,
        "files_changed": [f"{f.get('filename')} ({f.get('status')}, +{f.get('additions', 0)}/-{f.get('deletions', 0)})"
                          for f in files[:12]],
    }


async def analyze_commits(svc: GitHubService, owner: str, repo: str, ref: str | None = None,
                          limit: int = 8, focus_files: list[str] | None = None) -> dict:
    args = {"owner": owner, "repo": repo, "perPage": limit}
    if ref:
        args["sha"] = ref  # branch name, tag or commit SHA
    listing = await svc.call_json("list_commits", **args)
    commits = listing if isinstance(listing, list) else (listing or {}).get("commits", [])
    if not commits:
        return {"error": "No commits could be retrieved (check repository name and access)."}
    scored = []
    for c in commits[:limit]:
        detail = await svc.call_json("get_commit", owner=owner, repo=repo, sha=c.get("sha"), include_diff=True)
        scored.append(score_commit(detail if isinstance(detail, dict) else c, focus_files))
    scored.sort(key=lambda s: -s["risk_score"])
    return {
        "tool": "analyze_commits", "repository": f"{owner}/{repo}", "commits_inspected": len(scored),
        "ranked_commits": scored[:6],
        "note": "Risk scores are heuristics for prioritising which commits to read. A high score is a lead, "
                "not proof that the commit caused a bug.",
    }