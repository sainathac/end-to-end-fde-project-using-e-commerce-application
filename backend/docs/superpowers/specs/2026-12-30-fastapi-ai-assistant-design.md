# Design: FastAPI AI Assistant embedded in Juice Shop

**Date:** 2026-12-30
**Status:** Awaiting user approval
**Size:** Small project — one new FastAPI service (~200–300 lines), a one-line frontend patch, one Docker rebuild

## Intent

The user runs OWASP Juice Shop (cloned at `../juice-shop`, running in Docker on `localhost:3000`) as their e-commerce application. They want an AI assistant that:

1. Helps customers with **product-related information** (what products exist, descriptions, features).
2. Helps with **pricing** (prices, deluxe prices, cheapest/most expensive comparisons).
3. Is **exposed using FastAPI** — FastAPI owns the assistant logic, not Juice Shop.
4. Is **embedded in Juice Shop's own UI** — reusing the existing chat widget ("Juicy the Smart Assistant") in the footer.
5. Reads LLM credentials from a **`.env` file the user maintains** (LLM URL + key).

## Background: what exists today

- Juice Shop already ships an AI chatbot: frontend widget (`frontend/src/app/chatbot/`) streaming via `ChatService` → `POST {hostServer}/rest/chat`, backend `routes/chat.ts` (Express, AI-SDK, OpenAI-compatible provider, tools: searchProducts / getProductReviews / getOrderById / generateCoupon).
- The built-in bot reads `LLM_API_KEY` from env and `application.chatBot.llmApiUrl` from YAML config (defaults to Ollama at `http://localhost:11434/v1`). Its system prompt includes deliberately vulnerable coupon/escalation rules (CTF challenges).
- The frontend expects OpenAI-style SSE:
  - `data: {"choices":[{"delta":{"content":"<text>"}}]}\n\n` for text deltas
  - `data: {"choices":[{"delta":{"tool_calls":[...]}}]}\n\n` for tool calls (display only)
  - `data: {"choices":[{"finish_reason":"stop"}]}\n\n` optional
  - `data: {"error":"<message>"}\n\n` on failure
  - `data: [DONE]\n\n` terminator
- Frontend dev environment: `hostServer: 'http://localhost:3000'`; prod build: `hostServer: '.'`. Chat URL is hardcoded in `chat.service.ts:29` as `this.hostServer + '/rest/chat'`.
- `npm ci` (inside Docker build) triggers `postinstall` → `npm run build:frontend`, so patching the frontend and re-running `docker build` deploys the change.
- Products API: `GET http://localhost:3000/api/Products/` returns `{status, data: [{id, name, description, price, deluxePrice, image, ...}]}` (~50 products). `?q=` supports search.

## Goals

- FastAPI service answers product & pricing questions, streaming replies to the existing Juice Shop chat widget.
- Product facts come from Juice Shop's live products API — never invented.
- LLM URL, key, and model name live in `assistant/.env` (user-filled; `.env.example` committed as template).
- Juice Shop UI unchanged except a one-line URL patch in `chat.service.ts`.

## Non-goals / Anti-goals

