"""Deterministic extraction of signals from an error message / traceback / log excerpt."""
import re

SKIP_FRAME = re.compile(r"site-packages|dist-packages|/usr/lib/python|<frozen|<string>|node_modules|[\\/]Lib[\\/]")
PY_FRAME = re.compile(r'File "([^"]+)", line (\d+)')
JS_FRAME = re.compile(r"\(?((?:[A-Za-z]:)?[\w./\\@-]+\.(?:js|jsx|ts|tsx|mjs|cjs)):(\d+)(?::\d+)?\)?")
ERR_LINE = re.compile(r"^\s*((?:[A-Za-z_][\w.]*\.)?[A-Z]\w*(?:Error|Exception|Exit)):?[ \t]*(.*)$", re.M)
MOD_NOT_FOUND = re.compile(r"No module named ['\"]([\w.\-]+)['\"]")
JS_MODULE = re.compile(r"Cannot find module ['\"]([^'\"]+)['\"]")
IMPORT_NAME = re.compile(r"cannot import name ['\"]?\w+['\"]? from ['\"]([\w.]+)['\"]")
PIP_ERR = re.compile(r"(?:No matching distribution found for|Could not find a version that satisfies the requirement)\s+([A-Za-z0-9_.\-]+)")
ENV_TOKEN = re.compile(r"\b[A-Z][A-Z0-9]*_[A-Z0-9_]+\b")
FILE_RE = re.compile(r"[\w./\-]+\.(?:py|js|jsx|ts|tsx|json|ya?ml|toml|txt|env)\b")


def _uniq(items):
    return list(dict.fromkeys(items))


def parse_error(text: str) -> dict:
    errs = ERR_LINE.findall(text)
    err_type, message = (errs[-1] if errs else ("", text.strip().splitlines()[-1] if text.strip() else ""))
    frames = []
    for rx in (PY_FRAME, JS_FRAME):
        for path, line in rx.findall(text):
            if not SKIP_FRAME.search(path):
                frames.append({"path": path, "line": int(line)})
    frames = list({(f["path"], f["line"]): f for f in reversed(frames)}.values())[:6]  # innermost first

    modules = [m.split(".")[0] for m in MOD_NOT_FOUND.findall(text)] + [m.split(".")[0] for m in IMPORT_NAME.findall(text)]
    env_vars = []
    if err_type == "KeyError" or re.search(r"env(ironment)?|not set|missing", message, re.I):
        env_vars = _uniq(ENV_TOKEN.findall(message))
    frame_paths = {f["path"] for f in frames}
    files = [f for f in _uniq(FILE_RE.findall(text)) if f not in frame_paths and not SKIP_FRAME.search(f)][:6]
    return {
        "error_type": err_type,
        "message": message.strip()[:300],
        "modules": _uniq(modules),
        "js_modules": _uniq(m for m in JS_MODULE.findall(text) if not m.startswith((".", "/"))),
        "packages": _uniq(PIP_ERR.findall(text)),
        "env_vars": env_vars[:5],
        "frames": frames,
        "files": files,
    }


def resolve_path(candidate: str, repo_paths: list[str]) -> str | None:
    """Map a path from a traceback (/app/app/main.py, C:\\x\\main.py) onto a file in the repo."""
    parts = [p for p in re.split(r"[\\/]+", candidate) if p and not re.fullmatch(r"[A-Za-z]:", p)]
    for k in range(len(parts), 0, -1):
        suffix = "/".join(parts[-k:])
        hits = [p for p in repo_paths if p == suffix or p.endswith("/" + suffix)]
        if hits:
            return sorted(hits, key=len)[0]
    return None