# Nova × NEAR.AI Integration

A Nova Platform TEE app that integrates [NEAR.AI Cloud](https://cloud.near.ai) — private, verifiable AI inference — running inside an AWS Nitro Enclave.

## Features

- 🔐 **TEE-secured** — runs inside a Nova Nitro Enclave; your data never leaves the secure environment
- 🤖 **NEAR.AI models** — access DeepSeek, and other models via NEAR.AI's OpenAI-compatible API
- ⚙️ **Fully configurable** — API key and model are configurable via env vars or per-request
- 💬 **Chat UI** — built-in streaming chat interface
- 📋 **Models endpoint** — list available NEAR.AI models at runtime

## Architecture

```
User Browser
    │
    ▼
Nova TEE (Nitro Enclave)
    │  FastAPI app (main.py)
    │    ├── GET  /           → Chat UI (inline HTML)
    │    ├── GET  /api/info   → Enclave info + NEAR.AI config
    │    ├── GET  /api/models → List NEAR.AI models
    │    └── POST /api/chat  → Proxy to NEAR.AI (streaming)
    │
    ▼
NEAR.AI Cloud API (https://cloud-api.near.ai/v1)
    └── Private inference in NEAR TEEs
```

## Configuration

| Env Var | Default | Description |
|---|---|---|
| `NEAR_AI_API_KEY` | `""` | Your NEAR.AI API key (from cloud.near.ai/api-keys) |
| `NEAR_AI_DEFAULT_MODEL` | `deepseek-ai/DeepSeek-V3.1` | Default model to use |
| `NEAR_AI_BASE_URL` | `https://cloud-api.near.ai/v1` | NEAR.AI API base URL |

Set these in Nova Platform → App → Advanced → Environment Variables.

Alternatively, pass `api_key` and `model` per request in the chat UI (sidebar) or via the API.

## API

### GET /api/info
Returns enclave info and current NEAR.AI config (no secrets exposed).

### GET /api/models?api_key=<key>
Lists available models from NEAR.AI. Falls back to `NEAR_AI_API_KEY` env var.

### POST /api/chat
```json
{
  "messages": [{"role": "user", "content": "Hello!"}],
  "model": "deepseek-ai/DeepSeek-V3.1",
  "api_key": "optional-override",
  "temperature": 0.7,
  "max_tokens": 1024,
  "stream": true
}
```

## Local Dev

```bash
cd enclave
pip install -r requirements.txt
NEAR_AI_API_KEY=your_key IN_ENCLAVE=false uvicorn main:app --port 8080 --reload
```

Then open http://localhost:8080

## Deploy to Nova Platform

1. Push this repo to GitHub
2. Create app at [sparsity.cloud](https://sparsity.cloud)
3. Set `NEAR_AI_API_KEY` in env vars (or leave blank and supply per-request)
4. Trigger build → Deploy → Get your live URL

## Privacy

NEAR.AI runs all model inference inside its own TEEs — your prompts are never seen by model providers or NEAR AI's infrastructure. Combined with Nova's TEE, this creates an end-to-end private AI pipeline.
