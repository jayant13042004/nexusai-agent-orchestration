from dotenv import load_dotenv
load_dotenv()
import json
import re
from typing import TypedDict
from langgraph.graph import StateGraph, END
from .llm import get_chat_model
from . import db
from .tools import web_search, save_research_finding, send_report

class WorkflowState(TypedDict, total=False):
    task_id: str
    objective: str
    intent: str
    plan: list[str]
    research: list[dict]
    analysis: str
    report: str
    evaluation: dict
    eval_attempt: int
    status: str
    recipient: str
    delivery_result: dict
    tool_calls: int
    errors: list[str]

NEWS_TERMS = {"news", "war", "conflict", "latest", "today", "breaking", "update", "updates", "current", "happening"}

def classify_intent(objective: str) -> str:
    words = set(re.findall(r"[a-z]+", objective.lower()))
    if words & NEWS_TERMS:
        return "news"
    if any(w in objective.lower() for w in ("competitor", "market research", "pricing comparison", "industry analysis")):
        return "market_research"
    return "general_research"

def _log(s, level, agent, event, details=""):
    db.log(s["task_id"], level, agent, event, details)

def _model():
    return get_chat_model()

def _fallback_plan(intent, objective):
    if intent == "news":
        return ["Identify the regions, conflicts and time window implied by the request", "Search recent reporting from established news organisations", "Compare reports and separate confirmed facts from claims or uncertainty", "Summarise the latest developments with publication dates and source links", "Check source coverage and clearly state information gaps"]
    if intent == "market_research":
        return ["Define the market, geography and comparison criteria", "Identify relevant companies and primary sources", "Collect evidence on products, pricing and positioning", "Compare findings and distinguish evidence from assumptions", "Prepare a cited report with limitations and recommendations"]
    return ["Clarify the objective and identify the information needed", "Search relevant and credible public sources", "Collect and store source evidence and publication dates", "Synthesize findings and identify uncertainty", "Prepare and evaluate a cited report"]

def planner(s: WorkflowState):
    intent = classify_intent(s["objective"])
    _log(s, "INFO", "Planner", "Planning started", f"intent={intent}; objective={s['objective']}")
    plan = _fallback_plan(intent, s["objective"])
    llm = _model()
    if llm:
        try:
            prompt = f"""You are planning a research workflow. Keep the user's intent unchanged.
Do not convert news/current-events requests into market research.
Return exactly 5 concise numbered steps.
Detected intent: {intent}
User objective: {s['objective']}"""
            answer = llm.invoke(prompt).content
            parsed = [re.sub(r"^\s*\d+[.)-]?\s*", "", x).strip() for x in str(answer).splitlines() if x.strip()]
            if 3 <= len(parsed) <= 7:
                plan = parsed
        except Exception as e:
            _log(s, "WARN", "Planner", "LLM fallback", str(e)[:500])
    _log(s, "INFO", "Planner", "Plan created", " | ".join(plan))
    return {"intent": intent, "plan": plan, "status": "running", "tool_calls": s.get("tool_calls", 0), "errors": s.get("errors", [])}

def _invoke_search(args):
    return web_search.invoke(args)

def _search_query(intent, objective):
    if intent == "news":
        return f"Latest verified news developments: {objective}. Include reporting from established international news organisations, exact event details, publication dates and official statements where relevant."
    if intent == "market_research":
        return f"{objective}. Focus on the named market, companies, official product pages, pricing and recent developments."
    return f"{objective}. Find authoritative and relevant sources, primary documentation where possible, and recent evidence."

