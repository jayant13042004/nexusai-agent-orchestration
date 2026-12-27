# NexusAI — Autonomous AI Agent & Workflow Automation Platform

**An intent-aware, human-in-the-loop AI research and workflow automation system.**

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Open%20NexusAI-blue?style=for-the-badge)](https://nexusai-agent-orchestration-jayant.streamlit.app/)

NexusAI is an AI-powered research workflow application that transforms complex user requests into structured, evidence-backed reports.

A user submits a task, and NexusAI detects its intent, creates a task-specific execution plan, searches live sources, stores evidence, synthesizes findings, generates a cited report, evaluates its quality, and waits for explicit human approval before sending the report through Resend.

The platform combines agentic workflows, tool calling, live web research, persistent state, quality evaluation, and human oversight into one application.

**Live Application:**  
https://nexusai-agent-orchestration-jayant.streamlit.app/

**Author:** Jayant Jagtap

---

## Table of Contents

- [Key Features](#key-features)
- [How It Works](#how-it-works)
- [Architecture](#architecture)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
- [Environment Configuration](#environment-configuration)
- [Email Configuration with Resend](#email-configuration-with-resend)
- [Running the Application](#running-the-application)
- [Docker Support](#docker-support)
- [Testing](#testing)
- [API Endpoints](#api-endpoints)
- [Deployment](#deployment)
- [Engineering Highlights](#engineering-highlights)
- [Limitations and Future Improvements](#limitations-and-future-improvements)
- [Author](#author)

---

## Key Features

### 1. Intent-Aware Task Planning
- Understands the user's research objective.
- Identifies different research intents, including current news, market research, and general research.
- Creates task-specific execution plans.
- Preserves the original topic throughout the workflow.

### 2. Live Web Research
- Integrates Tavily for live web search.
- Uses news-focused search for current-news requests.
- Avoids irrelevant competitor and pricing queries for unrelated tasks.
- Deduplicates research sources.
- Validates source URLs and stores publication dates.
- Does not substitute fabricated or hard-coded demo sources when live research is unavailable.

### 3. Evidence-Based Analysis
- Stores research evidence and workflow state in SQLite.
- Synthesizes information gathered from multiple sources.
- Generates findings based on available evidence.
- Avoids unsupported claims, fabricated interviews, and invented dates.

### 4. Automated Report Generation
- Generates structured research reports.
- Includes source links and references.
- Preserves the context of the original user request.
- Produces reports suitable for review and email delivery.

### 5. Quality Evaluation
NexusAI evaluates generated reports using explicit quality checks, including:

- Research source availability.
- Multiple sources.
- Valid source URLs.
- Source citations and links.
- Analysis generation.
- Report length.
- Relevance to the original task.

Tasks that fail quality checks are marked `needs_review` and cannot proceed to email delivery.

### 6. Human-in-the-Loop Approval
- Requires explicit human approval before sending an email.
- Allows users to reject reports.
- Prevents failed or unapproved reports from being emailed.
- Supports retrying delivery after failures.
- Uses Resend idempotency keys to reduce duplicate email delivery after timeouts.

### 7. Email Delivery with Resend
- Sends approved reports through the Resend API.
- Supports configurable recipient addresses.
- Records email delivery status.
- Keeps delivery failures visible and retryable.

### 8. Workflow Monitoring Dashboard
The Streamlit dashboard provides:

- System configuration and integration status.
- Task history.
- Generated reports.
- Execution plans.
- Research evidence.
- Quality evaluation results.
- Workflow execution logs.
- Email delivery status.

---

## How It Works

A typical NexusAI workflow follows these steps:

1. **User submits a task** — The user describes a research or business objective.
2. **Intent detection** — The system identifies the type of task.
3. **Planning** — The planner creates a task-specific execution plan.
4. **Research** — The researcher uses Tavily to retrieve relevant live sources.
5. **Evidence storage** — Sources and workflow state are persisted in SQLite.
6. **Analysis** — The system synthesizes the collected evidence.
7. **Report generation** — A structured report is created with source links.
8. **Quality evaluation** — The evaluator checks relevance, sources, citations, and report completeness.
9. **Human approval** — The user reviews and approves or rejects the report.
10. **Email delivery** — Approved reports are sent through Resend.

---

## Architecture

```mermaid
graph TD
    U[Streamlit Dashboard] --> API[FastAPI Backend]

    API --> P[Intent-Aware Planner]
    P --> R[Researcher + Model Tool Selection]

    R --> T[Tavily Live Search]
    T --> DB[(SQLite Evidence, State and Logs)]

    R --> A[Analyst]
    A --> W[Report Writer + Source Links]

    W --> E[Quality Evaluator]

    E -->|Pass| H[Human Approval]
    E -->|Fail| Q[Needs Review / Rerun]

    H -->|Approve| D[Resend Email API]
    H -->|Reject| X[Rejected - No Email]
```

### Main Components

| Component | Responsibility |
|---|---|
| Streamlit | User interface and workflow monitoring |
| FastAPI | Backend API and task orchestration |
| Planner | Intent detection and task-specific planning |
| Researcher | Live research and tool selection |
| Tavily | Web and news search |
| Analyst | Evidence synthesis |
| Report Writer | Structured report generation |
| Evaluator | Report quality checks |
| SQLite | Evidence, task state, and execution logs |
| Human Approval | Approval and rejection control |
| Resend | Outbound email delivery |

---

## Technology Stack

| Category | Technologies |
|---|---|
| Language | Python |
| Agent Orchestration | LangGraph |
| Backend | FastAPI |
| Frontend | Streamlit |
| LLM Providers | Groq / Google Gemini |
| Web Research | Tavily |
| Database | SQLite |
| Email Delivery | Resend API |
| Containerization | Docker, Docker Compose |
| Testing | Pytest |
| Version Control | Git, GitHub |

---

## Project Structure

```text
NexusAI/
│
├── app/
│   ├── main.py
│   ├── llm.py
│   ├── tools.py
│   └── ...
│
├── src/
│   └── ...
│
├── data/
│   └── ...
│
├── tests/
│   └── ...
│
├── streamlit_app.py
│
├── requirements.txt
├── pyproject.toml
├── uv.lock
│
├── Dockerfile
├── docker-compose.yml
│
├── .env.example
├── .gitignore
├── .python-version
└── README.md
```

---

## Getting Started

### Prerequisites

Install the following:

- Python 3.11 or 3.12.
- Git.
- Visual Studio Code (recommended).
- Docker Desktop (optional, for containerized execution).

### 1. Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/nexusai-agent-orchestration.git
```

Navigate into the project:

```bash
cd nexusai-agent-orchestration
```

### 2. Create a Virtual Environment

**Windows PowerShell:**

```powershell
py -3.11 -m venv .venv
```

Activate it:

```powershell
.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Then activate again.

### 3. Install Dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create your local environment file:

```powershell
Copy-Item .env.example .env
```

Open `.env` and configure your API keys.

---

## Environment Configuration

NexusAI supports Groq and Google Gemini as LLM providers.

### Live Research — Tavily

Create a Tavily API key and configure:

```env
TAVILY_API_KEY=your_tavily_api_key
```

Live research requires a valid Tavily API key.

If live research is unavailable, NexusAI reports the failure instead of using fabricated fallback sources.

### LLM Provider — Groq

```env
LLM_PROVIDER=groq
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=llama-3.3-70b-versatile
```

### LLM Provider — Google Gemini

```env
LLM_PROVIDER=gemini
GOOGLE_API_KEY=your_google_ai_studio_key
GEMINI_MODEL=gemini-2.5-flash
```

### No-LLM Local Mode

For a deterministic, no-LLM local run:

```env
LLM_PROVIDER=none
```

Live web research still requires Tavily.

**Security:** Never commit your `.env` file or expose API keys in source code, logs, screenshots, or public repositories.

---

## Email Configuration with Resend

NexusAI uses Resend as an outbound email service.

Resend does not connect to, read, or log in to your Gmail or Outlook inbox. It only sends emails to the recipient address provided by the user.

### Option A — Test with Resend's Default Sender

1. Create a Resend account.
2. Generate an API key with Sending access.
3. Add the key to `.env`.
4. Use Resend's default test sender.
5. Enter the email address associated with your Resend account as the recipient.

Example:

```env
RESEND_API_KEY=re_your_actual_key
REPORT_FROM_EMAIL=onboarding@resend.dev
REPORT_TO_EMAIL=your_resend_account_email@example.com
```

The `onboarding@resend.dev` test sender is restricted to the email address associated with your Resend account.

### Option B — Send to Other Email Addresses

For production email delivery:

1. Add a domain you own in Resend.
2. Configure the DNS records provided by Resend.
3. Wait until the domain is verified.
4. Use an email address belonging to your verified domain as the sender.
5. Enter the desired recipient address in NexusAI.

Example:

```env
RESEND_API_KEY=re_your_actual_key
REPORT_FROM_EMAIL=NexusAI <reports@mail.yourdomain.com>
REPORT_TO_EMAIL=recipient@example.com
```

The recipient address is configurable through the dashboard.

You do not need Gmail OAuth or your email account password.

---

## Running the Application

NexusAI uses two services: the FastAPI backend and Streamlit frontend.

### Terminal 1 — Start the Backend

```bash
uvicorn app.main:app --reload
```

Backend:

```text
http://localhost:8000
```

Interactive API documentation:

```text
http://localhost:8000/docs
```

### Terminal 2 — Start the Frontend

```bash
streamlit run streamlit_app.py
```

Frontend:

```text
http://localhost:8501
```

Open the frontend in your browser and submit a research task.

After changing `.env`, restart the FastAPI process.

---

## Docker Support

NexusAI includes:

- `Dockerfile`
- `docker-compose.yml`

These files support containerized application setup.

To build and start the configured services:

```bash
docker compose up --build
```

To stop the services:

```bash
docker compose down
```

Refer to the Docker configuration files for the actual service definitions, ports, and environment settings.

---

## Testing

Run the test suite:

```bash
python -m pytest -q
```

The tests use mocked search results and do not send real emails.

Test coverage includes:

- News-intent preservation.
- Source citation behavior.
- Prevention of fake research fallback.
- Approval-gate behavior.

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/tasks` | Create and execute a workflow |
| GET | `/tasks` | List workflows |
| GET | `/tasks/{task_id}` | Retrieve task, report, research, and evaluation |
| GET | `/tasks/{task_id}/logs` | Retrieve workflow execution logs |
| POST | `/tasks/{task_id}/rerun` | Rerun a failed or `needs_review` task |
| POST | `/tasks/{task_id}/approval` | Approve or reject a quality-passing report |
| GET | `/config/status` | Check non-secret integration readiness |

Interactive API documentation is available at:

```text
http://localhost:8000/docs
```

---

## Deployment

NexusAI can be deployed using separate frontend and backend services.

### Backend — Render

- Connect the GitHub repository to Render.
- Create a Web Service.
- Select Docker as the runtime when deploying with the included Dockerfile.
- Configure the required environment variables.
- Deploy the backend.

### Frontend — Streamlit Community Cloud

- Connect the same GitHub repository.
- Select `streamlit_app.py` as the main file.
- Configure the backend URL:

```toml
API_BASE_URL = "https://YOUR-BACKEND-URL"
```

- Deploy the Streamlit application.

The frontend communicates with the deployed FastAPI backend over HTTPS.

### Live Deployment

**Try NexusAI here:**

https://nexusai-agent-orchestration-jayant.streamlit.app/

---

## Engineering Highlights

This project demonstrates practical implementation of:

- Agentic AI workflow orchestration.
- Intent-aware planning and execution.
- LLM-powered reasoning and tool selection.
- External API and live web-search integration.
- Evidence collection and source traceability.
- Persistent task state and execution logs.
- Quality-gated workflow execution.
- Human-in-the-loop approval.
- Retry and failure-handling mechanisms.
- API-based email delivery.
- Backend and frontend separation.
- Docker-based deployment.

---

## Limitations and Future Improvements

NexusAI is a portfolio-focused implementation. Some areas can be strengthened further for production use.

### Current Limitations

- The quality evaluator uses lightweight heuristics and cannot guarantee factual correctness.
- News research is limited by the search provider's available results and recency.
- Breaking news can change quickly; source links should be reviewed before relying on a generated briefing.
- The workflow is designed primarily for a portfolio demonstration rather than high-concurrency production workloads.

### Potential Improvements

- Add a curated evaluation benchmark and human-rated factuality checks.
- Introduce authentication and per-user authorization.
- Add rate limiting and stronger task isolation.
- Use background workers for long-running workflows.
- Add persistent LangGraph checkpoints.
- Introduce stronger secret management.
- Add delivery webhooks and more robust email status tracking.
- Expand observability and workflow performance metrics.

---

## Author

**Jayant Jagtap**

AI Engineer | Generative AI | Agentic AI | Python | Backend Development

Interested in building practical AI systems that combine intelligent reasoning, automation, and reliable software engineering.

---

⭐ If you find this project interesting, consider giving the repository a star!

**NexusAI — From a user request to an evidence-backed, approval-ready workflow.**