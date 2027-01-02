# Alumnx AI CareerMate

A React + FastAPI starter for the Alumnx AI FDE Talent Hunt.

## Requirements
- Python 3.10+
- Node.js 20+ (recommended)

## Run the backend
From the project root:

```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Backend docs: http://localhost:8000/docs  
Health check: http://localhost:8000/api/health

## Run the frontend
Open a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open the Vite URL shown in the terminal (normally http://localhost:5173).
Set `VITE_API_BASE_URL` in `frontend/.env` to the backend origin (for example, `http://127.0.0.1:8000`). The frontend appends `/api/...` to that value. Restart Vite after changing the file. If the variable is empty, Vite proxies `/api` requests to the local backend on port `8000`.

For Vercel, configure `VITE_API_BASE_URL` in the project's environment variables if the backend is hosted separately. For Docker Compose, leave it unset so the browser uses the same-origin `/api` path, which Nginx proxies to the backend container.

## Run with Docker Compose

The Compose stack runs the frontend, FastAPI backend, and PostgreSQL with a persistent database volume. Copy `backend/.env.example` to `backend/.env`, set `AUTH_SECRET_KEY`, and set `POSTGRES_PASSWORD` to a URL-safe random value (for example, generate one with `python -c "import secrets; print(secrets.token_urlsafe(32))"`). Configure `ALUMNX_MCP_URL` and `GEMINI_API_KEY` there only when those integrations are enabled. Start the stack from the project root:

```bash
docker compose --env-file backend/.env up --build
```

Open http://127.0.0.1:8080. The frontend proxies API traffic internally, and the PostgreSQL data is retained in the `careermate-postgres` volume. The stack binds to localhost by default; public hosting should terminate HTTPS at a trusted reverse proxy and use managed secrets, backups, and access controls.

## Current status
The Knowledge Base chatbot includes conversation context, persistent chat history, and concise summaries grounded in linked public pages from the official Alumnx AI Labs website. Answers include source URLs, and unsupported questions still receive an explicit “not available” response. Review `backend/knowledge/alumnx.json` when official pages change and add only facts supported by the linked source. Gemini can ground answers in retrieved documents when `GEMINI_API_KEY` is configured. PDF and DOCX resume analysis extracts contact details, sections, and skills locally. Gemini-generated resume insights are optional, require explicit UI consent, redact detected name/email/phone fields, and are included in token/cost tracking.

Alumnx Jobs MCP search is available through the search-only tools `search_jobs_by_keyword` and `search_jobs_by_resume` when `ALUMNX_MCP_URL` is configured. Job listings are ranked and displayed only from MCP results. Application and job-posting tools are blocked by the backend integration.

The admin analytics dashboard reports conversations, users, common questions, human feedback, AI-evaluated sentiment, token usage by AI operation, and estimated API costs. Its overview is all-time; it does not imply date-filtered or time-series data that the API does not provide.

The dashboard also shows total tokens and token usage per AI operation. Gemini token counts use API `usageMetadata` when available; otherwise approximate counts are labeled estimated. Knowledge Base-only replies consume no Gemini tokens. Gemini costs are estimates based on configurable per-million-token rates and are explicitly labeled as estimated.

### Backend service layout

HTTP routers are kept as API adapters in `backend/app/routers/`. Application logic lives in focused modules under `backend/app/services/`:

- `authentication.py` — password hashing, signed bearer tokens, and authenticated-user/admin dependencies.
- `chat_management.py`, `gemini_integration.py`, and `knowledge_retrieval.py` — conversation flow, Gemini calls, and local Knowledge Base retrieval.
- `resume_parsing.py` and `resume_analysis.py` — document text extraction and resume insights.
- `mcp_jobs.py` and `job_ranking.py` — MCP protocol integration and relevance ranking.
- `token_tracking.py` — token usage records and estimated Gemini costs.
- `sentiment_analysis.py`, `feedback_management.py`, and `analytics.py` — sentiment evaluation, feedback persistence, and dashboard aggregation.

### Local security configuration

Copy `backend/.env.example` to `backend/.env`, then set:

- `AUTH_SECRET_KEY` to a random secret (generate one with `python -c "import secrets; print(secrets.token_urlsafe(48))"`).
- `GEMINI_API_KEY` and `ALUMNX_MCP_URL` only in this backend environment file when those integrations are enabled.

Signup and login use PBKDF2 password hashes and one-hour signed bearer tokens. The browser keeps tokens in session storage. Chat history, feedback, and resume analysis are scoped to the signed-in user; analytics requires an administrator account. Resume files are parsed in memory, validated by file signature/container structure and size/page limits, and are not saved as raw uploads. Only the extracted analysis is stored.

To grant admin access, first create and verify the intended account, then run `python -m app.cli promote-admin person@example.com` from the `backend` directory. Signup never grants administrator privileges based on a user-supplied email address.

Email verification, password reset, and built-in rate limiting are not implemented. Treat this as a development/demo app until those controls are added for public deployment. The `.env` file and local database are ignored by Git. Never copy secrets or personal integration URLs into frontend variables, source files, screenshots, issue reports, or commits. For production, deploy behind HTTPS, use a managed secret store, a production database and centralized rate limiting, and provision admin accounts through a controlled operator workflow.

### Project map

```text
backend/
  app/
    database/          SQLite/PostgreSQL schema and additive migrations
    routers/           FastAPI endpoints (auth, chat, jobs, resume, analytics)
    services/          Authentication, AI, RAG, parsing, MCP, analytics
    main.py            FastAPI app and router registration
    cli.py             Operator-only account administration
  knowledge_base/      Local grounding data
  requirements.txt
frontend/
  src/
    services/api.js    Backend API client and session auth
    App.jsx            Page navigation and application views
    styles.css         Responsive application styling
```

### Validation and deployment status

Run the frontend production build with `npm run build` in `frontend/`. From `backend/`, install test dependencies with `pip install -r requirements-dev.txt`, run `python -m unittest discover -s tests -v`, and compile with `python -m compileall app`. Local development defaults to SQLite; the Compose stack uses PostgreSQL. Existing SQLite records are not automatically copied into a new PostgreSQL volume. Compose provides a portable container deployment baseline, but no provider-specific cloud deployment is configured.

## Secrets
Copy `backend/.env.example` to `backend/.env` and add your own credentials locally. Never commit `.env`, API keys, or your personal Alumnx MCP URL.
