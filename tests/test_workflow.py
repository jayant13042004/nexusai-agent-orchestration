import os
import tempfile

_tmp = tempfile.NamedTemporaryFile(delete=False)
os.environ["DATABASE_PATH"] = _tmp.name
os.environ["LLM_PROVIDER"] = "none"
os.environ.pop("GROQ_API_KEY", None)
os.environ.pop("GOOGLE_API_KEY", None)
os.environ.pop("GEMINI_API_KEY", None)
os.environ.pop("TAVILY_API_KEY", None)
os.environ.pop("RESEND_API_KEY", None)
os.environ.pop("REPORT_FROM_EMAIL", None)

from app import db, agents

SOURCES = [
    {"title": "Latest conflict update and official statement", "url": f"https://news.example.com/story-{i}", "content": "Latest conflict developments reported by international news organisations, with official statements and verified updates.", "published_date": "2026-12-27"}
    for i in range(1, 5)
]

def fake_search(args):
    return SOURCES

def setup_function():
    db.init_db()
    agents._invoke_search = fake_search

def test_news_intent_is_preserved_and_report_cites_sources():
    task_id = "test-news-001"
    objective = "Give me the latest war news updates in the world"
    db.create_task(task_id, objective, {"task_id": task_id, "objective": objective})
    state = agents.execute_task(task_id, objective)
    assert state["intent"] == "news"
    assert "war" in " ".join(state["plan"]).lower() or "news" in " ".join(state["plan"]).lower()
    assert len(state["research"]) == 4
    assert all(x["url"] in state["report"] for x in SOURCES)
    assert state["evaluation"]["checks"]["source_links_in_report"] is True
    assert state["status"] == "awaiting_approval"

def test_no_fake_research_when_search_unavailable():
    agents._invoke_search = lambda args: (_ for _ in ()).throw(RuntimeError("Tavily key missing"))
    task_id = "test-no-search-001"
    objective = "Summarize current events in the world"
    db.create_task(task_id, objective, {"task_id": task_id, "objective": objective})
    state = agents.execute_task(task_id, objective)
    assert state["research"] == []
    assert state["status"] == "needs_review"
    assert "will not invent" in state["report"].lower()

def test_delivery_is_blocked_without_explicit_approval():
    try:
        agents.deliver_approved_report({"id": "x", "status": "awaiting_approval", "state": {"report": "hello"}})
        assert False, "Delivery should be blocked before approval"
    except ValueError as exc:
        assert "approval" in str(exc).lower()
