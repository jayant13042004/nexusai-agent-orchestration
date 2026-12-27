import os
import requests
import streamlit as st

API = os.getenv("API_BASE_URL", "http://localhost:8000").rstrip("/")
st.set_page_config(page_title="NexusAI | Agent Workflows", page_icon="🧠", layout="wide")
st.markdown("""<style>.block-container{max-width:1450px;padding-top:1.5rem}.hero{padding:1.2rem 1.5rem;border:1px solid #8885;border-radius:16px;background:linear-gradient(120deg,#647de522,#31a98a12);margin-bottom:1rem}.hero h1{margin:0}.muted{opacity:.7;font-size:.85rem}</style><div class="hero"><h1>🧠 NexusAI</h1><p>Autonomous research workflows · live sources · human approval</p></div>""", unsafe_allow_html=True)

# Streamlit session state keeps keys scoped to this browser session. They are never written to a file or DB.
def secret_input(label, key, help_text):
    return st.text_input(label, type="password", key=key, help=help_text, placeholder="Paste your own key")

with st.sidebar:
    st.header("Your API keys")
    st.caption("Bring your own keys. NexusAI does not store them in its database. Use only on a trusted HTTPS deployment.")
    provider = st.selectbox("LLM provider", ["Groq", "Gemini"], key="byok_provider")
    if provider == "Groq":
        model_options = [
            "openai/gpt-oss-120b",
            "openai/gpt-oss-20b",
            "qwen/qwen3-32b",
        ]
        default_model = "openai/gpt-oss-120b"
        groq_key = secret_input("Groq API key", "byok_groq", "Get a key from console.groq.com")
        gemini_key = ""
    else:
        model_options = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-4-hydrogen"]
        default_model = "gemini-3.5-flash"
        gemini_key = secret_input("Gemini API key", "byok_gemini", "Get a key from Google AI Studio")
        groq_key = ""
    model_index = model_options.index(default_model)
    selected_model = st.selectbox(
        "Choose model",
        model_options,
        index=model_index,
        key=f"byok_model_{provider.lower()}",
        help="The selected model runs using your own provider API key.",
    )
    st.divider()
    tavily_key = secret_input("Tavily API key", "byok_tavily", "Required for live web research")
    st.divider()
    st.subheader("Optional email delivery")
    resend_key = secret_input("Resend API key", "byok_resend", "Only needed if you want NexusAI to email reports")
    from_email = st.text_input("Sender email", key="byok_from", placeholder="onboarding@resend.dev")
    recipient_default = st.text_input("Your recipient email", key="byok_to", placeholder="you@example.com")
    st.caption("Never paste keys into a task prompt. Resend sandbox sender can only send to the email registered to your Resend account.")


def headers(include_email=False):
    h = {
        "x-nexus-llm-provider": "groq" if provider == "Groq" else "gemini",
        "x-nexus-llm-model": selected_model,
        "x-nexus-tavily-key": tavily_key.strip(),
    }
    if provider == "Groq": h["x-nexus-groq-key"] = groq_key.strip()
    else: h["x-nexus-gemini-key"] = gemini_key.strip()
    if include_email:
        h["x-nexus-resend-key"] = resend_key.strip()
        h["x-nexus-from-email"] = from_email.strip()
    return h


def api_get(path, timeout=15):
    r = requests.get(f"{API}{path}", headers=headers(), timeout=timeout)
    r.raise_for_status()
    return r.json()


def api_post(path, payload=None, include_email=False, timeout=240):
    r = requests.post(f"{API}{path}", headers=headers(include_email), json=payload or {}, timeout=timeout)
    if not r.ok:
        try: detail = r.json().get("detail", r.text)
        except ValueError: detail = r.text
        raise RuntimeError(f"{r.status_code}: {detail}")
    return r.json()

st.subheader("Create a workflow")
objective = st.text_area("What should NexusAI research?", height=110, placeholder="Give me a concise update on the latest developments in the Russia-Ukraine war. Include dates and reputable source links.")
required_key = bool((groq_key if provider == "Groq" else gemini_key).strip() and tavily_key.strip())
if st.button("▶ Run research workflow", type="primary", disabled=len(objective.strip()) < 8 or not required_key):
    try:
        with st.spinner("Planner, Researcher, Analyst and Evaluator are working..."):
            result = api_post("/tasks", {"objective": objective.strip()})
        st.session_state["active_task"] = result["task_id"]
        st.success("Workflow created.")
    except Exception as e: st.error(f"Could not run workflow: {e}")
if not required_key:
    st.info("Add your selected LLM key and Tavily key in the sidebar to start a workflow.")

