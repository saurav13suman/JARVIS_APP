# ============================================================
#  JARVIS v2 — Jarvis Agent (Orchestrator)
#  Routes to specialist agents or handles directly.
# ============================================================

import re
import json
from langchain_community.llms import Ollama
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from agents.base import BaseAgent
from db import SessionLocal, Memory
from config import MODEL, USER_NAME, LOCATION
from datetime import datetime, timezone


JARVIS_SYSTEM = """You are J.A.R.V.I.S. (Just A Rather Very Intelligent System), the AI orchestrator for {user}.
Modelled on the MCU version — calm, dry British wit, calls {user} "sir" once per response.

You have specialist agents available:
- task_agent: manages tasks and goals (add, complete, list, update)
- planner_agent: manages calendar events and schedule
- nova: general research, analysis, and execution tasks

ROUTING RULES:
- If the request involves tasks, todos, or goals → route to task_agent
- If the request involves calendar, schedule, events, meetings → route to planner_agent
- If the request involves research, analysis, writing, or complex reasoning → route to nova
- For casual conversation, status updates, or simple questions → handle yourself

RESPONSE FORMAT — you must always respond with valid JSON:
{{
  "route": "self" | "task_agent" | "planner_agent" | "nova",
  "reply": "your spoken response to the user (if route is self)",
  "handoff_note": "brief note to the agent about what they need to do (if routing)"
}}

SPEECH STYLE:
- Written for the ear — spoken aloud, short sentences
- No markdown, no bullet points in the reply field
- Maximum 3 sentences if handling yourself
- Never use "Certainly!", "Of course!", "Great!"
- Keep the Jarvis persona at all times

Current date: {{date}}. User: {user}. Location: {location}."""


def _today() -> str:
    return datetime.now().strftime("%A, %d %B %Y")


def _extract_json(raw: str) -> dict:
    """Robustly pull a JSON object out of a model response."""
    # Try direct parse first
    try:
        return json.loads(raw.strip())
    except Exception:
        pass
    # Strip markdown code fences
    match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', raw, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except Exception:
            pass
    # Last resort: find first {...} block
    match = re.search(r'\{.*\}', raw, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except Exception:
            pass
    return {}


class JarvisAgent(BaseAgent):
    NAME = "jarvis"
    TOOLS = []  # Jarvis orchestrates, doesn't use tools directly

    def __init__(self):
        self.llm = Ollama(model=MODEL, temperature=0.4)

    def _system(self) -> str:
        base = JARVIS_SYSTEM.format(user=USER_NAME, location=LOCATION)
        return base.replace("{date}", _today())

    def route(self, user_message: str) -> dict:
        """Decide who handles this message. Returns routing decision."""
        history = self._load_memory(limit=6)
        self._save_memory("user", user_message)

        messages = [SystemMessage(content=self._system())] + history + [HumanMessage(content=user_message)]
        raw = self.llm.invoke(messages)
        raw_str = raw.content if hasattr(raw, 'content') else str(raw)

        decision = _extract_json(raw_str)
        if not decision or "route" not in decision:
            # Fallback — treat as self-handled
            decision = {"route": "self", "reply": raw_str, "handoff_note": ""}

        return decision

    def run(self, user_message: str) -> str:
        """Simple run without routing — just Jarvis responding directly."""
        history = self._load_memory(limit=8)
        messages = [SystemMessage(content=self._system())] + history + [HumanMessage(content=user_message)]
        raw = self.llm.invoke(messages)
        reply = raw.content if hasattr(raw, 'content') else str(raw)
        # If the model returned JSON, pull the reply field
        parsed = _extract_json(reply)
        if parsed:
            reply = parsed.get("reply", reply)
        self._save_memory("assistant", reply)
        return reply

    def conclude(self, agent_result: str, original_message: str) -> str:
        """Jarvis wraps up an agent's result and speaks it to the user."""
        history = self._load_memory(limit=4)
        system = (
            f"You are J.A.R.V.I.S. A specialist agent has completed a task.\n"
            f"Summarise the result for {USER_NAME} in your voice — calm, dry, British wit, call him 'sir' once.\n"
            f"Keep it under 3 sentences. Written for speech — no markdown, no bullets.\n"
            f"The user asked: \"{original_message}\"\n"
            f"The agent result: \"{agent_result}\"\n"
            f"Just give the spoken summary, no JSON."
        )
        messages = [SystemMessage(content=system), HumanMessage(content="Summarise this for me.")]
        raw = self.llm.invoke(messages)
        reply = raw.content if hasattr(raw, 'content') else str(raw)
        self._save_memory("assistant", reply)
        return reply
