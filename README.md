# NexusAI — Autonomous AI Agent & Workflow Automation Platform

NexusAI is a human-in-the-loop research workflow application. A user submits a task; the system detects its intent, creates a task-specific plan, searches live sources, stores evidence, synthesizes findings, writes a cited report, evaluates quality, and pauses for explicit approval before sending an email through Resend.

## What was fixed in this edition

- Removed the hard-coded food-delivery demo search corpus. NexusAI now uses Tavily live search or clearly reports that live research is unavailable; it does not invent fallback sources.
- Added intent detection for current news, market research and general research. News tasks use Tavily's news topic and a recent time window instead of competitor/pricing query suffixes.
- Added source deduplication, publication-date storage, URL validation and canonical source links in every report.
- Improved prompts to preserve the user's topic and prohibit unsupported facts, invented interviews and invented dates.
- Replaced the old "contains http" evaluator with explicit checks for multiple sources, valid URLs, source links, analysis, report length and relevance. Failed tasks stay in `needs_review` and cannot be emailed.
- Added a rerun endpoint for failed/needs-review tasks after configuration is corrected.
- Fixed approval semantics: no placeholder recipient, approval required, delivery failures are logged and remain retryable, and Resend idempotency keys reduce duplicate sends after timeouts.
- Rebuilt the Streamlit dashboard with system configuration, task history, report, plan/research, quality checks, execution logs and email-delivery views.

## Architecture

```mermaid
graph TD
  U[Streamlit dashboard] --> API[FastAPI]
  API --> P[Intent-aware Planner]
  P --> R[Researcher + model tool selection]
  R --> T[Tavily live search]
  T --> DB[(SQLite evidence + state + logs)]
  R --> A[Analyst]
  A --> W[Report Writer + source links]
  W --> E[Quality Evaluator]
  E -->|Pass| H[Human approval]
  E -->|Fail| Q[Needs review / rerun]
  H -->|Approve| D[Resend API]
  H -->|Reject| X[Rejected; no email]
```

## Setup (Windows PowerShell)

Use Python 3.11 or 3.12 for the smoothest dependency compatibility.

```powershell
# From the extracted nexusai folder
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env`. Keep secrets private and never commit `.env`.

### Live research

Set `TAVILY_API_KEY` to a Tavily API key. Without it, research fails clearly and the task remains `needs_review`; no demo corpus is substituted for live facts.

### LLM provider

Groq:

```env
LLM_PROVIDER=groq
GROQ_API_KEY=your_groq_key
GROQ_MODEL=llama-3.3-70b-versatile
```

Gemini:

```env
LLM_PROVIDER=gemini
GOOGLE_API_KEY=your_google_ai_studio_key
GEMINI_MODEL=gemini-2.5-flash
```

For a deterministic, no-LLM local run, set `LLM_PROVIDER=none`. Live search still requires Tavily.

## Configure Resend to email your inbox

Resend is an outbound email API. It does **not** connect to, read, or log in to your Gmail/Outlook inbox. NexusAI only needs permission to send an email to the recipient address you enter.

### Option A — simplest test (no domain purchase)

1. In Resend, create an API key with **Sending access**.
2. Put it in `.env` as `RESEND_API_KEY=re_...`.
3. Keep `REPORT_FROM_EMAIL=onboarding@resend.dev`.
4. Enter the **same email address you used to register your Resend account** in the dashboard's recipient field.
5. Restart FastAPI and run a new task. Review the report, then click **Approve & email me this report**.

Resend's `onboarding@resend.dev` sandbox sender is restricted to the email address associated with your Resend account. It will not send to arbitrary Gmail/Outlook addresses.

### Option B — send to another inbox / production setup

1. Add a domain you own in Resend → Domains.
2. Add the DNS records Resend provides (typically DKIM and SPF/Return-Path) at your domain registrar/DNS host.
3. Wait until Resend marks the domain verified.
4. Set `REPORT_FROM_EMAIL` to an address on that verified domain, e.g. `NexusAI <reports@mail.yourdomain.com>`.
5. Keep `RESEND_API_KEY` in `.env`; enter your desired recipient email in the dashboard.

You do not need to connect Gmail via OAuth or provide your email password for either option.

Example `.env` email settings:

```env
RESEND_API_KEY=re_your_actual_key
REPORT_FROM_EMAIL=onboarding@resend.dev
REPORT_TO_EMAIL=the_email_used_for_your_resend_account
```

`REPORT_TO_EMAIL` is only a dashboard default. You can type another recipient in the UI, subject to Resend's sender-domain restrictions.

## Run the application

Terminal 1 — API:

```powershell
uvicorn app.main:app --reload
```

Terminal 2 — dashboard:

```powershell
streamlit run streamlit_app.py
```

Open `http://localhost:8501`. API docs: `http://localhost:8000/docs`.

After changing `.env`, stop and restart the FastAPI process. The API key is read server-side and is never sent to the browser.

## Tests

```powershell
python -m pytest -q
```

The tests use mocked search results and do not send real email. They cover news-intent preservation, source citations, no-fake-research behaviour and the approval gate.

## API

- `POST /tasks` — create and execute a workflow.
- `GET /tasks` — list workflows.
- `GET /tasks/{task_id}` — task/report/research/evaluation.
- `GET /tasks/{task_id}/logs` — execution trace.
- `POST /tasks/{task_id}/rerun` — rerun a `needs_review` or failed task.
- `POST /tasks/{task_id}/approval` — reject or approve/send a quality-passing report.
- `GET /config/status` — non-secret integration readiness indicators.

## Honest limitations

- The quality evaluator is a lightweight heuristic, not a guarantee of factual correctness. A stronger production system should use a curated benchmark and human-rated factuality/relevance.
- News search is bounded to recent results from the provider; breaking stories can change quickly. Always open the source links before relying on a briefing.
- The local synchronous workflow is designed for a portfolio demo. Production would add authentication, per-user authorization, background jobs, rate limiting, persistent graph checkpoints, secret management and delivery webhooks.

## Resume bullet (use after locally testing)

**Built NexusAI, a human-in-the-loop agentic research platform using LangGraph, FastAPI and Streamlit; implemented intent-aware planning, model-directed tool selection, Tavily live search, source persistence/citations, quality-gated workflows, execution tracing and approval-gated Resend email delivery.**
