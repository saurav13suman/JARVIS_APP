import { useState, useEffect, useRef } from 'react';
import { connectWS, sendMessage, onMessage } from './providers/socket.js';
import { speak, stopSpeaking, listen, voiceSupported } from './voice/engine.js';
import './app.css';

const AGENT_META = {
  jarvis:        { label: 'Jarvis',   color: '#4a9eff', initial: 'J' },
  nova:          { label: 'Nova',     color: '#f59e0b', initial: 'N' },
  task_agent:    { label: 'Task',     color: '#00d4aa', initial: 'T' },
  planner_agent: { label: 'Planner', color: '#a855f7', initial: 'P' },
};

// ── API helpers ────────────────────────────────────────────
async function apiFetch(url, options = {}) {
  const base = 'http://localhost:8000';
  const res = await fetch(`${base}${url}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  });
  if (!res.ok) {
    const text = await res.text().catch(() => res.statusText);
    throw new Error(`API error ${res.status}: ${text}`);
  }
  return res.json();
}

const api = {
  get:    (url)       => apiFetch(url),
  post:   (url, body) => apiFetch(url, { method: 'POST',   body: JSON.stringify(body) }),
  patch:  (url, body) => apiFetch(url, { method: 'PATCH',  body: JSON.stringify(body) }),
  delete: (url)       => apiFetch(url, { method: 'DELETE' }),
};

// ── Small reusable components ──────────────────────────────
function ErrorBanner({ message, onDismiss }) {
  if (!message) return null;
  return (
    <div className="error-banner" onClick={onDismiss}>
      ⚠ {message} <span className="dismiss">✕</span>
    </div>
  );
}

export default function App() {
  const [panel,        setPanel]        = useState('briefing');
  const [messages,     setMessages]     = useState([{
    role: 'jarvis', agent: 'jarvis',
    text: 'Ready when you are, sir. What do you need?',
    time: new Date(),
  }]);
  const [input,        setInput]        = useState('');
  const [thinking,     setThinking]     = useState(false);
  const [activeAgent,  setActiveAgent]  = useState(null);
  const [voiceOn,      setVoiceOn]      = useState(true);
  const [micState,     setMicState]     = useState('idle');
  const [tasks,        setTasks]        = useState([]);
  const [events,       setEvents]       = useState([]);
  const [goals,        setGoals]        = useState([]);
  const [briefing,     setBriefing]     = useState('');
  const [briefingLoading, setBriefingLoading] = useState(false);
  const [selectedDate, setSelectedDate] = useState(new Date().toISOString().split('T')[0]);
  const [calDate,      setCalDate]      = useState(new Date());
  const [addTaskForm,  setAddTaskForm]  = useState(false);
  const [newTask,      setNewTask]      = useState({ name: '', category: 'work', priority: 'medium', due_date: '' });
  const [addEventForm, setAddEventForm] = useState(false);
  const [newEvent,     setNewEvent]     = useState({ name: '', time: '09:00', duration: '1 hr' });
  const [taskCat,      setTaskCat]      = useState('all');
  const [apiError,     setApiError]     = useState('');

  const stopListeningRef = useRef(null);
  const messagesEndRef   = useRef(null);

  // ── Init ─────────────────────────────────────────────────
  useEffect(() => {
    connectWS();
    const unsub = onMessage(handleWsMessage);
    loadAll();
    setTimeout(() => {
      if (voiceOn && voiceSupported.output)
        speak("Good morning, sir. All systems online.", 'jarvis');
    }, 1000);
    return unsub;
  }, []);

  useEffect(() => { messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' }); }, [messages]);
  useEffect(() => { loadEvents(selectedDate); }, [selectedDate]);

  // ── Error helper ─────────────────────────────────────────
  function showError(msg) {
    setApiError(msg);
    setTimeout(() => setApiError(''), 5000);
  }

  // ── WS handler ───────────────────────────────────────────
  function handleWsMessage(data) {
    if (data.type === 'thinking') {
      setThinking(true);
      setActiveAgent(data.agent);
    } else if (data.type === 'reply') {
      setThinking(false);
      setActiveAgent(null);
      const agent = data.routed_to || data.agent || 'jarvis';
      setMessages(m => [...m, { role: agent, agent, text: data.message, time: new Date() }]);
      if (voiceOn && voiceSupported.output) {
        setMicState('speaking');
        speak(data.message, agent, { onEnd: () => setMicState('idle') });
      }
      if (agent === 'task_agent')    loadTasks();
      if (agent === 'planner_agent') loadEvents(selectedDate);
    } else if (data.type === 'error') {
      setThinking(false);
      setMessages(m => [...m, { role: 'jarvis', agent: 'jarvis', text: `Systems error, sir: ${data.message}`, time: new Date() }]);
    }
  }

  // ── Data loaders ─────────────────────────────────────────
  function loadAll() { loadTasks(); loadGoals(); loadEvents(selectedDate); }

  async function loadTasks()       { try { setTasks(await api.get('/api/tasks')); }      catch (e) { showError(e.message); } }
  async function loadGoals()       { try { setGoals(await api.get('/api/goals')); }      catch (e) { showError(e.message); } }
  async function loadEvents(date)  { try { setEvents(await api.get(`/api/events?date=${date}`)); } catch (e) { showError(e.message); } }

  // ── Chat ─────────────────────────────────────────────────
  function send(text) {
    const msg = text ?? input.trim();
    if (!msg || thinking) return;
    setInput('');
    setMessages(m => [...m, { role: 'user', agent: 'user', text: msg, time: new Date() }]);
    sendMessage(msg);
  }

  function handleKey(e) {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(); }
  }

  function toggleMic() {
    if (micState === 'listening') {
      stopListeningRef.current?.();
      setMicState('idle');
      return;
    }
    stopSpeaking();
    setMicState('listening');
    stopListeningRef.current = listen({
      onResult: (t) => { setMicState('idle'); send(t); },
      onEnd:    ()  => setMicState('idle'),
      onError:  ()  => setMicState('idle'),
    });
  }

  // ── Tasks ─────────────────────────────────────────────────
  async function addTask() {
    if (!newTask.name.trim()) return;
    try {
      await api.post('/api/tasks', newTask);
      setNewTask({ name: '', category: 'work', priority: 'medium', due_date: '' });
      setAddTaskForm(false);
      loadTasks();
    } catch (e) { showError(e.message); }
  }

  async function toggleTask(id) {
    try { await api.patch(`/api/tasks/${id}/toggle`, {}); loadTasks(); }
    catch (e) { showError(e.message); }
  }

  async function deleteTask(id) {
    try { await api.delete(`/api/tasks/${id}`); loadTasks(); }
    catch (e) { showError(e.message); }
  }

  // ── Events ────────────────────────────────────────────────
  async function addEvent() {
    if (!newEvent.name.trim()) return;
    try {
      await api.post('/api/events', { ...newEvent, date: selectedDate });
      setNewEvent({ name: '', time: '09:00', duration: '1 hr' });
      setAddEventForm(false);
      loadEvents(selectedDate);
    } catch (e) { showError(e.message); }
  }

  async function deleteEvent(id) {
    try { await api.delete(`/api/events/${id}`); loadEvents(selectedDate); }
    catch (e) { showError(e.message); }
  }

  // ── Briefing ──────────────────────────────────────────────
  async function loadBriefing() {
    setBriefingLoading(true);
    try {
      const data = await api.get('/api/briefing');
      setBriefing(data.briefing || '');
      if (voiceOn && voiceSupported.output) speak(data.briefing, 'jarvis');
    } catch (e) {
      showError(e.message);
    } finally {
      setBriefingLoading(false);
    }
  }

  // ── Calendar helpers ──────────────────────────────────────
  function calDays() {
    const y = calDate.getFullYear(), m = calDate.getMonth();
    const first = new Date(y, m, 1).getDay();
    const days  = new Date(y, m + 1, 0).getDate();
    const prev  = new Date(y, m, 0).getDate();
    const cells = [];
    for (let i = 0; i < first; i++)   cells.push({ day: prev - first + 1 + i, other: true });
    for (let d = 1; d <= days; d++)   cells.push({ day: d, date: `${y}-${String(m+1).padStart(2,'0')}-${String(d).padStart(2,'0')}` });
    const rem = 42 - cells.length;
    for (let d = 1; d <= rem; d++)    cells.push({ day: d, other: true });
    return cells;
  }

  const filteredTasks = taskCat === 'all' ? tasks : tasks.filter(t => t.category === taskCat);
  const today    = new Date().toISOString().split('T')[0];
  const greeting = new Date().getHours() < 12 ? 'morning' : new Date().getHours() < 17 ? 'afternoon' : 'evening';

  return (
    <div className="app">
      {/* ERROR BANNER */}
      <ErrorBanner message={apiError} onDismiss={() => setApiError('')} />

      {/* TOPBAR */}
      <div className="topbar">
        <div className="logo"><div className="logo-dot" /><span>JARVIS</span></div>
        <div className="agent-status">
          {activeAgent
            ? <><span className="thinking-dot" />{AGENT_META[activeAgent]?.label || activeAgent} thinking…</>
            : <><span className="online-dot" />All systems online</>}
        </div>
        <div className="clock">{new Date().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })}</div>
      </div>

      <div className="main">
        {/* SIDEBAR */}
        <div className="sidebar">
          {[
            { id: 'briefing', icon: '⬛', label: 'Briefing' },
            { id: 'chat',     icon: '💬', label: 'Chat'     },
            { id: 'agents',   icon: '🔗', label: 'Agents'   },
            { id: 'tasks',    icon: '✓',  label: 'Tasks'    },
            { id: 'planner',  icon: '📅', label: 'Planner'  },
          ].map(({ id, icon, label }) => (
            <button key={id} className={`nav-btn ${panel === id ? 'active' : ''}`}
              onClick={() => setPanel(id)} title={label}>
              {icon}
            </button>
          ))}
        </div>

        {/* CONTENT */}
        <div className="content">

          {/* ── BRIEFING ─────────────────────── */}
          {panel === 'briefing' && (
            <div className="panel">
              <div className="panel-header">◈ DAILY BRIEFING</div>
              <div className="briefing-grid">
                <div className="card span3">
                  <div className="greeting">Good {greeting}, <span className="accent2">Saurav.</span></div>
                  <div className="greeting-sub">{new Date().toLocaleDateString('en-IN', { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' })} · Bengaluru, India</div>
                  <button className="primary-btn" onClick={loadBriefing} disabled={briefingLoading}>
                    {briefingLoading ? '◌ Generating…' : '✦ Generate AI Briefing'}
                  </button>
                  {briefing && <div className="briefing-text">{briefing}</div>}
                </div>
                <div className="card stat-card">
                  <div className="stat-label">TASKS</div>
                  <div className="stat-val">{tasks.length}</div>
                  <div className="stat-sub">{tasks.filter(t => t.done).length} done · {tasks.filter(t => !t.done).length} pending</div>
                </div>
                <div className="card stat-card">
                  <div className="stat-label">TODAY'S EVENTS</div>
                  <div className="stat-val">{events.length}</div>
                  <div className="stat-sub">{events[0] ? `Next: ${events[0].name} ${events[0].time}` : 'Clear schedule'}</div>
                </div>
                <div className="card stat-card">
                  <div className="stat-label">ACTIVE AGENTS</div>
                  <div className="stat-val">4</div>
                  <div className="stat-sub">Jarvis · Nova · Task · Planner</div>
                </div>
                <div className="card span2">
                  <div className="stat-label">PENDING TASKS</div>
                  <div className="mini-tasks">
                    {tasks.filter(t => !t.done).slice(0, 4).map(t => (
                      <div key={t.id} className="mini-task">
                        <div className={`mini-dot ${t.priority}`} />
                        <span>{t.name}</span>
                      </div>
                    ))}
                    {tasks.filter(t => !t.done).length === 0 && <span className="muted">All clear.</span>}
                  </div>
                </div>
                <div className="card">
                  <div className="stat-label">GOAL PROGRESS</div>
                  {goals.map(g => (
                    <div key={g.id} className="goal-row">
                      <div className="goal-top"><span>{g.name}</span><span className="accent">{g.percent}%</span></div>
                      <div className="goal-bar"><div className="goal-fill" style={{ width: `${g.percent}%` }} /></div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* ── CHAT ─────────────────────────── */}
          {panel === 'chat' && (
            <div className="panel chat-panel">
              <div className="panel-header">💬 CHAT WITH JARVIS</div>
              <div className="messages">
                {messages.map((m, i) => {
                  const meta   = AGENT_META[m.agent] || AGENT_META.jarvis;
                  const isUser = m.role === 'user';
                  return (
                    <div key={i} className={`msg ${isUser ? 'user' : 'ai'}`}>
                      {!isUser && (
                        <div className="avatar" style={{ background: `${meta.color}22`, color: meta.color, border: `1px solid ${meta.color}44` }}>
                          {meta.initial}
                        </div>
                      )}
                      <div>
                        {!isUser && m.agent !== 'jarvis' && (
                          <div className="agent-label" style={{ color: meta.color }}>{meta.label}</div>
                        )}
                        <div className={`bubble ${isUser ? 'user-bubble' : ''}`}>{m.text}</div>
                        <div className="msg-time">
                          {m.time instanceof Date
                            ? m.time.toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })
                            : ''}
                        </div>
                      </div>
                      {isUser && <div className="avatar user-av">S</div>}
                    </div>
                  );
                })}
                {thinking && (
                  <div className="msg ai">
                    <div className="avatar" style={{ background: `${AGENT_META[activeAgent]?.color || '#4a9eff'}22`, color: AGENT_META[activeAgent]?.color || '#4a9eff', border: `1px solid ${AGENT_META[activeAgent]?.color || '#4a9eff'}44` }}>
                      {AGENT_META[activeAgent]?.initial || 'J'}
                    </div>
                    <div className="bubble"><span className="dots"><span /><span /><span /></span></div>
                  </div>
                )}
                <div ref={messagesEndRef} />
              </div>
              <div className="chat-input-row">
                <button className={`mic-btn ${micState}`} onClick={toggleMic} title="Voice input">🎤</button>
                <textarea
                  className="chat-input"
                  value={input}
                  onChange={e => setInput(e.target.value)}
                  onKeyDown={handleKey}
                  placeholder="Message Jarvis… or say 'nova, research this'"
                  rows={1}
                />
                <button className="voice-toggle" onClick={() => { setVoiceOn(!voiceOn); if (voiceOn) stopSpeaking(); }} title="Toggle voice">
                  {voiceOn ? '🔊' : '🔇'}
                </button>
                <button className="send-btn" onClick={() => send()} disabled={thinking}>➤</button>
              </div>
            </div>
          )}

          {/* ── AGENT GRAPH ──────────────────── */}
          {panel === 'agents' && (
            <div className="panel">
              <div className="panel-header">🔗 AGENT NETWORK</div>
              <div className="agent-graph">
                <div className="graph-center">
                  <div className="agent-node central">
                    <div className="node-ring" />
                    <div className="node-avatar" style={{ background: '#4a9eff22', color: '#4a9eff', border: '2px solid #4a9eff66' }}>J</div>
                    <div className="node-label">Jarvis</div>
                    <div className="node-sub">Orchestrator</div>
                  </div>
                </div>
                <div className="graph-agents">
                  {[
                    { name: 'Nova',    initial: 'N', color: '#f59e0b', role: 'Research & Reasoning', status: 'online'   },
                    { name: 'Task',    initial: 'T', color: '#00d4aa', role: 'Tasks & Goals',         status: 'online'   },
                    { name: 'Planner', initial: 'P', color: '#a855f7', role: 'Calendar & Scheduling', status: 'online'   },
                    { name: 'Future',  initial: '+', color: '#4a5568', role: 'Add new agent',          status: 'pending'  },
                  ].map(a => (
                    <div key={a.name} className="agent-card">
                      <div className="node-avatar sm" style={{ background: `${a.color}22`, color: a.color, border: `1px solid ${a.color}44` }}>{a.initial}</div>
                      <div>
                        <div className="node-label">{a.name}</div>
                        <div className="node-sub">{a.role}</div>
                        <div className={`node-status ${a.status}`}>{a.status}</div>
                      </div>
                    </div>
                  ))}
                </div>
                <div className="graph-info">
                  <div className="info-card">
                    <div className="stat-label">HOW IT WORKS</div>
                    <div className="info-text">
                      Every message goes to Jarvis first. He decides which agent handles it and routes accordingly.
                      Task requests go to Task Agent. Calendar requests go to Planner. Complex reasoning goes to Nova.
                      Jarvis always speaks the final response back to you.
                    </div>
                  </div>
                  <div className="info-card">
                    <div className="stat-label">ADDING AN AGENT</div>
                    <div className="info-text">
                      Create <code>backend/agents/your_agent.py</code>, subclass BaseAgent, define SYSTEM_PROMPT and TOOLS.
                      Register in <code>backend/graph.py</code>. That's it — Jarvis will route to it automatically.
                    </div>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* ── TASKS ────────────────────────── */}
          {panel === 'tasks' && (
            <div className="panel tasks-panel">
              <div className="panel-header">✓ TASKS & GOALS</div>
              <div className="tasks-layout">
                <div className="tasks-sidebar">
                  {['all', 'work', 'personal', 'health'].map(cat => (
                    <button key={cat} className={`cat-btn ${taskCat === cat ? 'active' : ''}`} onClick={() => setTaskCat(cat)}>
                      {cat.charAt(0).toUpperCase() + cat.slice(1)}
                      <span className="cat-count">{cat === 'all' ? tasks.length : tasks.filter(t => t.category === cat).length}</span>
                    </button>
                  ))}
                </div>
                <div className="tasks-main">
                  <div className="tasks-header">
                    <div className="section-title">{taskCat === 'all' ? 'All' : taskCat.charAt(0).toUpperCase() + taskCat.slice(1)} Tasks</div>
                    <button className="secondary-btn" onClick={() => setAddTaskForm(!addTaskForm)}>+ Add Task</button>
                  </div>
                  {addTaskForm && (
                    <div className="add-task-form">
                      <input className="fi" placeholder="Task name…" value={newTask.name} onChange={e => setNewTask({ ...newTask, name: e.target.value })} />
                      <div className="form-row">
                        <select className="fs" value={newTask.category} onChange={e => setNewTask({ ...newTask, category: e.target.value })}>
                          <option value="work">Work</option>
                          <option value="personal">Personal</option>
                          <option value="health">Health</option>
                        </select>
                        <select className="fs" value={newTask.priority} onChange={e => setNewTask({ ...newTask, priority: e.target.value })}>
                          <option value="high">High</option>
                          <option value="medium">Medium</option>
                          <option value="low">Low</option>
                        </select>
                        <input className="fi" type="date" value={newTask.due_date} onChange={e => setNewTask({ ...newTask, due_date: e.target.value })} style={{ flex: 'none', width: 140 }} />
                        <button className="primary-btn sm" onClick={addTask}>Save</button>
                      </div>
                    </div>
                  )}
                  {filteredTasks.map(t => (
                    <div key={t.id} className={`task-item ${t.done ? 'done' : ''}`}>
                      <div className="checkbox" onClick={() => toggleTask(t.id)}>{t.done ? '✓' : ''}</div>
                      <div className="task-body">
                        <div className="task-name">{t.name}</div>
                        <div className="task-meta">
                          <span className={`tag ${t.category}`}>{t.category}</span>
                          {t.due_date && <span className="due">{t.due_date}</span>}
                        </div>
                      </div>
                      <div className={`priority-dot ${t.priority}`} />
                      <button className="del-btn" onClick={() => deleteTask(t.id)}>✕</button>
                    </div>
                  ))}
                  {filteredTasks.length === 0 && <p className="muted" style={{ marginTop: 16 }}>No tasks here.</p>}
                  <div className="goals-section">
                    <div className="stat-label" style={{ marginBottom: 12 }}>GOALS</div>
                    {goals.map(g => (
                      <div key={g.id} className="goal-item">
                        <div className="goal-top"><span>{g.name}</span><span className="accent">{g.percent}%</span></div>
                        <div className="goal-bar"><div className="goal-fill" style={{ width: `${g.percent}%` }} /></div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* ── PLANNER ──────────────────────── */}
          {panel === 'planner' && (
            <div className="panel planner-panel">
              <div className="panel-header">📅 DAILY PLANNER</div>
              <div className="planner-layout">
                <div className="planner-cal">
                  <div className="cal-header">
                    <span className="cal-month">{calDate.toLocaleDateString('en-IN', { month: 'long', year: 'numeric' })}</span>
                    <div>
                      <button className="cal-nav" onClick={() => setCalDate(new Date(calDate.getFullYear(), calDate.getMonth() - 1, 1))}>‹</button>
                      <button className="cal-nav" onClick={() => setCalDate(new Date(calDate.getFullYear(), calDate.getMonth() + 1, 1))}>›</button>
                    </div>
                  </div>
                  <div className="cal-grid">
                    {['Su', 'Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa'].map(d => <div key={d} className="cal-label">{d}</div>)}
                    {calDays().map((c, i) => (
                      <div key={i}
                        className={`cal-day ${c.other ? 'other' : ''} ${c.date === today ? 'today' : ''} ${c.date === selectedDate && c.date !== today ? 'selected' : ''}`}
                        onClick={() => !c.other && c.date && setSelectedDate(c.date)}>
                        {c.day}
                      </div>
                    ))}
                  </div>
                </div>
                <div className="timeline">
                  <div className="timeline-header">
                    <div className="section-title">
                      {new Date(selectedDate + 'T00:00').toLocaleDateString('en-IN', { weekday: 'long', month: 'long', day: 'numeric' })}
                    </div>
                    <button className="secondary-btn" onClick={() => setAddEventForm(!addEventForm)}>+ Add Event</button>
                  </div>

                  {/* Inline Add Event Form */}
                  {addEventForm && (
                    <div className="add-task-form" style={{ marginBottom: 16 }}>
                      <input className="fi" placeholder="Event name…" value={newEvent.name} onChange={e => setNewEvent({ ...newEvent, name: e.target.value })} />
                      <div className="form-row">
                        <input className="fi" type="time" value={newEvent.time} onChange={e => setNewEvent({ ...newEvent, time: e.target.value })} style={{ flex: 'none', width: 120 }} />
                        <input className="fi" placeholder="Duration (e.g. 1 hr)" value={newEvent.duration} onChange={e => setNewEvent({ ...newEvent, duration: e.target.value })} />
                        <button className="primary-btn sm" onClick={addEvent}>Save</button>
                        <button className="secondary-btn sm" onClick={() => setAddEventForm(false)}>Cancel</button>
                      </div>
                    </div>
                  )}

                  {[8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19].map(h => {
                    const hStr   = String(h).padStart(2, '0') + ':00';
                    const label  = h < 12 ? `${h} AM` : h === 12 ? '12 PM' : `${h - 12} PM`;
                    const slotEvs = events.filter(e => e.time === hStr);
                    return (
                      <div key={h} className="time-slot">
                        <div className="time-label">{label}</div>
                        <div className="time-line" />
                        <div className="slot-content">
                          {slotEvs.map(e => (
                            <div key={e.id} className="event-block">
                              <div>
                                <div className="event-name">{e.name}</div>
                                <div className="event-meta">{e.time} · {e.duration}</div>
                              </div>
                              <button className="del-btn" onClick={() => deleteEvent(e.id)}>✕</button>
                            </div>
                          ))}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          )}

        </div>
      </div>
    </div>
  );
}
