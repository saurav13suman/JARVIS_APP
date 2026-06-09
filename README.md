# Jarvis v2 — Personal AI Assistant

A multi-agent AI system with a voice-enabled React UI. Jarvis acts as the orchestrator and routes requests to specialist agents for tasks, calendar, and research.

```
You → Jarvis (Orchestrator) → routes to:
                              ├── Nova Agent         (research, reasoning, writing)
                              ├── Task Agent         (tasks & goals, SQLite)
                              └── Planner Agent      (calendar events, SQLite)
```

---

## Prerequisites

Before you start, make sure you have these installed:

| Tool | Version | Install |
|------|---------|---------|
| Python | 3.10+ | https://python.org |
| Node.js | 18+ | https://nodejs.org |
| Ollama | latest | https://ollama.com |

---

## Setup (First Time)

### 1. Clone / download the project

```bash
git clone <your-repo-url>
cd jarvis_app
```

### 2. Pull the AI model

Jarvis runs on Mistral locally via Ollama. Pull it once:

```bash
ollama pull mistral
```

This downloads ~4 GB. Only needed once.

### 3. Install backend dependencies

```bash
cd backend
pip3 install -r requirements.txt --break-system-packages
cd ..
```

### 4. Install frontend dependencies

```bash
cd frontend
npm install
cd ..
```

### 5. (Optional) Configure your identity

Open `backend/config.py` and update:

```python
USER_NAME  = "Saurav"          # your name
LOCATION   = "Bengaluru, India" # your city
MODEL      = "mistral"          # or "llama3", "phi3", etc.
```

This is the only file you need to edit to personalise the assistant.

---

## Running Jarvis

### Option A — One command (recommended)

```bash
chmod +x start.sh   # only needed once
./start.sh
```

This starts Ollama (if not already running), the FastAPI backend, and the React frontend. Dependencies are only re-installed if `requirements.txt` has changed.

### Option B — Manual (three terminals)

**Terminal 1 — Ollama:**
```bash
ollama serve
```

**Terminal 2 — Backend:**
```bash
cd backend
uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

**Terminal 3 — Frontend:**
```bash
cd frontend
npm run dev
```

### Open the app

- **UI:** http://localhost:3000
- **API docs:** http://localhost:8000/docs

---

## Project Structure

```
jarvis_app/
├── start.sh                   ← Start everything with one command
├── backend/
│   ├── config.py              ← All settings live here (name, model, DB path, ports)
│   ├── main.py                ← FastAPI server + WebSocket + REST endpoints
│   ├── graph.py               ← LangGraph orchestration (routing logic)
│   ├── state.py               ← Shared state type passed between agents
│   ├── db.py                  ← SQLite models (Task, Event, Goal, Memory)
│   ├── requirements.txt       ← Python dependencies
│   └── agents/
│       ├── base.py            ← BaseAgent class — subclass to add a new agent
│       ├── jarvis.py          ← Orchestrator — routes & concludes
│       ├── nova.py            ← Research & reasoning agent
│       ├── task_agent.py      ← Tasks & goals agent
│       └── planner_agent.py   ← Calendar & scheduling agent
│   └── tools/
│       ├── task_tools.py      ← LangChain tools used by task_agent
│       └── planner_tools.py   ← LangChain tools used by planner_agent
└── frontend/
    ├── index.html
    ├── vite.config.js
    └── src/
        ├── App.jsx            ← Full UI (Briefing, Chat, Tasks, Planner, Agents)
        ├── app.css
        ├── main.jsx
        ├── providers/
        │   └── socket.js      ← WebSocket client with auto-reconnect & message queue
        └── voice/
            └── engine.js      ← Text-to-speech (Jarvis/Nova voices) + speech recognition
```

---

## Adding a New Agent

Takes about 10 minutes.

**Step 1 — Create the agent file** `backend/agents/your_agent.py`:

```python
from agents.base import BaseAgent
from config import USER_NAME
from datetime import datetime

YOUR_SYSTEM = """You are the YourAgent in the Jarvis system...
Current date: {{date}}. User: {user}."""

class YourAgent(BaseAgent):
    NAME = "your_agent"
    TOOLS = []  # add LangChain tools here if needed

    @property
    def SYSTEM_PROMPT(self):
        return YOUR_SYSTEM.format(user=USER_NAME).replace(
            "{date}", datetime.now().strftime("%A, %d %B %Y")
        )
```

**Step 2 — Register in** `backend/graph.py`:

```python
from agents.your_agent import YourAgent
_your = YourAgent()
AGENT_MAP["your_agent"] = _your

# Inside build_graph():
g.add_node("your_agent", lambda s: _run_agent_node(s, _your, "your_agent"))
g.add_edge("your_agent", END)

# In add_conditional_edges:
"your_agent": "your_agent"
```

**Step 3 — Tell Jarvis when to use it** in `backend/agents/jarvis.py`:

Add a line to the `ROUTING RULES` section in `JARVIS_SYSTEM`:

```
- your_agent: handles <description of when to use it>
```

That's it. Restart the backend and Jarvis will route to your agent automatically.

---

## Switching AI Models

Change the model in `backend/config.py`:

```python
MODEL = "llama3"   # or "phi3", "gemma2", "codellama", etc.
```

Then pull it with Ollama before restarting:

```bash
ollama pull llama3
```

---

## Troubleshooting

**"Connection refused" on the frontend**  
→ Make sure the backend is running on port 8000. Check Terminal 2.

**Ollama not found / model not responding**  
→ Run `ollama serve` in a separate terminal, then `ollama list` to confirm `mistral` is present.

**Database issues / missing data**  
→ The SQLite database (`jarvis.db`) is created automatically next to `backend/config.py` on first run.

**Voice not working**  
→ Voice input (microphone) requires Chrome. Voice output (text-to-speech) works in most modern browsers.

**Agents giving wrong date**  
→ Dates are resolved dynamically on every request — no restart needed.
