import ast
import re

from pyflakes.checker import Checker

from app.schemas.findings import Finding, build_report
from app.services.github_service import GitHubService, pick_files

# pyflakes message class -> (status, severity, title)
PYFLAKES = {
    "UndefinedName": ("confirmed", "high", "Undefined name"),
    "UndefinedLocal": ("confirmed", "high", "Local variable used before assignment"),
    "UndefinedExport": ("confirmed", "medium", "Name in __all__ is not defined"),
    "DuplicateArgument": ("confirmed", "high", "Duplicate function argument"),
    "ReturnOutsideFunction": ("confirmed", "high", "'return' outside function"),
    "ImportStarUsed": ("potential", "low", "Star import hides undefined names"),
}
SECRET_RES = [(re.compile(p), n) for p, n in [
    (r"ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}", "GitHub token"),
    (r"xai-[A-Za-z0-9]{30,}", "xAI API key"), (r"gsk_[A-Za-z0-9]{30,}", "Groq API key"),
    (r"sk-[A-Za-z0-9_\-]{30,}", "API key (sk-...)"), (r"AKIA[0-9A-Z]{16}", "AWS access key id"),
]]
SECRET_NAME = re.compile(r"(password|passwd|secret|api_?key|token)", re.I)
HTTP_FUNCS = {"get", "post", "put", "delete", "patch", "head", "request"}


def _name(node) -> str:
    if isinstance(node, ast.Attribute):
        return f"{_name(node.value)}.{node.attr}"
    return node.id if isinstance(node, ast.Name) else ""


def review_source(source: str, path: str) -> list[Finding]:
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return [Finding(category="code", status="confirmed", severity="high", title="Syntax error",
                        file=path, line=exc.lineno, evidence=str(exc.msg))]
    out = []

    def add(status, sev, title, node_or_line, evidence="", suggestion=None):
        line = node_or_line if isinstance(node_or_line, int) else getattr(node_or_line, "lineno", None)
        out.append(Finding(category="code", status=status, severity=sev, title=title, file=path,
                           line=line, evidence=evidence, suggestion=suggestion))

    for msg in Checker(tree, path).messages:
        kind = type(msg).__name__
        if kind in PYFLAKES:
            status, sev, title = PYFLAKES[kind]
            add(status, sev, title, msg.lineno, msg.message % msg.message_args)

    lines = source.splitlines()
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler):
            if node.type is None:
                add("potential", "medium", "Bare 'except:' catches everything, including KeyboardInterrupt", node,
                    suggestion="Catch specific exceptions.")
            elif all(isinstance(s, ast.Pass) for s in node.body):
                add("potential", "medium", "Exception is silently swallowed (except ...: pass)", node,
                    suggestion="Log or handle the error.")
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for d in node.args.defaults + [d for d in node.args.kw_defaults if d]:
                if isinstance(d, (ast.List, ast.Dict, ast.Set)):
                    add("confirmed", "low", f"Mutable default argument in '{node.name}'", d,
                        suggestion="Use None and create the object inside the function.")
        elif isinstance(node, ast.Call):
            fn = _name(node.func)
            kws = {k.arg: k.value for k in node.keywords}
            if fn in ("eval", "exec"):
                add("potential", "high", f"Use of {fn}()", node, "Dynamic code execution.",
                    "Avoid it, or strictly validate the input.")
            elif fn.startswith("subprocess.") and isinstance(kws.get("shell"), ast.Constant) and kws["shell"].value is True:
                add("potential", "high", "subprocess call with shell=True", node, suggestion="Pass an argument list, shell=False.")
            elif fn.startswith("requests.") and fn.split(".")[-1] in HTTP_FUNCS and "timeout" not in kws:
                add("potential", "low", f"{fn}() without timeout", node, "A hung server can block the app forever.",
                    "Pass timeout=...")
            elif fn == "yaml.load" and "Loader" not in kws and len(node.args) < 2:
                add("potential", "medium", "yaml.load without a safe Loader", node, suggestion="Use yaml.safe_load.")
            elif fn in ("pickle.load", "pickle.loads"):
                add("potential", "medium", "Unpickling data can execute code", node)
            elif fn.endswith(".execute") and node.args and isinstance(node.args[0], (ast.JoinedStr, ast.BinOp)):
                add("potential", "high", "SQL built with string formatting", node, suggestion="Use parameterised queries.")
        elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Call):
            c = node.value
            if _name(c.func) in ("os.getenv", "os.environ.get") and len(c.args) == 1 and not c.keywords:
                add("potential", "medium", "Environment variable may be None and is used directly", node,
                    f"{_name(c.func)}(...) returns None when unset, then .{node.attr} is accessed.",
                    "Check for None or provide a default.")
        elif isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            targets = [_name(t) for t in node.targets]
            val = node.value.value
            if any(SECRET_NAME.search(t) for t in targets) and len(val) >= 8 and not re.search(
                    r"your|example|changeme|xxx|<|\*{3}|^\$|os\.", val, re.I) and " " not in val:
                add("potential", "high", f"Possible hard-coded secret in '{targets[0]}'", node,
                    "A string literal is assigned to a secret-like name (value hidden).", "Load it from the environment.")

    for i, line in enumerate(lines, 1):
        for rx, label in SECRET_RES:
            if rx.search(line):
                add("confirmed", "high", f"{label} appears in source", i, "Matches a known key format (value hidden).",
                    "Revoke and rotate it, then load it from the environment.")
    return out


async def review_repository(svc: GitHubService, owner: str, repo: str, paths: list[str] | None = None,
                            ref: str | None = None) -> dict:
    if not paths:
        all_paths = await svc.walk(owner, repo, ref)
        if not all_paths:
            return {"error": "Could not list repository files (check name, access, or branch)."}
        paths = pick_files(all_paths, (".py",), 25)
    texts = await svc.read_many(owner, repo, paths, ref)
    findings = [f for p, t in texts.items() for f in review_source(t, p)]
    return build_report("review_python_code", f"{owner}/{repo}", findings, files_reviewed=sorted(texts),
                        note="Python only. 'confirmed' = verifiable by static analysis; 'potential' = risky pattern, "
                             "verify before claiming a bug.")