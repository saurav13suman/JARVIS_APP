# ============================================================
#  JARVIS v2 — Planner Tools
# ============================================================

from langchain_core.tools import tool
from db import SessionLocal, Event
from datetime import date


@tool
def get_events(date_str: str = "") -> str:
    """Get events for a date (YYYY-MM-DD). Defaults to today."""
    if not date_str:
        date_str = date.today().isoformat()
    db = SessionLocal()
    try:
        events = db.query(Event).filter(Event.date == date_str).order_by(Event.time).all()
        if not events:
            return f"No events on {date_str}."
        return "\n".join(f"• {e.time} — {e.name} ({e.duration})" for e in events)
    finally:
        db.close()


@tool
def add_event(name: str, date_str: str, time_str: str, duration: str = "1 hr") -> str:
    """Add a calendar event. date_str: YYYY-MM-DD. time_str: HH:MM."""
    db = SessionLocal()
    try:
        event = Event(name=name, date=date_str, time=time_str, duration=duration)
        db.add(event)
        db.commit()
        return f"Event '{name}' added on {date_str} at {time_str}."
    finally:
        db.close()


@tool
def delete_event(event_id: int) -> str:
    """Delete an event by ID."""
    db = SessionLocal()
    try:
        event = db.query(Event).filter(Event.id == event_id).first()
        if not event:
            return f"Event {event_id} not found."
        db.delete(event)
        db.commit()
        return "Event deleted."
    finally:
        db.close()


@tool
def get_weekly_schedule() -> str:
    """Get events for the next 7 days."""
    from datetime import timedelta
    db = SessionLocal()
    try:
        today = date.today()
        dates = [(today + timedelta(days=i)).isoformat() for i in range(7)]
        events = db.query(Event).filter(Event.date.in_(dates)).order_by(Event.date, Event.time).all()
        if not events:
            return "No events in the next 7 days."
        lines = []
        current_date = None
        for e in events:
            if e.date != current_date:
                current_date = e.date
                lines.append(f"\n{e.date}:")
            lines.append(f"  • {e.time} — {e.name} ({e.duration})")
        return "\n".join(lines).strip()
    finally:
        db.close()


PLANNER_TOOLS = [get_events, add_event, delete_event, get_weekly_schedule]
