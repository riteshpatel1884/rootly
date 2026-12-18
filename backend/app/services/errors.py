"""Helpers for turning exceptions (including anyio/asyncio ExceptionGroups) into readable text."""


def _leaves(exc: BaseException) -> list[BaseException]:
    children = getattr(exc, "exceptions", None)  # ExceptionGroup / BaseExceptionGroup
    if children:
        out: list[BaseException] = []
        for child in children:
            out.extend(_leaves(child))
        return out
    return [exc]


def describe_exc(exc: BaseException, limit: int = 400) -> str:
    """'ExceptionGroup' on its own tells you nothing; this returns the real underlying errors.

    The GitHub MCP client runs inside anyio task groups, so any HTTP/auth/timeout failure
    surfaces as ExceptionGroup("unhandled errors in a TaskGroup", [...]). We unwrap it here.
    """
    parts, seen = [], set()
    for leaf in _leaves(exc):
        text = f"{type(leaf).__name__}: {leaf}".strip().rstrip(":")
        if text not in seen:
            seen.add(text)
            parts.append(text)
    return "; ".join(parts)[:limit]