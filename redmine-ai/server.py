#!/usr/bin/env python3
import json
import os
from datetime import datetime, timezone

import requests
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from redmine_agent import ask, ask_stream, REDMINE_URL, _HEADERS

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

CHAT_LOG_PATH = os.environ.get("CHAT_LOG_PATH", "/data/chat.log")


def log_chat(message, reply):
    try:
        entry = {"ts": datetime.now(timezone.utc).isoformat(), "message": message, "reply": reply}
        with open(CHAT_LOG_PATH, "a") as f:
            f.write(json.dumps(entry) + "\n")
    except OSError:
        pass


@app.get("/api/health")
def health():
    try:
        r = requests.get(f"{REDMINE_URL}/projects.json", params={"limit": 1}, headers=_HEADERS, timeout=10)
        r.raise_for_status()
        return {"ok": True, "redmine": "up", "projects_total": r.json().get("total_count")}
    except Exception as e:
        return {"ok": False, "redmine": f"unreachable: {e}"}


class ChatRequest(BaseModel):
    message: str
    history: list = []


@app.post("/api/chat")
def chat(req: ChatRequest):
    reply, new_history = ask(req.message, req.history)
    log_chat(req.message, reply)
    return {"reply": reply, "history": new_history}


@app.post("/api/chat/stream")
def chat_stream(req: ChatRequest):
    def gen():
        for event, data in ask_stream(req.message, req.history):
            yield f"event: {event}\ndata: {json.dumps(data)}\n\n"
            if event == "done":
                log_chat(req.message, data["reply"])
    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


app.mount("/", StaticFiles(directory="static", html=True), name="static")
