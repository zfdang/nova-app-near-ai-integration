import os
import httpx
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List

app = FastAPI(title="Nova x NEAR.AI Integration")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

IN_ENCLAVE = os.getenv("IN_ENCLAVE", "false").lower() == "true"
ODYN_BASE = "http://127.0.0.1:18000" if IN_ENCLAVE else "http://odyn.sparsity.cloud:18000"

# NEAR.AI config — configurable via env vars
NEAR_AI_BASE_URL = os.getenv("NEAR_AI_BASE_URL", "https://cloud-api.near.ai/v1")
NEAR_AI_API_KEY = os.getenv("NEAR_AI_API_KEY", "")
NEAR_AI_DEFAULT_MODEL = os.getenv("NEAR_AI_DEFAULT_MODEL", "deepseek-ai/DeepSeek-V3.1")


class Message(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: List[Message]
    model: Optional[str] = None
    api_key: Optional[str] = None
    temperature: Optional[float] = 0.7
    max_tokens: Optional[int] = 1024
    stream: Optional[bool] = False


@app.get("/", response_class=HTMLResponse)
def index():
    return HTMLResponse(content=open("/app/static/index.html").read() if os.path.exists("/app/static/index.html") else INLINE_HTML)


@app.get("/api/info")
def info():
    """Return enclave info + NEAR.AI config (no secret keys exposed)."""
    try:
        r = httpx.get(f"{ODYN_BASE}/v1/eth/address", timeout=10)
        enclave_address = r.json().get("address", "N/A")
    except Exception:
        enclave_address = "N/A (not in enclave)"
    return {
        "enclave": IN_ENCLAVE,
        "enclave_address": enclave_address,
        "near_ai_base_url": NEAR_AI_BASE_URL,
        "near_ai_default_model": NEAR_AI_DEFAULT_MODEL,
        "near_ai_api_key_set": bool(NEAR_AI_API_KEY),
    }


@app.get("/api/models")
async def list_models(api_key: Optional[str] = None):
    """List available models from NEAR.AI."""
    key = api_key or NEAR_AI_API_KEY
    if not key:
        return {"error": "No NEAR.AI API key provided. Pass ?api_key=... or set NEAR_AI_API_KEY env var."}
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(
            f"{NEAR_AI_BASE_URL}/models",
            headers={"Authorization": f"Bearer {key}"},
        )
        return resp.json()


@app.post("/api/chat")
async def chat(req: ChatRequest):
    """Proxy chat completions to NEAR.AI."""
    key = req.api_key or NEAR_AI_API_KEY
    if not key:
        return {"error": "No NEAR.AI API key provided. Set api_key in request body or NEAR_AI_API_KEY env var."}

    model = req.model or NEAR_AI_DEFAULT_MODEL
    payload = {
        "model": model,
        "messages": [m.dict() for m in req.messages],
        "temperature": req.temperature,
        "max_tokens": req.max_tokens,
        "stream": req.stream,
    }

    if req.stream:
        async def event_stream():
            async with httpx.AsyncClient(timeout=60) as client:
                async with client.stream(
                    "POST",
                    f"{NEAR_AI_BASE_URL}/chat/completions",
                    json=payload,
                    headers={
                        "Authorization": f"Bearer {key}",
                        "Content-Type": "application/json",
                    },
                ) as r:
                    async for chunk in r.aiter_bytes():
                        yield chunk

        return StreamingResponse(event_stream(), media_type="text/event-stream")
    else:
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                f"{NEAR_AI_BASE_URL}/chat/completions",
                json=payload,
                headers={
                    "Authorization": f"Bearer {key}",
                    "Content-Type": "application/json",
                },
            )
            return resp.json()