def researcher(s: WorkflowState):
    _log(s, "INFO", "Researcher", "Research started", f"intent={s.get('intent','general_research')}")
    intent = s.get("intent", "general_research")
    query = _search_query(intent, s["objective"])
    search_args = {"query": query, "topic": "news" if intent == "news" else "general", "time_range": "week" if intent == "news" else "month"}
    try:
        # Let the configured model choose/refine the search tool call, while enforcing
        # the intent-specific topic and time window in application code.
        llm = _model()
        if llm:
            try:
                response = llm.bind_tools([web_search]).invoke(
                    f"Call web_search exactly once with a focused query for this {intent} task. "
                    f"Do not change the user's intent. Objective: {s['objective']}"
                )
                calls = getattr(response, "tool_calls", []) or []
                chosen = next((c for c in calls if c.get("name") == "web_search"), None)
                if chosen and isinstance(chosen.get("args"), dict) and chosen["args"].get("query"):
                    search_args["query"] = str(chosen["args"]["query"])[:1000]
            except Exception as tool_error:
                _log(s, "WARN", "Researcher", "Model tool selection fallback", str(tool_error)[:500])
        results = _invoke_search(search_args)
        s["tool_calls"] = s.get("tool_calls", 0) + 1
    except Exception as e:
        msg = str(e)
        _log(s, "ERROR", "Researcher", "Search failed", msg[:1000])
        return {"research": [], "errors": s.get("errors", []) + [msg]}
    # Deduplicate URLs and discard empty snippets.
    unique, seen = [], set()
    for item in results:
        url = item.get("url", "").strip()
        if url and url not in seen and item.get("content", "").strip():
            seen.add(url); unique.append(item)
    for item in unique:
        try:
            save_research_finding.invoke({"task_id": s["task_id"], "source": item["url"], "title": item.get("title", "Untitled"), "content": item.get("content", ""), "published_date": item.get("published_date", "")})
            s["tool_calls"] = s.get("tool_calls", 0) + 1
        except Exception as e:
            _log(s, "WARN", "Researcher", "Database write failed", str(e)[:500])
    _log(s, "INFO", "Researcher", "Research completed", f"{len(unique)} unique sources collected")
    return {"research": unique, "tool_calls": s.get("tool_calls", 0), "errors": s.get("errors", [])}

def analyst(s: WorkflowState):
    _log(s, "INFO", "Analyst", "Analysis started")
    findings = s.get("research", [])
    evidence = "\n\n".join(f"TITLE: {x.get('title')}\nDATE: {x.get('published_date') or 'Date not supplied'}\nURL: {x.get('url')}\nSNIPPET: {x.get('content')}" for x in findings)
    if not findings:
        analysis = "No live research evidence was retrieved. This task cannot be treated as factually completed. Configure TAVILY_API_KEY, check connectivity, and rerun."
    else:
        llm = _model()
        if llm:
            try:
                prompt = f"""Synthesize ONLY the supplied source evidence for the user's objective.
Do not add outside facts, invented interviews, unsupported dates, casualty figures,
or claims not present in sources. For current events, distinguish confirmed reporting,
official claims and unknowns. Mention disagreements and source dates.

OBJECTIVE: {s['objective']}

SOURCES:
{evidence}"""
                analysis = str(llm.invoke(prompt).content)
            except Exception as e:
                analysis = "LLM analysis unavailable; evidence excerpts are listed without additional inference.\n\n" + evidence
                _log(s, "WARN", "Analyst", "LLM fallback", str(e)[:500])
        else:
            analysis = "Live source excerpts (not independently fact-checked by an LLM):\n\n" + evidence
    _log(s, "INFO", "Analyst", "Analysis completed", f"{len(findings)} findings reviewed")
    return {"analysis": analysis}

def _source_section(s):
    lines = ["## Sources"]
    for i, x in enumerate(s.get("research", []), 1):
        date = f" — {x.get('published_date')}" if x.get("published_date") else ""
        lines.append(f"{i}. [{x.get('title') or 'Source'}]({x.get('url')}){date}")
    return "\n".join(lines)

def _fallback_report(s):
    intent = s.get("intent", "general_research")
    title = "Current News Briefing" if intent == "news" else "Research Report"
    if not s.get("research"):
        return (f"# {title}\n\n## Request\n{s['objective']}\n\n## Status: Research unavailable\n"
                "NexusAI did not retrieve live sources, so it will not invent a briefing or present this task as complete. "
                "Configure TAVILY_API_KEY and rerun.\n\n## Error details\n" + "\n".join(s.get("errors", [])))
    intro = "This briefing summarises the recent source excerpts retrieved for the request. It is not a substitute for checking the linked articles, and reports may be updated as events develop." if intent == "news" else "This report summarises the evidence retrieved for the request."
    return f"# {title}\n\n## Request\n{s['objective']}\n\n## Summary\n{intro}\n\n## Analysis\n{s.get('analysis','No analysis generated.')}\n\n## Limitations\nOnly the linked source excerpts were available to this run. Publication dates may be missing; claims have not been independently verified beyond the source material.\n\n{_source_section(s)}"