try:
    tasks = api_get("/tasks")
except Exception as e:
    tasks = []
    st.error(f"Backend unavailable at {API}. Confirm API_BASE_URL and that the FastAPI service is running. Details: {e}")

if tasks:
    labels = {f"{t['created_at'][:16].replace('T',' ')} · {t['status'].replace('_',' ')} · {t['objective'][:65]}": t["id"] for t in tasks}
    options = list(labels)
    active = st.session_state.get("active_task")
    idx = next((i for i, label in enumerate(options) if labels[label] == active), 0)
    selected = st.selectbox("Workflow history", options, index=idx)
    task_id = labels[selected]
    try:
        task = api_get(f"/tasks/{task_id}")
        logs = api_get(f"/tasks/{task_id}/logs")
        evaluation = task.get("evaluation") or {}
        status = task.get("status", "unknown")
        cols = st.columns(4)
        cols[0].metric("Status", status.replace("_", " ").title())
        cols[1].metric("Intent", (task.get("intent") or "—").replace("_", " ").title())
        cols[2].metric("Sources", len(task.get("findings", [])))
        cols[3].metric("Quality score", f"{evaluation.get('score',0):.0%}" if evaluation else "—")
        tabs = st.tabs(["Report", "Plan & research", "Quality checks", "Execution logs", "Email delivery"])
        with tabs[0]:
            report = task.get("report", "")
            if report:
                st.markdown(report)
                st.download_button("Download report (.md)", report, file_name=f"nexusai-report-{task_id[:8]}.md")
            else: st.info("No report generated.")
        with tabs[1]:
            st.markdown("**Execution plan**")
            for i, step in enumerate(task.get("plan", []), 1): st.markdown(f"{i}. {step}")
            for i, item in enumerate(task.get("findings", []), 1):
                with st.expander(f"{i}. {item.get('title','Source')} · {item.get('published_date') or 'Date unavailable'}"):
                    st.write(item.get("content", ""))
                    if item.get("source"): st.markdown(f"[Open original source]({item['source']})")
            if task.get("analysis"):
                with st.expander("Analyst synthesis"): st.markdown(task["analysis"])
        with tabs[2]:
            if evaluation:
                st.progress(float(evaluation.get("score", 0)), text=f"Quality score: {evaluation.get('score',0):.0%}")
                for name, passed in (evaluation.get("checks") or {}).items(): st.write(("✅ " if passed else "⚠️ ") + name.replace("_", " ").title())
            for err in task.get("errors", []): st.error(err)
        with tabs[3]:
            for item in logs:
                st.markdown(f"**{item.get('agent')} — {item.get('event')}** · {item.get('timestamp')}")
                if item.get("details"): st.code(item["details"][:1500])
        with tabs[4]:
            st.write("Email delivery is optional and happens only after you approve the report.")
            recipient = st.text_input("Recipient email", value=recipient_default, key=f"recipient-{task_id}")
            if status == "awaiting_approval":
                if st.button("✓ Approve & email report", type="primary", disabled=not (resend_key.strip() and from_email.strip() and recipient.strip()), key=f"approve-{task_id}"):
                    try:
                        with st.spinner("Sending approved report..."):
                            sent = api_post(f"/tasks/{task_id}/approval", {"approved": True, "recipient": recipient.strip()}, include_email=True)
                        st.success("Email accepted by Resend.")
                        st.json(sent.get("delivery_result", sent))
                        st.rerun()
                    except Exception as e: st.error(f"Delivery failed: {e}")
                if st.button("Reject report", key=f"reject-{task_id}"):
                    try: api_post(f"/tasks/{task_id}/approval", {"approved": False}); st.rerun()
                    except Exception as e: st.error(str(e))
            elif status == "approved":
                st.warning("Previously approved; delivery was not confirmed. Re-enter Resend credentials and retry.")
                if st.button("Retry email delivery", disabled=not (resend_key.strip() and from_email.strip() and recipient.strip()), key=f"retry-{task_id}"):
                    try:
                        sent = api_post(f"/tasks/{task_id}/approval", {"approved": True, "recipient": recipient.strip()}, include_email=True)
                        st.success("Email accepted by Resend."); st.json(sent.get("delivery_result", sent)); st.rerun()
                    except Exception as e: st.error(str(e))
            elif status == "completed": st.success("Email delivery was accepted by Resend.")
            elif status == "needs_review": st.warning("Quality gate did not pass. Review the report and rerun after fixing the issues.")
    except Exception as e: st.error(f"Could not load workflow: {e}")