# Inline HTML — served if /app/static/index.html is missing
INLINE_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1.0"/>
<title>Nova × NEAR.AI</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; background: #0f1117; color: #e1e4e8; min-height: 100vh; display: flex; flex-direction: column; }
  header { background: linear-gradient(135deg, #00c08b 0%, #0072ff 100%); padding: 20px 24px; display: flex; align-items: center; gap: 12px; }
  header h1 { font-size: 1.4rem; font-weight: 700; color: #fff; }
  header .badge { background: rgba(255,255,255,0.2); border-radius: 12px; padding: 3px 10px; font-size: 0.75rem; color: #fff; }
  .main { display: flex; flex: 1; overflow: hidden; }
  .sidebar { width: 280px; background: #161b22; border-right: 1px solid #30363d; padding: 16px; display: flex; flex-direction: column; gap: 12px; }
  .sidebar label { font-size: 0.8rem; color: #8b949e; text-transform: uppercase; letter-spacing: 0.5px; margin-bottom: 4px; display: block; }
  .sidebar input, .sidebar select { width: 100%; background: #0d1117; border: 1px solid #30363d; border-radius: 6px; padding: 8px 10px; color: #e1e4e8; font-size: 0.85rem; outline: none; }
  .sidebar input:focus, .sidebar select:focus { border-color: #00c08b; }
  .sidebar button { background: #00c08b; color: #fff; border: none; border-radius: 6px; padding: 8px 12px; cursor: pointer; font-size: 0.85rem; font-weight: 600; }
  .sidebar button:hover { background: #00a87a; }
  .info-box { background: #0d1117; border: 1px solid #30363d; border-radius: 6px; padding: 10px; font-size: 0.78rem; color: #8b949e; line-height: 1.6; }
  .chat-area { flex: 1; display: flex; flex-direction: column; overflow: hidden; }
  .messages { flex: 1; overflow-y: auto; padding: 20px; display: flex; flex-direction: column; gap: 16px; }
  .msg { display: flex; gap: 10px; }
  .msg.user { flex-direction: row-reverse; }
  .msg .avatar { width: 32px; height: 32px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 1rem; flex-shrink: 0; }
  .msg.assistant .avatar { background: linear-gradient(135deg, #00c08b, #0072ff); }
  .msg.user .avatar { background: #21262d; }
  .msg .bubble { max-width: 70%; background: #161b22; border: 1px solid #30363d; border-radius: 12px; padding: 12px 16px; font-size: 0.9rem; line-height: 1.6; white-space: pre-wrap; word-break: break-word; }
  .msg.user .bubble { background: #0072ff22; border-color: #0072ff44; }
  .input-row { padding: 16px 20px; border-top: 1px solid #30363d; display: flex; gap: 10px; }
  .input-row textarea { flex: 1; background: #161b22; border: 1px solid #30363d; border-radius: 8px; padding: 10px 14px; color: #e1e4e8; font-size: 0.9rem; resize: none; outline: none; min-height: 48px; max-height: 160px; }
  .input-row textarea:focus { border-color: #00c08b; }
  .input-row button { background: #0072ff; color: #fff; border: none; border-radius: 8px; padding: 10px 20px; cursor: pointer; font-weight: 600; }
  .input-row button:disabled { opacity: 0.5; cursor: not-allowed; }
  .status { font-size: 0.75rem; color: #8b949e; padding: 4px 20px; }
</style>
</head>
<body>
<header>
  <div>🔐</div>
  <h1>Nova × NEAR.AI</h1>
  <div class="badge">TEE Secured</div>
  <div class="badge" id="enclave-badge" style="background:rgba(255,255,255,0.1)">Loading…</div>
</header>
<div class="main">
  <div class="sidebar">
    <div>
      <label>NEAR.AI API Key</label>
      <input type="password" id="apiKey" placeholder="Paste your NEAR.AI key…"/>
    </div>
    <div>
      <label>Model</label>
      <input type="text" id="modelName" value="deepseek-ai/DeepSeek-V3.1" placeholder="e.g. deepseek-ai/DeepSeek-V3.1"/>
    </div>
    <div>
      <label>Temperature</label>
      <input type="number" id="temperature" value="0.7" min="0" max="2" step="0.1"/>
    </div>
    <button onclick="loadModels()">📋 List Available Models</button>
    <button onclick="clearChat()" style="background:#21262d; color:#e1e4e8;">🗑 Clear Chat</button>
    <div class="info-box" id="info-box">Loading enclave info…</div>
  </div>
  <div class="chat-area">
    <div class="messages" id="messages">
      <div class="msg assistant">
        <div class="avatar">🤖</div>
        <div class="bubble">Hello! I'm running inside a Nova TEE (Trusted Execution Environment), powered by NEAR.AI. Your conversations are private and verifiable.\n\nEnter your NEAR.AI API key on the left, choose a model, and start chatting!</div>
      </div>
    </div>
    <div class="status" id="status"></div>
    <div class="input-row">
      <textarea id="userInput" rows="1" placeholder="Type a message… (Enter to send, Shift+Enter for newline)"></textarea>
      <button id="sendBtn" onclick="sendMessage()">Send ↑</button>
    </div>
  </div>
</div>
<script>
const history = [];
let infoData = {};

async function loadInfo() {
  const r = await fetch('/api/info');
  infoData = await r.json();
  const badge = document.getElementById('enclave-badge');
  badge.textContent = infoData.enclave ? '✅ In Enclave' : '🔧 Dev Mode';
  badge.style.background = infoData.enclave ? 'rgba(0,192,139,0.4)' : 'rgba(255,200,0,0.3)';
  document.getElementById('info-box').innerHTML = `
    <b>Enclave:</b> ${infoData.enclave ? 'Yes' : 'No (dev mode)'}<br>
    <b>Address:</b> <span style="word-break:break-all;font-size:0.7rem">${infoData.enclave_address}</span><br>
    <b>Default Model:</b> ${infoData.near_ai_default_model}<br>
    <b>Server Key Set:</b> ${infoData.near_ai_api_key_set ? '✅' : '❌ (use sidebar)'}
  `;
  if (document.getElementById('modelName').value === 'deepseek-ai/DeepSeek-V3.1') {
    document.getElementById('modelName').value = infoData.near_ai_default_model;
  }
}

async function loadModels() {
  const key = document.getElementById('apiKey').value.trim();
  setStatus('Fetching models…');
  const url = key ? `/api/models?api_key=${encodeURIComponent(key)}` : '/api/models';
  const r = await fetch(url);
  const data = await r.json();
  if (data.error) { setStatus('Error: ' + data.error); return; }
  const names = (data.data || []).map(m => m.id).join('\\n');
  appendMsg('assistant', 'Available models:\\n' + (names || JSON.stringify(data, null, 2)));
  setStatus('');
}

function appendMsg(role, content) {
  const div = document.createElement('div');
  div.className = 'msg ' + role;
  div.innerHTML = `<div class="avatar">${role === 'user' ? '🧑' : '🤖'}</div><div class="bubble"></div>`;
  div.querySelector('.bubble').textContent = content;
  document.getElementById('messages').appendChild(div);
  div.scrollIntoView({behavior:'smooth'});
  return div.querySelector('.bubble');
}

function setStatus(msg) { document.getElementById('status').textContent = msg; }

async function sendMessage() {
  const input = document.getElementById('userInput');
  const text = input.value.trim();
  if (!text) return;
  input.value = '';
  document.getElementById('sendBtn').disabled = true;

  history.push({role:'user', content:text});
  appendMsg('user', text);

  const key = document.getElementById('apiKey').value.trim();
  const model = document.getElementById('modelName').value.trim();
  const temp = parseFloat(document.getElementById('temperature').value) || 0.7;

  setStatus('Thinking…');
  const bubble = appendMsg('assistant', '');
  let reply = '';

  try {
    const resp = await fetch('/api/chat', {
      method: 'POST',
      headers: {'Content-Type':'application/json'},
      body: JSON.stringify({
        messages: history,
        model: model || undefined,
        api_key: key || undefined,
        temperature: temp,
        stream: true,
      })
    });

    const reader = resp.body.getReader();
    const decoder = new TextDecoder();
    while (true) {
      const {done, value} = await reader.read();
      if (done) break;
      const text = decoder.decode(value);
      const lines = text.split('\\n').filter(l => l.startsWith('data: '));
      for (const line of lines) {
        const raw = line.slice(6).trim();
        if (raw === '[DONE]') break;
        try {
          const chunk = JSON.parse(raw);
          const delta = chunk.choices?.[0]?.delta?.content || '';
          reply += delta;
          bubble.textContent = reply;
          bubble.scrollIntoView({behavior:'smooth'});
        } catch {}
      }
    }
    if (!reply) { bubble.textContent = '[Empty response]'; }
    history.push({role:'assistant', content:reply});
  } catch (e) {
    bubble.textContent = 'Error: ' + e.message;
  }
  setStatus('');
  document.getElementById('sendBtn').disabled = false;
}

function clearChat() {
  history.length = 0;
  document.getElementById('messages').innerHTML = '';
}

document.getElementById('userInput').addEventListener('keydown', e => {
  if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendMessage(); }
});

loadInfo();
</script>
</body>
</html>"""