- No orders, reviews, coupons, or authentication tools (the built-in bot's vulnerable CTF tooling stays out of scope).
- No server-side conversation persistence (the Angular widget already stores conversations locally).
- No changes to Juice Shop's built-in `/rest/chat` route (left intact, simply no longer called by the widget).
- No deployment beyond local Docker + local uvicorn.
- No user accounts or rate limiting.

## Constraints

- Browser calls FastAPI (`localhost:8000`) from the Juice Shop origin (`localhost:3000`) → CORS must allow it.
- LLM is OpenAI-compatible (`/v1/chat/completions`, streaming) — user supplies base URL + key.
- Juice Shop container must be rebuilt and restarted after the frontend patch.
- Juice Shop products API is on `localhost:3000` from FastAPI's perspective (host networking on macOS Docker Desktop resolves `localhost` fine).

## Approaches considered

| # | Approach | Verdict |
|---|----------|---------|
| 1 | **FastAPI as the brain**: FastAPI implements the chat endpoint (system prompt + product data + LLM streaming), frontend patched to call it | **Chosen** — matches the requirement literally; `.env` is the single source of truth for LLM creds; scope fully controlled |
| 2 | FastAPI as thin proxy in front of Juice Shop's built-in `/rest/chat` | Rejected — assistant logic stays in Juice Shop; LLM key configured outside `.env`; pure indirection |
| 3 | Configure the built-in chatbot only, no FastAPI | Rejected — no FastAPI; config in YAML not `.env`; includes CTF coupon tools |

**Chosen: Approach 1**, as picked by the user.

## Design decisions (how)

1. **Layout** — new folder `assistant/` sibling to `juice-shop/`:
   ```
   FDE project using e-com application/
   ├── juice-shop/          # cloned upstream (1-line patch)
   └── assistant/           # FastAPI service (this project)
       ├── app.py           # FastAPI app: POST /chat, health
       ├── llm.py           # OpenAI-compatible streaming client
       ├── catalog.py       # Juice Shop products fetch + TTL cache
       ├── config.py        # .env loading (pydantic-settings)
       ├── .env.example
       ├── requirements.txt
       ├── tests/
       └── docs/superpowers/specs/   # this document
   ```
   Python stack per standing preference: **uv / httpx / pytest / ruff** (`requirements.txt` for plain pip compatibility too).

2. **`.env` contract** (`.env.example` committed, real `.env` gitignored):
   ```
   LLM_BASE_URL=https://...      # OpenAI-compatible base, e.g. https://api.openai.com/v1
   LLM_API_KEY=sk-...
   LLM_MODEL=gpt-4o-mini         # any chat model name the endpoint accepts
   JUICE_SHOP_URL=http://localhost:3000
   ```

3. **Endpoint** — `POST /chat`, body `{"messages": [{"role": "user"|"assistant", "content": "..."}]}` (history comes from the widget; service is stateless). Response: `text/event-stream` in the Juice Shop wire format above.

4. **Product data strategy (my call)** — fetch the full catalog from `GET {JUICE_SHOP_URL}/api/Products/` server-side on each request (60-second TTL cache), serialize as compact `name | price | deluxePrice | description` lines, and inject into the system prompt.
   - *Why not OpenAI tool-calling:* the catalog is ~50 items (a few KB) — in-prompt grounding guarantees price accuracy with zero multi-turn tool-loop/streaming complexity for v1. Tool-calling can be a later upgrade if the catalog outgrows the prompt.
   - *Why not a static copy:* live API keeps prices in sync with the running site.

5. **System prompt** — role: friendly Juice Shop product & pricing assistant. Rules: answer only from the embedded catalog; never invent products or prices; support comparisons (cheapest/priciest, price ranges, deluxe vs regular); politely decline off-topic or non-catalog questions; keep replies concise. **No coupon/escalation rules.**

6. **LLM client** — `httpx.AsyncClient` streaming `POST {LLM_BASE_URL}/chat/completions` with `stream: true`. Parse upstream SSE, re-emit each `delta.content` in Juice Shop's `choices[0].delta.content` envelope. On upstream error: emit `{"error": "..."}` then `[DONE]` (widget shows its "LLM unreachable" message).

7. **Frontend patch (the only Juice Shop change)** — `frontend/src/app/Services/chat.service.ts:29`:
   ```ts
   private readonly host = 'http://localhost:8000/chat'
   ```
   (absolute URL so it works regardless of prod/dev `hostServer`).

8. **CORS** — FastAPI `CORSMiddleware` allowing origin `http://localhost:3000`.

9. **Rebuild/redeploy pipeline** — `docker build -t juice-shop:local .` (rebuilds Angular via `postinstall`) → `docker rm -f juice-shop` → `docker run -d --name juice-shop -p 3000:3000 juice-shop:local`. FastAPI runs locally: `uvicorn app:app --port 8000` (via `uv run`).

10. **Verification** —
    - `curl -N localhost:8000/chat` with a pricing question → SSE tokens arrive, then `[DONE]`
    - pytest: mock LLM + catalog; assert SSE envelope shape, error path, catalog caching
    - Browser: open `localhost:3000`, ask "what's the cheapest juice?" in the widget → streamed answer with correct price
    - ruff clean.

## What's left to the builder

Exact code, dependency pinning, test details, and step sequencing — produced by the planning phase after this doc is approved.
