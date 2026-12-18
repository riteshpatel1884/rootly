import ast
import json
import re
import sys
from typing import NamedTuple

from app.schemas.findings import Finding
from app.services.github_service import GitHubService, pick_files

try:
    import tomllib
except ImportError:  # Python < 3.11
    tomllib = None

STDLIB = set(sys.stdlib_module_names)
ALIASES = {"cv2": "opencv-python", "PIL": "pillow", "yaml": "pyyaml", "sklearn": "scikit-learn",
           "dotenv": "python-dotenv", "bs4": "beautifulsoup4", "jwt": "pyjwt", "dateutil": "python-dateutil",
           "fitz": "pymupdf", "docx": "python-docx", "pptx": "python-pptx", "git": "gitpython",
           "magic": "python-magic", "serial": "pyserial", "MySQLdb": "mysqlclient", "psycopg2": "psycopg2-binary",
           "multipart": "python-multipart", "jose": "python-jose", "attr": "attrs", "google": "protobuf"}
REQ_RE = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9_.\-]*)\s*(\[[^\]]*\])?\s*([<>=!~].*)?$")
ENV_RE = re.compile(r"""(?:getenv|environ\.get)\(\s*['"]([A-Z][A-Z0-9_]+)['"]|environ\[\s*['"]([A-Z][A-Z0-9_]+)['"]\s*\]""")
ENV_EXAMPLE = re.compile(r"(^|/)(\.env\.(example|sample|template)|example\.env|docker-compose[^/]*\.ya?ml)$")


class Dep(NamedTuple):
    name: str
    spec: str
    line: int


def norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def parse_requirements(text: str) -> list[Dep]:
    deps = []
    for i, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].split(";", 1)[0].strip()
        if not line or line.startswith(("-", "git+", "http")):
            continue
        m = REQ_RE.match(line)
        if m:
            deps.append(Dep(norm(m.group(1)), (m.group(3) or "").strip(), i))
    return deps


def parse_pyproject(text: str) -> list[Dep]:
    if tomllib is None:
        return []
    try:
        data = tomllib.loads(text)
    except Exception:
        return []
    items = list(data.get("project", {}).get("dependencies", []))
    for group in data.get("project", {}).get("optional-dependencies", {}).values():
        items += group
    deps = []
    for s in items:
        m = REQ_RE.match(s.split(";", 1)[0])
        if m:
            deps.append(Dep(norm(m.group(1)), (m.group(3) or "").strip(), 0))
    for name, spec in data.get("tool", {}).get("poetry", {}).get("dependencies", {}).items():
        if name.lower() != "python":
            deps.append(Dep(norm(name), str(spec), 0))
    return deps


