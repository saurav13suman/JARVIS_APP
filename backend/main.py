# ============================================================
#  JARVIS v2 — FastAPI Backend
#  WebSocket for real-time chat, REST for data (tasks/events)
# ============================================================

import sys, os
sys.path.insert(0, os.path.dirname(__file__))

from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
import json
from datetime import datetime

from config import USER_NAME, FRONTEND_ORIGINS
from db import init_db, get_db, Task, Event, Goal
from graph import graph
from langchain_core.messages import HumanMessage


# ── Lifespan (replaces deprecated @app.on_event) ──────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Jarvis API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=FRONTEND_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── WebSocket Chat ─────────────────────────────────────────
@app.websocket("/ws/chat")
async def chat_ws(ws: WebSocket):
    await ws.accept()
    try:
        while True:
            data = await ws.receive_text()
            try:
                payload = json.loads(data)
            except json.JSONDecodeError:
                await ws.send_text(json.dumps({"type": "error", "message": "Invalid JSON payload."}))
                continue

            user_msg = payload.get("message", "").strip()
            if not user_msg:
                continue

            await ws.send_text(json.dumps({"type": "thinking", "agent": "jarvis"}))

            result = graph.invoke({
                "messages":     [HumanMessage(content=user_msg)],
                "active_agent": "jarvis",
                "next_agent":   None,
                "context":      {},
                "user":         USER_NAME,
            })

            messages     = result.get("messages", [])
            ai_messages  = [m for m in messages if hasattr(m, 'name')]
            active_agent = result.get("context", {}).get("active_agent", "jarvis")
            final_reply  = result.get("context", {}).get("final_reply", "")

            if not final_reply:
                jarvis_msgs = [m for m in ai_messages if getattr(m, 'name', '') == 'jarvis']
                final_reply = jarvis_msgs[-1].content if jarvis_msgs else "Systems nominal, sir."
                active_agent = "jarvis"

            await ws.send_text(json.dumps({
                "type":      "reply",
                "agent":     active_agent,
                "message":   final_reply,
                "routed_to": active_agent,
            }))

    except WebSocketDisconnect:
        pass
    except Exception as e:
        try:
            await ws.send_text(json.dumps({"type": "error", "message": str(e)}))
        except Exception:
            pass


# ── Task REST endpoints ────────────────────────────────────
class TaskCreate(BaseModel):
    name:     str
    category: str = "work"
    priority: str = "medium"
    due_date: str = ""

@app.get("/api/tasks")
def list_tasks(db: Session = Depends(get_db)):
    tasks = db.query(Task).all()
    return [{"id": t.id, "name": t.name, "category": t.category,
             "priority": t.priority, "due_date": t.due_date, "done": t.done} for t in tasks]

@app.post("/api/tasks")
def create_task(body: TaskCreate, db: Session = Depends(get_db)):
    t = Task(name=body.name, category=body.category,
             priority=body.priority, due_date=body.due_date or None)
    db.add(t); db.commit(); db.refresh(t)
    return {"id": t.id, "name": t.name, "category": t.category,
            "priority": t.priority, "due_date": t.due_date, "done": t.done}

@app.patch("/api/tasks/{task_id}/toggle")
def toggle_task(task_id: int, db: Session = Depends(get_db)):
    t = db.query(Task).filter(Task.id == task_id).first()
    if not t:
        raise HTTPException(404, "Task not found")
    t.done = not t.done
    db.commit()
    return {"id": t.id, "done": t.done}

@app.delete("/api/tasks/{task_id}")
def delete_task(task_id: int, db: Session = Depends(get_db)):
    t = db.query(Task).filter(Task.id == task_id).first()
    if not t:
        raise HTTPException(404, "Task not found")
    db.delete(t); db.commit()
    return {"ok": True}


# ── Event REST endpoints ───────────────────────────────────
class EventCreate(BaseModel):
    name:     str
    date:     str
    time:     str
    duration: str = "1 hr"

@app.get("/api/events")
def list_events(date: str = "", db: Session = Depends(get_db)):
    q = db.query(Event)
    if date:
        q = q.filter(Event.date == date)
    events = q.order_by(Event.date, Event.time).all()
    return [{"id": e.id, "name": e.name, "date": e.date,
             "time": e.time, "duration": e.duration, "color": e.color} for e in events]

@app.post("/api/events")
def create_event(body: EventCreate, db: Session = Depends(get_db)):
    e = Event(name=body.name, date=body.date, time=body.time, duration=body.duration)
    db.add(e); db.commit(); db.refresh(e)
    return {"id": e.id, "name": e.name, "date": e.date,
            "time": e.time, "duration": e.duration}

@app.delete("/api/events/{event_id}")
def delete_event(event_id: int, db: Session = Depends(get_db)):
    e = db.query(Event).filter(Event.id == event_id).first()
    if not e:
        raise HTTPException(404, "Event not found")
    db.delete(e); db.commit()
    return {"ok": True}


# ── Goals REST ─────────────────────────────────────────────
class GoalUpdate(BaseModel):
    percent: int = Field(..., ge=0, le=100)

@app.get("/api/goals")
def list_goals(db: Session = Depends(get_db)):
    return [{"id": g.id, "name": g.name, "percent": g.percent}
            for g in db.query(Goal).all()]

@app.patch("/api/goals/{goal_id}")
def update_goal(goal_id: int, body: GoalUpdate, db: Session = Depends(get_db)):
    g = db.query(Goal).filter(Goal.id == goal_id).first()
    if not g:
        raise HTTPException(404, "Goal not found")
    g.percent = body.percent
    db.commit()
    return {"id": g.id, "name": g.name, "percent": g.percent}


# ── Briefing ───────────────────────────────────────────────
@app.get("/api/briefing")
async def get_briefing(db: Session = Depends(get_db)):
    tasks  = db.query(Task).filter(Task.done == False).all()
    goals  = db.query(Goal).all()
    today  = datetime.now().strftime("%Y-%m-%d")
    events = db.query(Event).filter(Event.date == today).order_by(Event.time).all()

    task_list  = ", ".join(t.name for t in tasks[:5]) or "none"
    goal_list  = ", ".join(f"{g.name} ({g.percent}%)" for g in goals)
    event_list = ", ".join(f"{e.name} at {e.time}" for e in events) or "none"

    msg = (
        f"Give {USER_NAME} his daily briefing as J.A.R.V.I.S. "
        f"Pending tasks: {task_list}. Today's events: {event_list}. Goals: {goal_list}. "
        f"3 sentences max, spoken style, dry wit, call him sir once."
    )

    result = graph.invoke({
        "messages":     [HumanMessage(content=msg)],
        "active_agent": "jarvis",
        "next_agent":   None,
        "context":      {},
        "user":         USER_NAME,
    })

    msgs = result.get("messages", [])
    jarvis_msgs = [m for m in msgs if hasattr(m, 'name') and getattr(m, 'name', '') == 'jarvis']
    reply = (jarvis_msgs[-1].content if jarvis_msgs
             else result.get("context", {}).get("reply", "Briefing unavailable."))

    return {"briefing": reply}
