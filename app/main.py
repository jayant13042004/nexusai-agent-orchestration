from dotenv import load_dotenv
load_dotenv()
import os
import re
import uuid
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from starlette.middleware.base import BaseHTTPMiddleware
from .credentials import set_credentials, reset_credentials
from pydantic import BaseModel, Field
from . import db
from .agents import execute_task, deliver_approved_report

@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    yield

app = FastAPI(title="NexusAI", version="2.1.0", description="Human-in-the-loop autonomous research workflows", lifespan=lifespan)

class BYOKMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        # Keys travel only over HTTPS request headers and live only for this request.
        values = {
            "LLM_PROVIDER": request.headers.get("x-nexus-llm-provider", "groq"),
            "LLM_MODEL": request.headers.get("x-nexus-llm-model", ""),
            "GROQ_API_KEY": request.headers.get("x-nexus-groq-key", ""),
            "GOOGLE_API_KEY": request.headers.get("x-nexus-gemini-key", ""),
            "TAVILY_API_KEY": request.headers.get("x-nexus-tavily-key", ""),
            "RESEND_API_KEY": request.headers.get("x-nexus-resend-key", ""),
            "REPORT_FROM_EMAIL": request.headers.get("x-nexus-from-email", ""),
        }
        token = set_credentials(values)
        try:
            return await call_next(request)
        finally:
            reset_credentials(token)

app.add_middleware(BYOKMiddleware)

class TaskRequest(BaseModel):
    objective: str = Field(min_length=8, max_length=2000)

class ApprovalRequest(BaseModel):
    approved: bool
    recipient: str | None = Field(default=None, max_length=320)

def valid_email(value: str) -> bool:
    return bool(re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value or ""))

def run_existing(task_id: str, objective: str):
    try:
        state = execute_task(task_id, objective)
        db.update_task(task_id, state.get("status", "needs_review"), state)
        return state
    except Exception as e:
        db.log(task_id, "ERROR", "Orchestrator", "Task execution failed", str(e)[:1000])
        db.update_task(task_id, "failed", {"task_id": task_id, "objective": objective, "errors": [str(e)]})
        raise HTTPException(status_code=500, detail=f"Workflow execution failed: {e}")

@app.get("/health")
def health():
    return {"status": "ok", "service": "NexusAI", "email_configured": bool(os.getenv("RESEND_API_KEY") and os.getenv("REPORT_FROM_EMAIL")), "live_search_configured": bool(os.getenv("TAVILY_API_KEY"))}

@app.get("/config/status")
def config_status():
    return {"byok_enabled": True, "message": "Supply your own API keys in the Streamlit sidebar. Keys are not saved by NexusAI."}

@app.post("/tasks", status_code=201)
def create_task(payload: TaskRequest):
    task_id = str(uuid.uuid4())
    db.init_db()
    db.create_task(task_id, payload.objective, {"task_id": task_id, "objective": payload.objective})
    db.log(task_id, "INFO", "Orchestrator", "Task accepted", payload.objective)
    state = run_existing(task_id, payload.objective)
    return {"task_id": task_id, "status": state.get("status"), "plan": state.get("plan", []), "evaluation": state.get("evaluation", {}), "report": state.get("report", ""), "message": "Review the report. Email delivery is blocked until the quality checks pass and you approve it."}

@app.get("/tasks")
def tasks():
    return db.list_tasks()

@app.get("/tasks/{task_id}")
def task_detail(task_id: str):
    task = db.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    state = task["state"]
    return {"task_id": task_id, "objective": task["objective"], "status": task["status"], "plan": state.get("plan", []), "intent": state.get("intent"), "analysis": state.get("analysis", ""), "evaluation": state.get("evaluation", {}), "report": state.get("report", ""), "delivery_result": state.get("delivery_result"), "errors": state.get("errors", []), "findings": db.get_findings(task_id), "created_at": task["created_at"]}

@app.get("/tasks/{task_id}/logs")
def task_logs(task_id: str):
    if not db.get_task(task_id):
        raise HTTPException(status_code=404, detail="Task not found")
    return db.get_logs(task_id)

@app.post("/tasks/{task_id}/rerun")
def rerun_task(task_id: str):
    task = db.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if task["status"] not in ("needs_review", "failed"):
        raise HTTPException(status_code=409, detail=f"Task cannot be rerun from status: {task['status']}")
    db.clear_findings(task_id)
    db.log(task_id, "INFO", "Orchestrator", "Task rerun requested", "Starting a fresh research attempt")
    return run_existing(task_id, task["objective"])

@app.post("/tasks/{task_id}/approval")
def approval(task_id: str, payload: ApprovalRequest):
    task = db.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if not payload.approved:
        if task["status"] not in ("awaiting_approval", "needs_review"):
            raise HTTPException(status_code=409, detail=f"Task cannot be rejected from status: {task['status']}")
        state = task["state"]
        state["status"] = "rejected"
        db.update_task(task_id, "rejected", state)
        db.log(task_id, "WARN", "Human Approval", "Report rejected", "No email was sent")
        return {"task_id": task_id, "status": "rejected", "message": "Report rejected; no email was sent."}
    if task["status"] == "awaiting_approval":
        if not task["state"].get("evaluation", {}).get("passed"):
            raise HTTPException(status_code=409, detail="Quality checks have not passed. Rerun or review the task before approval.")
    elif task["status"] != "approved":
        raise HTTPException(status_code=409, detail=f"Task cannot be approved from status: {task['status']}")
    recipient = (payload.recipient or os.getenv("REPORT_TO_EMAIL", "")).strip()
    if not valid_email(recipient):
        raise HTTPException(status_code=422, detail="Enter your email address in the recipient field or configure REPORT_TO_EMAIL in .env.")
    state = task["state"]
    state["recipient"] = recipient
    state["status"] = "approved"
    db.update_task(task_id, "approved", state)
    db.log(task_id, "INFO", "Human Approval", "Approval granted", f"Recipient: {recipient}")
    approved_task = db.get_task(task_id)
    try:
        result = deliver_approved_report(approved_task)
        return {"task_id": task_id, "status": "completed", "delivery_result": result.get("delivery_result")}
    except Exception as e:
        # Keep the approved state so the user can correct Resend settings and retry safely.
        db.log(task_id, "ERROR", "Delivery", "Resend delivery failed", str(e)[:1000])
        raise HTTPException(status_code=502, detail=f"Email was not confirmed as sent. {e}")
