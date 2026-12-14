# Atrium

A minimalist RAG app for chatting with your own documents. It is a portfolio project for a senior full-stack and AI engineer: session-scoped retrieval, local embeddings, streaming answers, and citations.

The API is a Docker web service on Render's free plan. The site is Next.js on Netlify.

![Empty library](docs/screenshots/empty.png)

![A session with the sample note loaded](docs/screenshots/session.png)

## Features

- Upload PDF, `.txt`, and `.md` files (8 MB by default, 15 documents per session, 400 chunks per file, 200 PDF pages).
- Chunk, embed, and store passages in Neon Postgres with pgvector.
- Embeddings run in the API process with `BAAI/bge-small-en-v1.5` (384 dimensions). No hosted embedding API.
- Answers stream over server-sent events from a LangChain LCEL chain. Groq serves `openai/gpt-oss-120b` unless `GROQ_MODEL` overrides it.
- The prompt may use only the retrieved passages and has to say when it does not know.
- Citations show the file and page or chunk. The snippet expands in place.
- A browser session id in `localStorage` is sent as `X-Session-Id`. Visitors do not see each other's files. Idle sessions are deleted after 24 hours.
- A bundled field note, Harbor & Pine, loads in one click so the demo works before anyone uploads.
- `/health` stays up while the embedding model and database finish starting. The UI polls it and explains a cold Render service (about a minute) instead of failing silently.
- CORS is limited to `ALLOWED_ORIGINS`. A per-IP window and stricter per-session chat and upload windows back off noisy clients.

Sessions are unauthenticated. The id is an unguessable capability stored in the browser, not an account. Do not upload secrets. Nothing is encrypted at rest beyond what Neon provides.

## Architecture

```mermaid
flowchart LR
  browser["Next.js on Netlify"]
  api["FastAPI on Render"]
  neon["Neon Postgres + pgvector"]
  groq["Groq openai/gpt-oss-120b"]
  browser -->|"REST + SSE, X-Session-Id"| api
  api -->|"bge-small-en-v1.5, local CPU"| api
  api -->|"session-scoped chunks"| neon
  api -->|"LCEL token stream"| groq
```

```mermaid
sequenceDiagram
  participant UI as Next.js
  participant API as FastAPI
  participant DB as Neon
  participant LLM as Groq
  UI->>API: POST /chat
  API->>API: Embed the question locally
  API->>DB: Cosine search WHERE session_id
  DB-->>API: Top passages
  API-->>UI: SSE event sources
  API->>LLM: Grounded prompt via LCEL
  LLM-->>API: Tokens
  API-->>UI: SSE event token
```

Retrieval is explicit SQL so a session filter, a delete, and a citation all share one schema. The answer itself is a LangChain LCEL chain: grounded prompt, chat model, string parser.

## Repository

```text
backend/          FastAPI app, tests, Dockerfile, sample note
frontend/         Next.js App Router app
Dockerfile        Render image (context is the repo root, listens on $PORT)
render.yaml       Render Blueprint, free web service
netlify.toml      base = frontend, official Next.js runtime
.github/workflows/ci.yml
```

## Local development

You need Python 3.11+, Node 22, and Postgres with pgvector.

```bash
# Postgres 16 with the vector extension. Any local URL is fine.
# The app runs CREATE EXTENSION and creates tables on startup.
createdb atrium
psql atrium -c "CREATE EXTENSION IF NOT EXISTS vector;"
```

Backend, from `backend/`:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# set GROQ_API_KEY and DATABASE_URL
uvicorn app.main:app --reload --port 8000
```

The first startup loads `BAAI/bge-small-en-v1.5` through fastembed (ONNX, no PyTorch). `/health` responds before that finishes; `model` moves from `loading` to `ready`. Embeddings run one batch of 16 at a time, in-process, so a free Render instance (512 MB) has room to spare. A local run that loaded the model, indexed the sample note, and embedded a question peaked at 391 MB RSS. The sample note's vectors are precomputed, so loading it does not embed on the free CPU. A request waits a few seconds for Neon to wake instead of returning 503.

Frontend, from `frontend/`:

```bash
npm install
cp .env.example .env.local
npm run dev
```

Open `http://localhost:3000`. Load the sample note, then ask who the head archivist is.

Tests that do not need a key or a model:

```bash
cd backend
pip install -r requirements-ci.txt
pytest
```

Set `DATABASE_URL` to a disposable pgvector database to also run the storage round trip. That test deletes expired sessions in the database it is pointed at, so do not point it at a database you care about.

Optional image, same as Render. It listens on `$PORT`, or 10000 when that variable is unset:

```bash
docker build -t atrium-api .
docker run --env-file backend/.env -p 10000:10000 atrium-api
```

`backend/Dockerfile` is the same image with the backend directory as the build context: `docker build -t atrium-api backend`.

