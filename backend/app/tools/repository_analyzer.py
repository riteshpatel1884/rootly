import json
import re
from collections import Counter

from app.services.github_service import GitHubService

LANGS = {".py": "Python", ".js": "JavaScript", ".jsx": "JavaScript", ".ts": "TypeScript",
         ".tsx": "TypeScript", ".go": "Go", ".java": "Java", ".rs": "Rust", ".rb": "Ruby"}
ENTRY_NAMES = {"main.py", "app.py", "manage.py", "wsgi.py", "asgi.py", "server.py", "server.js", "index.js"}
CONFIG_NAMES = {"requirements.txt", "pyproject.toml", "package.json", "Dockerfile", "docker-compose.yml",
                "docker-compose.yaml", ".env.example", "next.config.js", "tailwind.config.js",
                "vercel.json", "railway.json", "railway.toml", "Procfile", "Makefile"}
PY_FW = ["fastapi", "flask", "django", "streamlit", "langgraph", "langchain", "sqlalchemy", "celery"]
JS_FW = ["next", "react", "vue", "express", "tailwindcss", "vite"]
DB_HINTS = {"PostgreSQL": ("psycopg", "asyncpg", "postgres"), "Redis": ("redis",),
            "MongoDB": ("pymongo", "mongoose"), "Qdrant": ("qdrant",), "SQLite": ("sqlite",)}
ROUTE_RE = re.compile(r"""@\s*\w+\.(get|post|put|delete|patch|route)\(\s*['"]([^'"]+)['"]""", re.I)
NEXT_RE = re.compile(r"(?:^|/)app/((?:[^/]+/)*)(route|page)\.(?:js|jsx|ts|tsx)$")


def _dep_files(paths):
    return [p for p in paths if re.search(r"(^|/)(requirements[^/]*\.txt|pyproject\.toml|package\.json|docker-compose[^/]*\.ya?ml)$", p)]


def _entry_files(paths):
    return sorted([p for p in paths if p.rsplit("/", 1)[-1] in ENTRY_NAMES], key=lambda p: p.count("/"))[:4]


def analyze_structure(paths: list[str], texts: dict[str, str]) -> dict:
    langs = Counter(LANGS[p[p.rfind("."):]] for p in paths if "." in p and p[p.rfind("."):] in LANGS)
    blob = "\n".join(t.lower() for p, t in texts.items() if p in _dep_files(paths))
    frameworks = [f for f in PY_FW + JS_FW if re.search(rf'(?<![\w-]){f}(?![\w-])', blob)]
    databases = [name for name, keys in DB_HINTS.items() if any(k in blob for k in keys)]

    entry_points = [p for p in _entry_files(paths)]
    routes = []
    for p, t in texts.items():
        if p.endswith(".py"):
            routes += [f"{m.group(1).upper()} {m.group(2)}  ({p})" for m in ROUTE_RE.finditer(t)]
        if p.endswith("package.json"):
            try:
                scripts = json.loads(t).get("scripts", {})
                entry_points += [f"{p}: npm run {k}" for k in ("dev", "start") if k in scripts]
            except ValueError:
                pass
    for p in paths:
        m = NEXT_RE.search(p)
        if m:
            routes.append(f"{'API' if m.group(2) == 'route' else 'PAGE'} /{m.group(1).rstrip('/')}  ({p})")

    top = sorted({p.split("/")[0] + ("/" if "/" in p else "") for p in paths})
    return {
        "languages": dict(langs.most_common()),
        "frameworks": frameworks,
        "databases": databases,
        "entry_points": entry_points,
        "routes": routes[:40],
        "dependency_files": _dep_files(paths),
        "config_files": [p for p in paths if p.rsplit("/", 1)[-1] in CONFIG_NAMES],
        "docker": [p for p in paths if p.rsplit("/", 1)[-1].startswith(("Dockerfile", "docker-compose"))],
        "ci_workflows": [p for p in paths if p.startswith(".github/workflows/")],
        "top_level": top,
    }


async def analyze_repository(svc: GitHubService, owner: str, repo: str, ref: str | None = None) -> dict:
    paths = await svc.walk(owner, repo, ref)
    if not paths:
        return {"error": "Could not list repository files (check name, access, or branch)."}
    targets = _dep_files(paths)[:6] + [p for p in _entry_files(paths) if p.endswith(".py")]
    texts = await svc.read_many(owner, repo, targets, ref)
    result = analyze_structure(paths, texts)
    result["files_sampled"] = len(paths)
    result["note"] = "Tree sampled to depth 3 (max 300 files); some files may not be listed."
    return result