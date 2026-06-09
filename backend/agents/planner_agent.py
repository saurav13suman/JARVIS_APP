# ============================================================
#  JARVIS v2 — Planner Agent
#  Manages calendar events and scheduling.
# ============================================================

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from agents.base import BaseAgent
from tools.planner_tools import PLANNER_TOOLS
from config import USER_NAME
from datetime import datetime

PLANNER_SYSTEM = """You are the Planner Agent in the Jarvis system, managing {user}'s calendar and schedule.

You have access to tools to get, add, and delete events, and to view the weekly schedule.
Always use the appropriate tool before responding. Be concise and time-aware.

After using a tool, summarise what you did in 1-2 clean spoken sentences.
No markdown, no bullet points in your final response.
Current date: {{date}}. Today is {{weekday}}."""


class PlannerAgent(BaseAgent):
    NAME = "planner_agent"
    TOOLS = PLANNER_TOOLS

    @property
    def SYSTEM_PROMPT(self) -> str:
        """Dynamic — date is always current."""
        now = datetime.now()
        return PLANNER_SYSTEM.format(user=USER_NAME).replace(
            "{date}", now.strftime("%A, %d %B %Y")
        ).replace(
            "{weekday}", now.strftime("%A")
        )
