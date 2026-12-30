> End-to-end AI assistant for the OWASP Juice Shop store: a floating in-page chat popup powered by a FastAPI backend, grounded in a ChromaDB vector store of the live product catalog, with streaming LLM answers and RAGAS-evaluated retrieval quality.

![Python--3.13](https://img.shields.io/badge/Python--3.13-blue?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![ChromaDB](https://img.shields.io/badge/ChromaDB-FF6B4A)
![Docker%20Compose](https://img.shields.io/badge/Docker%20Compose-2496ED?logo=docker&logoColor=white)
![Angular](https://img.shields.io/badge/Angular-DD0031?logo=angular&logoColor=white)
![RAGAS-0.4.4](https://img.shields.io/badge/RAGAS-0.4.4-7B3FA0)
![tests-8%20passed](https://img.shields.io/badge/tests-8%20passed-brightgreen)

**What it does**

- **Floating chat popup** on every page of the Juice Shop frontend — no navigation, streamed replies, typing indicator, conversation stays in place
- **RAG over the live catalog** — 46 product chunks embedded with MiniLM in ChromaDB, top-5 retrieved per question and injected into the prompt
- **Price-accurate answers** — the full price list rides along in the prompt, so cheapest/most-expensive comparisons stay correct even where pure semantic retrieval misses
- **Scope guardrails** — the assistant answers product and pricing questions only; off-topic asks are politely refused
- **Fully containerized** — one `docker compose up -d` brings up frontend, assistant, and vector DB
- **RAGAS-evaluated** — four-metric quality run (faithfulness, answer relevancy, context precision, context recall) with cached, re-scorable rows

**Architecture**

```
Browser (popup widget, Angular)
   │  POST /chat  ── SSE streaming ──►
   ▼
FastAPI assistant (:8002)
   ├──► ChromaDB (:8001)     top-5 product chunks (MiniLM embeddings)
   ├──► Juice Shop (:3000)   live price list from /api/Products
   └──► LLM gateway          OpenAI-compatible chat completions
```

## Quickstart

```bash
git clone https://github.com/sainathac/end-to-end-fde-project-using-e-commerce-application.git
cd end-to-end-fde-project-using-e-commerce-application

# provide your LLM credentials
cp backend/.env.example backend/.env   # then edit LLM_BASE_URL, LLM_API_KEY, LLM_MODEL

docker compose up -d --build
docker compose exec backend python ingest.py   # load the product catalog into Chroma

open http://localhost:3000   # click the chat icon, bottom-right
```

## Example response

`POST /chat` streams OpenAI-style SSE frames the popup widget consumes:

```bash
curl -N -X POST http://127.0.0.1:8002/chat \
  -H 'Content-Type: application/json' \
  -d '{"messages":[{"role":"user","content":"What is the Eggfruit Juice like?"}]}'
```

```
data: {"choices": [{"delta": {"content": "Eggfruit Juice (500ml) is"}}]}
data: {"choices": [{"delta": {"content": " described as having \"even more exotic flavour\""}}]}
data: {"choices": [{"finish_reason": "stop"}]}
data: [DONE]
```

## Tech stack

| Layer | Choice |
|---|---|
| Frontend | Angular + Angular Material (OWASP Juice Shop, patched) |
| Assistant API | FastAPI + uvicorn, SSE streaming |
| Vector store | ChromaDB (Docker), default MiniLM embeddings |
| LLM | Any OpenAI-compatible endpoint (configured in `.env`) |
| Orchestration | Docker Compose (3 services) |
| Evaluation | RAGAS 0.4.4 — pytest 8 tests, ruff lint |

## Project structure

```
.
├── docker-compose.yml        # frontend + backend + chromadb
├── frontend/                 # Juice Shop clone (patched chat URL + floating popup)
│   └── frontend/src/app/chatbot/chat-float/   # the popup widget
└── backend/
    ├── app.py                # FastAPI: /chat endpoint, prompt assembly
    ├── rag.py                # Chroma client, top-5 retrieval
    ├── catalog.py            # live price list from Juice Shop (60s cache)
    ├── llm.py                # OpenAI-compatible streaming client
    ├── ingest.py             # products → chunks → Chroma
    ├── evaluate_ragas.py     # RAGAS eval (--micro first, rows cached)
    ├── ground_truth.json     # 10 question/reference pairs
    └── tests/                # pytest suite
```

## Configuration

| Variable | Where | Meaning |
|---|---|---|
| `LLM_BASE_URL` | `backend/.env` | OpenAI-compatible base URL (e.g. `…/v1`) |
| `LLM_API_KEY` | `backend/.env` | API key for the gateway |
| `LLM_MODEL` | `backend/.env` | Chat model name |
| `JUICE_SHOP_URL` | `.env` default / compose override | Compose sets `http://frontend:3000` |
| `CHROMA_URL` | `.env` default / compose override | Compose sets `http://chromadb:8000` |

## Testing & evaluation

```bash
cd backend
.venv/bin/python -m pytest tests/ -q   # 8 tests
.venv/bin/ruff check .

# RAGAS quality run (see vault-style notes in docs/)
.venv/bin/python evaluate_ragas.py --micro   # 2-row trap check
.venv/bin/python evaluate_ragas.py           # full run, reuses cached rows
```

Latest scores: faithfulness **0.964** · answer relevancy **0.713** · context precision **0.667** · context recall **0.750** (n=10; see evaluation caveats in the repo notes).

## Contributing

Contributions welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).

## Maintainers

[@sainathac](https://github.com/sainathac)
