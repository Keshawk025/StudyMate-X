# StudyMate-X

An AI study assistant that answers questions from your own documents, generates quizzes, and creates revision notes — built with a local RAG pipeline, MCP-based tool orchestration, and an LLM fallback chain.

## What it does

Upload your notes, PDFs, or docs, and StudyMate-X:
- **Answers questions grounded in your material** — retrieval runs entirely against your own uploaded corpus, not the open web
- **Generates quizzes** — MCQ, true/false, and short-answer questions pulled from your content
- **Creates revision material** — summaries, bullet notes, key points, or flashcards on demand
- **Falls back gracefully** — if no documents are uploaded, or local retrieval confidence is too low, it answers directly via LLM instead of forcing a bad grounded answer
- **Keeps a query history** — every question, answer, and confidence score is logged to SQLite for review

## Architecture

```
Next.js frontend  →  FastAPI backend  →  mcpd (MCP daemon)  →  MCP tool servers
                            │                                    ├─ rag        (local doc search)
                            │                                    └─ ddgs       (web search, no API key)
                            │
                            ├─ Local RAG agent (TinyAgent)
                            │    → embeds query (local encoder service, TF-IDF fallback)
                            │    → cosine similarity search over a local JSON vector store
                            │    → confidence-gated: low-confidence hits don't get forced as answers
                            │
                            └─ Groq LLM layer (llama-3.3-70b-versatile)
                                 → auto-falls back to llama-3.1-8b-instant → gemma2-9b-it on rate limits
```

**Routing logic** (`backend/app.py`):
1. Greetings/small talk bypass retrieval entirely and go straight to the LLM.
2. No documents uploaded yet → answer directly via Groq.
3. Documents present → retrieve from the local vector store; only answer from retrieved context if similarity confidence clears the configured threshold.

Document ingestion runs as a background task on upload/delete, so the vector store rebuilds without blocking the API.

## Tech stack

| Layer | Tools |
|---|---|
| Frontend | Next.js 16, React 19, Tailwind CSS 4 |
| Backend | FastAPI, Uvicorn |
| Agent orchestration | [mcpd](https://github.com/mozilla-ai/mcpd) (MCP server lifecycle management), [TinyAgent](https://github.com/mozilla-ai/tinyagent) |
| Retrieval | Local vector store (JSON) with TF-IDF-backed embeddings, cosine similarity |
| Tool servers (MCP) | `rag` — local document search · `ddgs` — key-free web search (text/news/images/videos/books + content extraction) |
| LLM | Groq (`llama-3.3-70b-versatile`, with automatic fallback to smaller models under rate limits) |
| Persistence | SQLite (query/answer history) |

## Project structure

```
frontend-next/     Next.js UI
backend/            FastAPI app — chat routing, upload, quiz, revision, history endpoints
agent/              Local RAG agent, quiz agent, revision agent (TinyAgent-based)
database/           SQLite history logging
scripts/            Corpus ingestion (chunking + embedding)
tools/ddgs-mcp-server/   Custom MCP server for key-free web search
eval/               Evaluation harness for routing accuracy and answer quality
corpus/             Uploaded source documents (gitignored at runtime)
.mcpd.toml          Declarative MCP server configuration
```

## Running locally

```bash
# 1. Install the local RAG MCP server as a uv tool
uv tool install --editable . --force

# 2. Install the web search MCP server
uv tool install --editable ./tools/ddgs-mcp-server --force

# 3. Start the MCP daemon
mcpd daemon --dev --log-level=DEBUG
# API docs available at http://localhost:8090/docs

# 4. Set your Groq API key
export GROQ_API_KEY=your_key_here

# 5. Start the backend
cd backend && uvicorn app:app --reload

# 6. Start the frontend
cd frontend-next && npm install && npm run dev
```

## Evaluation

`eval/run_eval.py` runs a labeled query set across four routing categories — `LOCAL_ONLY`, `EXTERNAL_ONLY`, `HYBRID`, and `NEGATIVE` (queries with no good answer in either source) — and scores routing accuracy, answer quality, and source correctness against expected outcomes.

> **Note:** the current `eval_report.md` reflects a run that hit the Groq free-tier daily token cap partway through (visible in the error logs), not actual model/routing performance. Re-run with a fresh key/day for representative numbers.

## Origins

Built on top of a hackathon starter kit (local RAG + MCP + TinyAgent) and extended with quiz generation, revision-note generation, corpus management, query history, and a routing-accuracy evaluation harness.