def extract_imports(source: str) -> list[tuple[str, int, bool]]:
    """Return (top_level_module, line, is_optional). Relative imports are skipped."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    optional = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Try):
            for child in node.body:
                optional.update(id(n) for n in ast.walk(child))
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out += [(a.name.split(".")[0], node.lineno, id(node) in optional) for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            out.append((node.module.split(".")[0], node.lineno, id(node) in optional))
    return out


def _local_modules(paths: list[str]) -> set[str]:
    local = set()
    for p in paths:
        parts = p.split("/")
        local.update(parts[:-1])
        if p.endswith(".py"):
            local.add(parts[-1][:-3])
    return local


def analyze_python_deps(dep_texts: dict[str, str], sources: dict[str, str], all_paths: list[str]) -> list[Finding]:
    findings, declared_by_file = [], {}
    for path, text in dep_texts.items():
        if path.endswith("pyproject.toml"):
            declared_by_file[path] = parse_pyproject(text)
        elif path.endswith(".txt"):
            declared_by_file[path] = parse_requirements(text)

        # duplicate / conflicting declarations inside one file
    for path, deps in declared_by_file.items():
        by_name = {}
        for d in deps:
            by_name.setdefault(d.name, []).append(d)
        for name, items in by_name.items():
            if len(items) > 1:
                conflict = len({d.spec for d in items}) > 1
                findings.append(Finding(
                    category="dependencies", status="confirmed", severity="medium" if conflict else "low",
                    title=f"{'Conflicting duplicate' if conflict else 'Duplicate'} declarations of '{name}'",
                    file=path, line=items[1].line or None,
                    evidence=f"lines {', '.join(str(d.line) for d in items)}: "
                             + "; ".join(f"{name}{d.spec or ' (unpinned)'}" for d in items),
                    suggestion="Keep a single declaration with one version constraint."))

    # requirements.txt vs pyproject.toml in the same directory
    by_dir = {}
    for path, deps in declared_by_file.items():
        by_dir.setdefault(path.rsplit("/", 1)[0] if "/" in path else "", {})[path] = {d.name for d in deps}
    for d, files in by_dir.items():
        if len(files) == 2:
            (p1, s1), (p2, s2) = files.items()
            only1, only2 = sorted(s1 - s2)[:10], sorted(s2 - s1)[:10]
            if only1 or only2:
                findings.append(Finding(
                    category="dependencies", status="confirmed", severity="low",
                    title="Inconsistent dependency declarations between files", file=p1,
                    evidence=f"Only in {p1}: {only1 or '-'}; only in {p2}: {only2 or '-'}",
                    suggestion="Pick one source of truth, or generate requirements.txt from pyproject.toml."))

    # unpinned requirements
    for path, deps in declared_by_file.items():
        if path.endswith(".txt") and deps:
            unpinned = [d.name for d in deps if not d.spec]
            if unpinned:
                findings.append(Finding(
                    category="dependencies", status="info", severity="low",
                    title=f"{len(unpinned)} of {len(deps)} requirements are unpinned", file=path,
                    evidence=", ".join(unpinned[:10]),
                    suggestion="Pin versions (or use a lock file) for reproducible deployments."))

    # imported but not declared
    declared = {d.name for deps in declared_by_file.values() for d in deps}
    if declared:
        local = _local_modules(all_paths)
        seen = {}
        for path, src in sources.items():
            for mod, line, optional in extract_imports(src):
                if mod in STDLIB or mod in local or mod == "__future__":
                    continue
                pkg = norm(ALIASES.get(mod, mod))
                if pkg in declared or norm(mod) in declared:
                    continue
                seen.setdefault(mod, (path, line, optional, pkg, set()))[4].add(path)
        for mod, (path, line, optional, pkg, files) in sorted(seen.items()):
            findings.append(Finding(
                category="dependencies", status="potential", severity="low" if optional else "medium",
                title=f"'{mod}' is imported but package '{pkg}' is not declared",
                file=path, line=line,
                evidence=f"import of '{mod}' in {len(files)} file(s){' (inside try/except)' if optional else ''}; "
                         f"no matching entry in {', '.join(declared_by_file)}",
                suggestion=f"Add '{pkg}' to the dependency file (it may currently be installed only transitively)."))
    return findings


def analyze_node_deps(text: str, path: str, all_paths: list[str]) -> list[Finding]:
    try:
        pkg = json.loads(text)
    except ValueError:
        return [Finding(category="dependencies", status="confirmed", severity="high",
                        title="package.json is not valid JSON", file=path)]
    findings = []
    folder = path.rsplit("/", 1)[0] + "/" if "/" in path else ""
    locks = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml"}
    if not any(p.startswith(folder) and p[len(folder):] in locks for p in all_paths):
        findings.append(Finding(category="dependencies", status="potential", severity="medium",
                                title="No lock file next to package.json", file=path,
                                evidence="Installs may resolve different versions between builds.",
                                suggestion="Commit package-lock.json (or yarn/pnpm lock)."))
    scripts = pkg.get("scripts", {})
    if not scripts.get("build") or not scripts.get("start"):
        missing = [s for s in ("build", "start") if not scripts.get(s)]
        findings.append(Finding(category="dependencies", status="potential", severity="low",
                                title=f"package.json is missing scripts: {', '.join(missing)}", file=path,
                                evidence="Hosting platforms usually run `npm run build` and `npm start`."))
    return findings


def analyze_dockerfile(text: str, path: str, all_paths: list[str]) -> list[Finding]:
    findings = []
    names = {p.rsplit("/", 1)[-1] for p in all_paths}
    for i, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if re.match(r"FROM\s+\S+:latest\b", s, re.I) or re.match(r"FROM\s+[^:\s]+\s*(AS\s+\w+)?$", s, re.I):
            findings.append(Finding(category="docker", status="info", severity="low",
                                    title="Base image is not pinned to a version", file=path, line=i, evidence=s))
        for ref in re.findall(r"(?:-r|COPY)\s+(?:\S+\s+)*?(\S*requirements[^\s/]*\.txt)", s):
            if ref.rsplit("/", 1)[-1] not in names:
                findings.append(Finding(category="docker", status="potential", severity="medium",
                                        title=f"Dockerfile references '{ref}' which was not found in the repo",
                                        file=path, line=i, evidence=s))
    return findings


def analyze_env_vars(sources: dict[str, str], env_texts: dict[str, str]) -> list[Finding]:
    used = {}
    for path, src in sources.items():
        for m in ENV_RE.finditer(src):
            used.setdefault(m.group(1) or m.group(2), path)
    if not used:
        return []
    if not env_texts:
        return [Finding(category="config", status="potential", severity="low",
                        title="Environment variables are used but no .env.example documents them",
                        evidence=f"Used: {', '.join(sorted(used)[:12])}",
                        suggestion="Add a .env.example listing every required variable.")]
    documented = set(re.findall(r"[A-Z][A-Z0-9_]{2,}", "\n".join(env_texts.values())))
    missing = sorted(v for v in used if v not in documented)
    if not missing:
        return []
    return [Finding(category="config", status="potential", severity="medium",
                    title=f"{len(missing)} environment variable(s) used in code but not documented",
                    file=used[missing[0]], evidence=", ".join(f"{v} ({used[v]})" for v in missing[:8]),
                    suggestion="Add them to .env.example / deployment config so deploys don't fail at runtime.")]


async def analyze_dependencies(svc: GitHubService, owner: str, repo: str, ref: str | None = None) -> dict:
    from app.schemas.findings import build_report

    paths = await svc.walk(owner, repo, ref)
    if not paths:
        return {"error": "Could not list repository files (check name, access, or branch)."}
    dep_paths = [p for p in paths if re.search(r"(^|/)(requirements[^/]*\.txt|pyproject\.toml)$", p)]
    node_paths = [p for p in paths if p.endswith("package.json")]
    docker_paths = [p for p in paths if p.rsplit("/", 1)[-1] == "Dockerfile"]
    env_paths = [p for p in paths if ENV_EXAMPLE.search(p)]
    py_paths = pick_files(paths, (".py",), 25)

    texts = await svc.read_many(owner, repo, dep_paths + node_paths + docker_paths + env_paths + py_paths, ref)
    findings = []
    py_sources = {p: texts[p] for p in py_paths if p in texts}
    findings += analyze_python_deps({p: texts[p] for p in dep_paths if p in texts}, py_sources, paths)
    findings += analyze_env_vars(py_sources, {p: texts[p] for p in env_paths if p in texts})
    for p in node_paths:
        if p in texts:
            findings += analyze_node_deps(texts[p], p, paths)
    for p in docker_paths:
        if p in texts:
            findings += analyze_dockerfile(texts[p], p, paths)
    return build_report("analyze_dependencies", f"{owner}/{repo}", findings,
                        files_checked={"dependency_files": dep_paths + node_paths, "python_files_scanned": len(py_sources)},
                        note="Import-to-package matching is heuristic: treat 'potential' items as leads, not proof.")