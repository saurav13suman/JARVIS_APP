# ============================================================
#  JARVIS v2 — Shared LangGraph State
#  All agents read/write this state as messages pass through
#  the graph. Adding a new agent = add it to AgentState.
# ============================================================

from typing import Annotated, Literal
from typing_extensions import TypedDict
from langgraph.graph.message import add_messages


AgentName = Literal["jarvis", "nova", "task_agent", "planner_agent"]


class AgentState(TypedDict):
    # Conversation history — append-only via add_messages reducer
    messages: Annotated[list, add_messages]

    # Which agent is currently active
    active_agent: AgentName

    # Which agent Jarvis decided should handle this turn
    next_agent: AgentName | None

    # Metadata passed between agents
    context: dict

    # User identity
    user: str
