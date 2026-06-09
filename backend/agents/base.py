# ============================================================
#  JARVIS v2 — Base Agent
#  All agents extend this. Adding a new agent = subclass this,
#  define SYSTEM_PROMPT and TOOLS, done.
# ============================================================

from langchain_community.llms import Ollama
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain.agents import create_tool_calling_agent, AgentExecutor
from db import SessionLocal, Memory
from config import MODEL
from datetime import datetime, timezone


class BaseAgent:
    NAME: str = "base"
    SYSTEM_PROMPT: str = ""
    TOOLS: list = []

    def __init__(self):
        self.llm = Ollama(model=MODEL, temperature=0.7)
        self._executor = None

    def _get_executor(self):
        if self._executor is not None:
            return self._executor
        if not self.TOOLS:
            return None
        prompt = ChatPromptTemplate.from_messages([
            ("system", self.SYSTEM_PROMPT),
            MessagesPlaceholder("chat_history"),
            ("human", "{input}"),
            MessagesPlaceholder("agent_scratchpad"),
        ])
        agent = create_tool_calling_agent(self.llm, self.TOOLS, prompt)
        self._executor = AgentExecutor(agent=agent, tools=self.TOOLS, verbose=True)
        return self._executor

    def _load_memory(self, limit: int = 10) -> list:
        db = SessionLocal()
        try:
            rows = (db.query(Memory)
                      .filter(Memory.agent == self.NAME)
                      .order_by(Memory.timestamp.desc())
                      .limit(limit)
                      .all())
            rows.reverse()
            return [
                HumanMessage(content=r.content) if r.role == "user"
                else AIMessage(content=r.content)
                for r in rows
            ]
        finally:
            db.close()

    def _save_memory(self, role: str, content: str):
        db = SessionLocal()
        try:
            db.add(Memory(agent=self.NAME, role=role, content=content,
                          timestamp=datetime.now(timezone.utc)))
            db.commit()
        finally:
            db.close()

    def run(self, user_message: str) -> str:
        history = self._load_memory()
        self._save_memory("user", user_message)

        executor = self._get_executor()
        if executor:
            result = executor.invoke({
                "input": user_message,
                "chat_history": history,
            })
            reply = result.get("output", "")
        else:
            # No tools — simple LLM call
            messages = [SystemMessage(content=self.SYSTEM_PROMPT)] + history + [HumanMessage(content=user_message)]
            raw = self.llm.invoke(messages)
            reply = raw if isinstance(raw, str) else str(raw)

        self._save_memory("assistant", reply)
        return reply