## Environment variables

### API (Render)

| Variable | Required | Purpose |
| --- | --- | --- |
| `GROQ_API_KEY` | yes | Groq API key. Enter it in the Render dashboard (`sync: false` in the blueprint). |
| `DATABASE_URL` | yes | Neon connection string. Enter it in the dashboard. Include `sslmode=require`. |
| `ALLOWED_ORIGINS` | yes | Comma-separated browser origins. Include the Netlify URL. No wildcard. |
| `GROQ_MODEL` | no | Blueprint sets `openai/gpt-oss-120b`, which works on a free Groq key. |
| `PORT` | no | Render sets this. The image defaults to 10000 when it is unset. |
| `SESSION_TTL_HOURS` | no | Defaults to 24. Clamped between 1 and 720. |
| `MAX_UPLOAD_MB` | no | Defaults to 8. Clamped between 1 and 20. |

### Site (Netlify)

| Variable | Required | Purpose |
| --- | --- | --- |
| `NEXT_PUBLIC_API_URL` | yes | Public origin of the Render service, no trailing slash. It is inlined at build time. Redeploy after changing it. |

`NEXT_PUBLIC_API_URL` defaults to `http://localhost:8000` when unset, which is what local `npm run dev` expects.

### Groq model

The default is `openai/gpt-oss-120b`. Groq retired `llama-3.3-70b-versatile` for free and developer keys on 16 August 2026, so a free key works without an extra setting. Set `GROQ_MODEL` if you want a different id, such as `qwen/qwen3.6-27b`.

## Deploy

### 1. Neon

Create a project and copy the connection string. Neon already offers pgvector. The API runs `CREATE EXTENSION IF NOT EXISTS vector` and creates `sessions`, `documents`, and `chunks` on startup. Use the direct connection string for this long-running process. Prepared statements are disabled in the pool so a pooled Neon URL also works.

### 2. Render

[New Blueprint Instance](https://render.com/deploy) from this repository, or create a Blueprint manually. `render.yaml` defines one free Docker web service:

- `dockerfilePath` is the repo-root `Dockerfile`. The image has no PyTorch. It downloads `BAAI/bge-small-en-v1.5` at build time into the fastembed cache.
- The process listens on `$PORT` (Render injects it) with one worker and a concurrency cap of 4.
- `healthCheckPath` is `/health`. That route returns 200 as soon as the process is serving, including while the model or database is still starting.
- The free instance sleeps after about 15 minutes without traffic. The first request after that takes about a minute. The site explains that while it polls `/health`. A Netlify scheduled function pings `/health` every 10 minutes so the instance stays awake.

When Render asks for environment variables, set `GROQ_API_KEY`, `DATABASE_URL`, and `ALLOWED_ORIGINS`. The blueprint already sets `GROQ_MODEL=openai/gpt-oss-120b`. You can leave `ALLOWED_ORIGINS` as `http://localhost:3000` until the Netlify URL exists, then add that origin and redeploy.

### 3. Netlify

Import the same repository. `netlify.toml` sets `base = "frontend"`, the build command, and the official `@netlify/plugin-nextjs` runtime. Do not pin that plugin; Netlify updates it. Set `NEXT_PUBLIC_API_URL` to the Render origin, for example `https://atrium-api.onrender.com`, before the first production build.

### 4. Close the loop

Put the Netlify origin into `ALLOWED_ORIGINS` and redeploy the Render service. A request from the site fails the browser preflight until that origin is listed. Local development is already allowed when the value includes `http://localhost:3000`.

## API

| Method | Path | Notes |
| --- | --- | --- |
| `GET` | `/health` | Process is up. `database` and `model` report readiness. Always HTTP 200 once uvicorn is serving. |
| `GET` | `/documents` | Lists the caller's files. Requires `X-Session-Id`. |
| `POST` | `/documents` | Multipart upload. PDF, txt, md. |
| `POST` | `/documents/sample` | Indexes the bundled note. Returns the existing row if it is already loaded. |
| `DELETE` | `/documents/{id}` | Deletes one file in the caller's session. |
| `POST` | `/chat` | JSON body `{ "message", "history" }`. Response is `text/event-stream` with `sources`, `token`, `done`, and `error` events. |

Interactive docs are at `/docs`.

## Tests

GitHub Actions runs two jobs:

- Frontend: `npm run lint` and `npm run typecheck`.
- Backend: `ruff check` and `pytest` from `requirements-ci.txt`.

The pytest suite never calls Groq and never downloads the embedding model. It covers chunking, PDF and text parsing, the grounded prompt, an LCEL chain backed by a fake chat model, the rate limiter, session ids, filenames, `/health`, and request validation. Point `DATABASE_URL` at Postgres to include the pgvector session-isolation and TTL tests.