def report_writer(s: WorkflowState):
    _log(s, "INFO", "Report Writer", "Report generation started")
    report = _fallback_report(s)
    llm = _model()
    if llm and s.get("research"):
        try:
            evidence = "\n\n".join(f"[{i}] {x.get('title')} | {x.get('published_date') or 'date unknown'} | {x.get('url')}\n{x.get('content')}" for i, x in enumerate(s['research'], 1))
            prompt = f"""Write a clear, concise Markdown report answering the exact user request.
Do not change the topic. Use only supplied evidence; do not invent interviews, statistics,
dates or events. Mark uncertainty explicitly. Cite claims inline as [1], [2] etc.
Do not create a source that is not in the evidence. Include executive summary and limitations.

OBJECTIVE: {s['objective']}
INTENT: {s.get('intent')}
ANALYSIS: {s.get('analysis')}
SOURCES:
{evidence}"""
            generated = str(llm.invoke(prompt).content).strip()
            # Always append canonical source links from the retrieved records.
            report = generated + "\n\n" + _source_section(s)
        except Exception as e:
            _log(s, "WARN", "Report Writer", "LLM fallback", str(e)[:500])
    _log(s, "INFO", "Report Writer", "Report generated", f"{len(report)} characters")
    return {"report": report}

def evaluator(s: WorkflowState):
    report, research = s.get("report", ""), s.get("research", [])
    urls = [x.get("url", "") for x in research if x.get("url", "").startswith(("http://", "https://"))]
    lower_report = report.lower()
    cited = bool(urls) and all(url in report for url in urls)
    objective_terms = {w for w in re.findall(r"[a-z]{3,}", s.get("objective", "").lower()) if w not in {"about", "give", "latest", "update", "updates", "world", "please", "tell", "the", "and", "for", "from", "with", "what", "news"}}
    evidence_text = " ".join((x.get("title", "") + " " + x.get("content", "")) for x in research).lower()
    evidence_terms = set(re.findall(r"[a-z]{3,}", evidence_text))
    synonym_groups = [{"war", "conflict", "military", "armed", "combat"}, {"news", "reporting", "developments", "updates"}, {"russia", "ukraine", "moscow", "kyiv"}]
    matched = len(objective_terms & evidence_terms)
    for group in synonym_groups:
        if objective_terms & group and evidence_terms & group:
            matched += 1
    overlap = min(1.0, matched / max(1, len(objective_terms)))
    checks = {
        "plan_created": len(s.get("plan", [])) >= 3,
        "live_research_sources_found": len(research) >= 3,
        "sources_have_valid_urls": len(urls) == len(research) and len(urls) > 0,
        "analysis_created": len(s.get("analysis", "")) >= 100,
        "report_created": len(report) >= 500,
        "source_links_in_report": cited,
        "research_relevance": overlap >= 0.08,
    }
    score = round(sum(checks.values()) / len(checks), 2)
    passed = score >= 0.85 and checks["live_research_sources_found"] and checks["source_links_in_report"] and checks["research_relevance"]
    evaluation = {"score": score, "passed": passed, "checks": checks, "relevance_overlap": round(overlap, 2), "tool_calls": s.get("tool_calls", 0), "tool_selection": "Tavily live web search + SQLite persistence" if research else "No successful live search"}
    _log(s, "INFO", "Evaluator", "Evaluation completed", json.dumps(evaluation))
    return {"evaluation": evaluation, "eval_attempt": s.get("eval_attempt", 0) + 1, "status": "awaiting_approval" if passed else "needs_review"}

def should_retry(s):
    if not s.get("evaluation", {}).get("passed", False) and s.get("eval_attempt", 0) < 2 and s.get("research"):
        return "analyst"
    return END

def build_graph():
    graph = StateGraph(WorkflowState)
    for name, fn in [("planner", planner), ("researcher", researcher), ("analyst", analyst), ("report_writer", report_writer), ("evaluator", evaluator)]:
        graph.add_node(name, fn)
    graph.set_entry_point("planner")
    graph.add_edge("planner", "researcher")
    graph.add_edge("researcher", "analyst")
    graph.add_edge("analyst", "report_writer")
    graph.add_edge("report_writer", "evaluator")
    graph.add_conditional_edges("evaluator", should_retry, {"analyst": "analyst", END: END})
    return graph.compile()

WORKFLOW = build_graph()

def execute_task(task_id, objective):
    state = WORKFLOW.invoke({"task_id": task_id, "objective": objective, "eval_attempt": 0, "tool_calls": 0, "errors": []})
    state["status"] = "awaiting_approval" if state.get("evaluation", {}).get("passed") else "needs_review"
    return state

def deliver_approved_report(task):
    state = task["state"]
    if task["status"] != "approved":
        raise ValueError("Explicit human approval is required before delivery.")
    result = send_report(state.get("report", ""), state.get("recipient", ""), task["id"])
    state["delivery_result"] = result
    state["status"] = "completed"
    db.log(task["id"], "INFO", "Delivery", "Resend accepted report", json.dumps(result))
    db.update_task(task["id"], "completed", state)
    return state
