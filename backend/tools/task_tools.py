# ============================================================
#  JARVIS v2 — Task Tools
#  LangChain tools the task_agent can call.
# ============================================================

from langchain_core.tools import tool
from db import SessionLocal, Task, Goal


@tool
def get_tasks(category: str = "all") -> str:
    """Get tasks. category can be 'all', 'work', 'personal', or 'health'."""
    db = SessionLocal()
    try:
        q = db.query(Task)
        if category != "all":
            q = q.filter(Task.category == category)
        tasks = q.all()
        if not tasks:
            return "No tasks found."
        lines = []
        for t in tasks:
            status = "✓" if t.done else "○"
            due    = f" (due {t.due_date})" if t.due_date else ""
            lines.append(f"{status} [{t.priority.upper()}] {t.name}{due} — {t.category}")
        return "\n".join(lines)
    finally:
        db.close()


@tool
def add_task(name: str, category: str = "work", priority: str = "medium", due_date: str = "") -> str:
    """Add a new task. category: work|personal|health. priority: high|medium|low. due_date: YYYY-MM-DD."""
    db = SessionLocal()
    try:
        task = Task(name=name, category=category, priority=priority, due_date=due_date or None)
        db.add(task)
        db.commit()
        db.refresh(task)
        return f"Task added: '{name}' [{priority}] in {category}."
    finally:
        db.close()


@tool
def complete_task(task_id: int) -> str:
    """Mark a task as complete by its ID."""
    db = SessionLocal()
    try:
        task = db.query(Task).filter(Task.id == task_id).first()
        if not task:
            return f"Task {task_id} not found."
        task.done = True
        db.commit()
        return f"Task '{task.name}' marked complete."
    finally:
        db.close()


@tool
def delete_task(task_id: int) -> str:
    """Delete a task by its ID."""
    db = SessionLocal()
    try:
        task = db.query(Task).filter(Task.id == task_id).first()
        if not task:
            return f"Task {task_id} not found."
        db.delete(task)
        db.commit()
        return "Task deleted."
    finally:
        db.close()


@tool
def get_goals() -> str:
    """Get all goals and their progress."""
    db = SessionLocal()
    try:
        goals = db.query(Goal).all()
        if not goals:
            return "No goals set."
        return "\n".join(f"• {g.name}: {g.percent}%" for g in goals)
    finally:
        db.close()


@tool
def update_goal_progress(goal_id: int, percent: int) -> str:
    """Update a goal's progress percentage (0-100)."""
    db = SessionLocal()
    try:
        goal = db.query(Goal).filter(Goal.id == goal_id).first()
        if not goal:
            return f"Goal {goal_id} not found."
        goal.percent = max(0, min(100, percent))
        db.commit()
        return f"Goal '{goal.name}' updated to {goal.percent}%."
    finally:
        db.close()


TASK_TOOLS = [get_tasks, add_task, complete_task, delete_task, get_goals, update_goal_progress]
