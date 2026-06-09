// ============================================================
//  JARVIS v2 — WebSocket Client
//  Single connection, exponential backoff, outgoing message queue.
// ============================================================

const WS_URL = 'ws://localhost:8000/ws/chat';

let ws             = null;
let retryCount     = 0;
let retryTimer     = null;
const MAX_DELAY    = 30_000;   // cap backoff at 30s
const listeners    = new Set();
const messageQueue = [];       // messages buffered while disconnected

function scheduleReconnect() {
  if (retryTimer) return;
  const delay = Math.min(1000 * 2 ** retryCount, MAX_DELAY);
  retryCount++;
  retryTimer = setTimeout(() => {
    retryTimer = null;
    connectWS();
  }, delay);
}

function flushQueue() {
  while (messageQueue.length > 0 && ws?.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify({ message: messageQueue.shift() }));
  }
}

export function connectWS() {
  if (ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) return;

  ws = new WebSocket(WS_URL);

  ws.onopen = () => {
    retryCount = 0;
    flushQueue();
  };

  ws.onmessage = (e) => {
    try {
      const data = JSON.parse(e.data);
      listeners.forEach(fn => fn(data));
    } catch {
      console.error('WS: failed to parse message', e.data);
    }
  };

  ws.onclose = () => {
    scheduleReconnect();
  };

  ws.onerror = () => {
    // onclose fires after onerror; reconnect is handled there
  };
}

export function sendMessage(message) {
  if (ws?.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify({ message }));
  } else {
    // Buffer — will be sent once the socket reconnects
    messageQueue.push(message);
    connectWS();
  }
}

export function onMessage(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

export function getStatus() {
  if (!ws) return 'disconnected';
  return ['connecting', 'open', 'closing', 'closed'][ws.readyState] ?? 'unknown';
}
