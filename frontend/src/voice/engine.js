// ============================================================
//  JARVIS v2 — Voice Engine
//  Jarvis = Daniel (British), Nova = Samantha (US female)
//  Task/Planner agents use Jarvis voice (they conclude via Jarvis)
// ============================================================

const JARVIS_VOICES = ['Daniel', 'Google UK English Male', 'Reed (English (United Kingdom))', 'Fred'];
const NOVA_VOICES   = ['Samantha', 'Google UK English Female', 'Karen', 'Moira', 'Tessa'];

let voices = { jarvis: null, nova: null };

function pickFrom(prefs) {
  const all = speechSynthesis.getVoices();
  for (const p of prefs) {
    const v = all.find(v => v.name === p);
    if (v) return v;
  }
  return all.find(v => v.lang.startsWith('en')) ?? all[0] ?? null;
}

function initVoices() {
  voices.jarvis = pickFrom(JARVIS_VOICES);
  voices.nova   = pickFrom(NOVA_VOICES);
}

if (typeof speechSynthesis !== 'undefined') {
  initVoices();
  speechSynthesis.onvoiceschanged = initVoices;
}

function clean(text) {
  return text
    .replace(/\*\*?(.*?)\*\*?/g, '$1')
    .replace(/#{1,6}\s/g, '')
    .replace(/`{1,3}[^`]*`{1,3}/g, '')
    .replace(/\n+/g, '. ')
    .trim();
}

export function speak(text, agent = 'jarvis', { onEnd } = {}) {
  if (!('speechSynthesis' in window)) return;
  speechSynthesis.cancel();

  const utter = new SpeechSynthesisUtterance(clean(text));
  const isNova = agent === 'nova';

  utter.voice  = isNova ? voices.nova : voices.jarvis;
  utter.rate   = isNova ? 0.95 : 0.88;
  utter.pitch  = isNova ? 1.15 : 0.80;
  utter.volume = 1.0;
  utter.onend  = () => onEnd?.();
  utter.onerror = () => onEnd?.();

  speechSynthesis.speak(utter);
}

export function stopSpeaking() {
  if ('speechSynthesis' in window) speechSynthesis.cancel();
}

const SR = window.SpeechRecognition || window.webkitSpeechRecognition;

export function listen({ onResult, onStart, onEnd, onError } = {}) {
  if (!SR) { onError?.('Use Chrome for voice input.'); return () => {}; }
  const rec = new SR();
  rec.lang = 'en-US'; rec.interimResults = false;
  rec.onstart  = () => onStart?.();
  rec.onend    = () => onEnd?.();
  rec.onerror  = e  => onError?.(e.error);
  rec.onresult = e  => {
    const t = e.results[0]?.[0]?.transcript ?? '';
    if (t.trim()) onResult?.(t.trim());
  };
  rec.start();
  return () => { try { rec.stop(); } catch {} };
}

export const voiceSupported = {
  input:  !!SR,
  output: 'speechSynthesis' in window,
};
