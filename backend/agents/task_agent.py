# ============================================================
#  JARVIS v2 — Task Agent
#  Manages tasks and goals using tools.
# ============================================================

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from agents.base import BaseAgent
from tools.task_tools import TASK_TOOLS
from config import USER_NAME
from datetime import datetime

TASK_SYSTEM = """You are the Task Agent in the Jarvis system, managing {user}'s tasks and goals.

You have access to tools to get, add, complete, and delete tasks, and to manage goals.
Always use the appropriate tool before responding. Be concise and action-oriented.

After using a tool, summarise what you did in 1-2 clean spoken sentences.
No markdown, no bullet points in your final response.
Current date: {{date}}."""


class TaskAgent(BaseAgent):
    NAME = "task_agent"
    TOOLS = TASK_TOOLS

    @property
    def SYSTEM_PROMPT(self) -> str:
        """Dynamic — date is always current."""
        return TASK_SYSTEM.format(user=USER_NAME).replace(
            "{date}", datetime.now().strftime("%A, %d %B %Y")
        )
