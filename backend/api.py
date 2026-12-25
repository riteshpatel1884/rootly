"""Web server for the research agent. Keep next to agent.py."""
import json
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from agent import app as graph

app = FastAPI()

class Ask(BaseModel):
    question: str = Field(min_length=3, max_length=300)

@app.post("/research")
def research(body: Ask):
    def events():
        state = {}
        try:
            for update in graph.stream({"question": body.question}, stream_mode="updates"):
                for step, data in update.items():
                    state.update(data)
                    if step == "plan":
                        note = f"{len(state['subs'])} sub-questions"
                    elif step == "research":
                        last = state["sections"][-1]
                        note = f"{last['question']} ({len(last['claims'])} verified)"
                    else:
                        note = "Done"
                    yield json.dumps({"step": step, "note": note}) + "\n"
            yield json.dumps({"sections": state["sections"], "score": state["first_score"]}) + "\n"
        except Exception as e:
            print(repr(e))
            yield json.dumps({"error": f"{type(e).__name__}. Check the backend terminal."}) + "\n"
    return StreamingResponse(events(), media_type="application/x-ndjson")