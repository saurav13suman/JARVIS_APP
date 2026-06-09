# ============================================================
#  JARVIS v2 — LangGraph Orchestration Graph
#
#  Flow:
#    user_input → jarvis_node (routes) → agent_node → jarvis_conclude → END
#                                      ↘ (if self) → END directly
#
#  Adding a new agent: add it to AGENT_MAP and the conditional edges.
# ============================================================

import sys, os
sys.path.insert(0, os.path.dirname(__file__))

from langgraph.graph import StateGraph, END
from state import AgentState
from agents.jarvis import JarvisAgent
from agents.nova import NovaAgent
from agents.task_agent import TaskAgent
from agents.planner_agent import PlannerAgent
from langchain_core.messages import AIMessage, HumanMessage

# ── Instantiate agents (singletons) ───────────────────────────────────────
_jarvis  = JarvisAgent()
_nova    = NovaAgent()
_task    = TaskAgent()
_planner = PlannerAgent()

AGENT_MAP = {
    "nova":          _nova,
    "task_agent":    _task,
    "planner_agent": _planner,
}

# ── Node functions ─────────────────────────────────────────────────────────

def jarvis_node(state: AgentState) -> AgentState:
    """Jarvis receives the message and decides routing."""
    last_msg = state["messages"][-1].content
    decision = _jarvis.route(last_msg)

    route = decision.get("route", "self")
    reply = decision.get("reply", "")
    handoff = decision.get("handoff_note", "")

    if route == "self":
        return {
            **state,
            "active_agent": "jarvis",
            "next_agent": None,
            "context": {"reply": reply},
        }
    else:
        return {
            **state,
            "active_agent": "jarvis",
            "next_agent": route,
            "context": {"handoff_note": handoff, "original_message": last_msg},
        }


def route_decision(state: AgentState) -> str:
    """LangGraph conditional edge — which node goes next."""
    next_agent = state.get("next_agent")
    if next_agent and next_agent in AGENT_MAP:
        return next_agent
    return "respond"


def respond_node(state: AgentState) -> AgentState:
    """Jarvis handled it himself — emit the reply."""
    reply = state["context"].get("reply", "")
    return {
        **state,
        "messages": state["messages"] + [AIMessage(content=reply, name="jarvis")],
    }


def nova_node(state: AgentState) -> AgentState:
    return _run_agent_node(state, _nova, "nova")


def task_agent_node(state: AgentState) -> AgentState:
    return _run_agent_node(state, _task, "task_agent")


def planner_agent_node(state: AgentState) -> AgentState:
    return _run_agent_node(state, _planner, "planner_agent")


def _run_agent_node(state: AgentState, agent, agent_name: str) -> AgentState:
    """Generic agent execution + Jarvis conclude."""
    msg = state["context"].get("original_message", state["messages"][-1].content)
    handoff = state["context"].get("handoff_note", "")
    full_msg = f"{handoff}\n\nUser request: {msg}" if handoff else msg

    agent_result = agent.run(full_msg)

    # Jarvis wraps the result
    final_reply = _jarvis.conclude(agent_result, msg)

    return {
        **state,
        "active_agent": agent_name,
        "messages": state["messages"] + [
            AIMessage(content=agent_result, name=agent_name),
            AIMessage(content=final_reply, name="jarvis"),
        ],
        "context": {
            **state["context"],
            "agent_result": agent_result,
            "final_reply": final_reply,
            "active_agent": agent_name,
        },
    }


# ── Build graph ────────────────────────────────────────────────────────────

def build_graph():
    g = StateGraph(AgentState)

    g.add_node("jarvis",         jarvis_node)
    g.add_node("respond",        respond_node)
    g.add_node("nova",           nova_node)
    g.add_node("task_agent",     task_agent_node)
    g.add_node("planner_agent",  planner_agent_node)

    g.set_entry_point("jarvis")

    g.add_conditional_edges("jarvis", route_decision, {
        "respond":       "respond",
        "nova":          "nova",
        "task_agent":    "task_agent",
        "planner_agent": "planner_agent",
    })

    g.add_edge("respond",       END)
    g.add_edge("nova",          END)
    g.add_edge("task_agent",    END)
    g.add_edge("planner_agent", END)

    return g.compile()


graph = build_graph()
