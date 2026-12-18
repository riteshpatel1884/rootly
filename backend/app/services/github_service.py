"""Thin wrapper around the GitHub MCP tools used by the analyzers."""
import asyncio
import json
import logging
import re

log = logging.getLogger("rootly.github")

SKIP_DIRS = {
    "node_modules", ".git", "__pycache__", ".venv", "venv", "dist", "build",
    ".next", ".deepeval", ".pytest_cache", "site-packages", ".idea", ".vscode",
}


def text_parts(result) -> list[str]:
    """Normalise an MCP tool result into a list of text blocks."""
    if result is None:
        return []
    if isinstance(result, tuple):
        result = result[0]
    if isinstance(result, str):
        return [result]
    parts = []
    if isinstance(result, list):
        for block in result:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict):
                if "text" in block:
                    parts.append(block["text"])
                elif isinstance(block.get("resource"), dict):
                    parts.append(block["resource"].get("text", ""))
    return [p for p in parts if p]


def parse_json(text: str):
    try:
        return json.loads(text)
    except (ValueError, TypeError):
        return None


def ref_args(ref: str | None) -> dict:
    if not ref:
        return {}
    if re.fullmatch(r"[0-9a-f]{40}", ref):
        return {"sha": ref}
    return {"ref": ref if ref.startswith("refs/") else f"refs/heads/{ref}"}


def pick_files(paths: list[str], suffixes: tuple, limit: int) -> list[str]:
    """Choose source files: shallow first, tests last."""
    cands = [p for p in paths if p.endswith(suffixes)]
    cands.sort(key=lambda p: ("test" in p.lower(), p.count("/"), p))
    return cands[:limit]


class GitHubService:
    def __init__(self, tools):
        self.tools = {t.name: t for t in tools}

    async def call(self, name: str, **args):
        tool = self.tools.get(name)
        if tool is None:
            raise RuntimeError(f"GitHub tool '{name}' is not available")
        return await tool.ainvoke({k: v for k, v in args.items() if v is not None})

    async def call_json(self, name: str, **args):
        try:
            return parse_json("\n".join(text_parts(await self.call(name, **args))))
        except Exception as exc:
            log.info("%s failed: %s", name, exc)
            return None

    async def read_file(self, owner, repo, path, ref=None, max_chars=60000) -> str | None:
        try:
            parts = text_parts(
                await self.call("get_file_contents", owner=owner, repo=repo, path=path, **ref_args(ref))
            )
        except Exception as exc:
            log.info("read_file %s failed: %s", path, exc)
            return None
        if not parts:
            return None
        # file reads may return a status line first, then the content
        return (parts[-1] if len(parts) > 1 else parts[0])[:max_chars]

    async def read_many(self, owner, repo, paths, ref=None) -> dict[str, str]:
        sem = asyncio.Semaphore(5)

        async def one(p):
            async with sem:
                return p, await self.read_file(owner, repo, p, ref)

        return {p: t for p, t in await asyncio.gather(*(one(p) for p in paths)) if t}

    async def list_dir(self, owner, repo, path="/", ref=None) -> list[dict]:
        data = await self.call_json("get_file_contents", owner=owner, repo=repo, path=path, **ref_args(ref))
        return data if isinstance(data, list) else []

    async def walk(self, owner, repo, ref=None, max_depth=3, max_dirs=40, max_paths=300) -> list[str]:
        files, level, dirs_seen, depth = [], ["/"], 0, 0
        while level and dirs_seen < max_dirs and len(files) < max_paths and depth <= max_depth:
            batch = level[: max_dirs - dirs_seen]
            dirs_seen += len(batch)
            results = await asyncio.gather(*(self.list_dir(owner, repo, d, ref) for d in batch))
            level = []
            for entries in results:
                for e in entries:
                    p = e.get("path") or e.get("name")
                    if not p:
                        continue
                    if e.get("type") in ("dir", "tree"):
                        if p.rsplit("/", 1)[-1] not in SKIP_DIRS:
                            level.append(p)
                    else:
                        files.append(p)
            depth += 1
        return files[:max_paths]