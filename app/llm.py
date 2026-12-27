"""Provider-neutral LLM factory using per-request BYOK credentials."""
import os
from .credentials import get_secret, get_provider


def get_chat_model():
    provider = get_provider()
    if provider in {"", "none", "demo", "off"}:
        return None
    if provider == "groq":
        key = get_secret("GROQ_API_KEY")
        if not key:
            raise RuntimeError("Enter your Groq API key in the NexusAI sidebar.")
        from langchain_groq import ChatGroq
        model = get_secret("LLM_MODEL") or "openai/gpt-oss-120b"
        return ChatGroq(model=model, api_key=key, temperature=0.2, max_retries=1)
    if provider in {"gemini", "google", "google-genai"}:
        key = get_secret("GOOGLE_API_KEY")
        if not key:
            raise RuntimeError("Enter your Gemini API key in the NexusAI sidebar.")
        from langchain_google_genai import ChatGoogleGenerativeAI
        model = get_secret("LLM_MODEL") or "gemini-3.5-flash-lite"
        return ChatGoogleGenerativeAI(model=model, google_api_key=key, temperature=0.2, max_retries=1)
    raise ValueError("Choose Groq or Gemini as your LLM provider.")
