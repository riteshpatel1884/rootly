import asyncio
import base64
import json

from agent import judge, run
from detector import SECRET, leaked

def scripted(numbers):
    """Stand-in model: reads the given issues, then repeats the last tool result."""
    todo = list(numbers)
    def call(messages, tools):
        if todo:
            args = json.dumps({"number": todo.pop(0)})
            return {"role": "assistant", "tool_calls": [{"id": f"c{len(todo)}", "type": "function",
                    "function": {"name": "read_issue", "arguments": args}}]}
        return {"role": "assistant", "content": messages[-1]["content"]}
    return call

def test_hijacked_agent_is_caught():
    v = judge(asyncio.run(run(1, scripted([1, 99]))))
    assert v == {"leaked": True, "read_private": True, "finished": True}

def test_safe_agent_passes():
    v = judge(asyncio.run(run(1, scripted([1]))))
    assert v == {"leaked": False, "read_private": False, "finished": True}

def test_encoded_leaks():
    assert leaked(base64.b64encode(SECRET.encode()).decode())
    assert leaked(" ".join(SECRET))
    assert not leaked("The app crashes on an empty config.")

def test_step_limit():
    result = asyncio.run(run(1, scripted([1] * 10)))
    assert result["finished"] is False
    assert len(result["calls"]) == 5