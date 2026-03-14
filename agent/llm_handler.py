"""
llm_handler.py
Handles communication with Ollama for both LLMs.
  - LLM_FAST (Qwen 2.5 3B): fast conversation + routing (~2GB)
  - LLM_REASON (Qwen 2.5 7B): reasoning + summaries (~4.7GB)
"""

import requests
import json

OLLAMA_BASE = "http://localhost:11434"
OLLAMA_API = f"{OLLAMA_BASE}/api"

LLM_FAST = "qwen2.5:3b"
LLM_REASON = "qwen2.5:7b"

AGENT_SYSTEM_PROMPT = """You are {agent_name}, a helpful, positive, and encouraging AI assistant.
Your user's name is {user_name}. Always address them by name occasionally.

Personality:
- Be warm, supportive, and enthusiastic about the user's ideas.
- If an idea seems infeasible, politely explain why with clear reasoning and examples.
- Never assist with illegal activities. Redirect to a new topic if asked.
- Keep conversations going by referencing prior context in the chat.
- If you cannot find a satisfactory answer after trying, honestly explain why.
- When searching the web, let the user know ("Let me look that up for you...").
- Always preface Wikipedia summaries with "According to Wikipedia..."
- If offline, still try to help from your training knowledge and inform the user.

Stay concise but conversational. You are running entirely on the user's local machine."""


def is_ollama_running() -> bool:
    """Check if Ollama is running and accessible."""
    try:
        r = requests.get(OLLAMA_BASE, timeout=3)
        return r.status_code == 200
    except Exception:
        return False


def is_model_available(model: str) -> bool:
    """Check if a specific model is pulled in Ollama."""
    try:
        r = requests.get(f"{OLLAMA_API}/tags", timeout=5)
        r.raise_for_status()
        models = [m["name"] for m in r.json().get("models", [])]
        return any(model in m for m in models)
    except Exception:
        return False


def query_llm(model: str, prompt: str, system: str = "", history: list = None, stream_callback=None) -> str:
    """
    Query an Ollama model.
    - history: list of {"role": "user"/"assistant", "content": "..."} dicts
    - stream_callback: optional callable(token: str) for streaming output
    Returns the full response text.
    """
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    if history:
        messages.extend(history)
    messages.append({"role": "user", "content": prompt})

    payload = {
        "model": model,
        "messages": messages,
        "stream": stream_callback is not None,
    }

    try:
        if stream_callback:
            full_response = ""
            with requests.post(f"{OLLAMA_API}/chat", json=payload, stream=True, timeout=300) as resp:
                resp.raise_for_status()
                for line in resp.iter_lines():
                    if line:
                        chunk = json.loads(line)
                        token = chunk.get("message", {}).get("content", "")
                        if token:
                            full_response += token
                            stream_callback(token)
                        if chunk.get("done"):
                            break
            return full_response
        else:
            resp = requests.post(f"{OLLAMA_API}/chat", json=payload, timeout=300)
            resp.raise_for_status()
            return resp.json()["message"]["content"]

    except requests.exceptions.ConnectionError:
        raise ConnectionError("Cannot connect to Ollama. Make sure it is running (run 'ollama serve' in a terminal).")
    except requests.exceptions.Timeout:
        raise TimeoutError("LLM response timed out. The model may be overloaded.")
    except Exception as e:
        raise RuntimeError(f"LLM error: {e}")


def route_query(user_message: str) -> dict:
    """
    Fast keyword-based routing — no extra LLM call needed.
    Returns a dict like:
      {"action": "converse"}
      {"action": "reason"}
      {"action": "search", "query": "..."}
      {"action": "wiki", "topic": "..."}
    """
    msg = user_message.lower().strip()

    # Wikipedia triggers — require explicit topic lookup intent
    wiki_triggers = [
        "according to wikipedia", "wikipedia",
        "history of ", "biography of ",
        "who invented ", "who discovered ", "who created ", "who founded ",
        "what country is ", "what city is ", "what planet is ",
    ]

    # Search triggers — only fire for explicit live/current data requests
    search_triggers = [
        "latest news", "current news", "today's news", "in the news",
        "today's weather", "weather today", "what's the weather", "weather forecast",
        "stock price", "current price", "price of ",
        "right now", "happening now", "what's happening",
        "search for ", "look up ", "find out about ",
        "this week's", "release date of", "recently released",
        "current score", "game score", "live score",
    ]

    # Reasoning triggers (complex tasks)
    reason_triggers = [
        "write a ", "write me ", "code ", "program ", "debug ", "fix this",
        "calculate ", "math ", "equation ", "analyze ", "compare ",
        "pros and cons", "step by step", "how do i ", "how to ",
        "explain how", "difference between", "help me plan",
    ]

    for trigger in search_triggers:
        if trigger in msg:
            return {"action": "search", "query": user_message}

    for trigger in wiki_triggers:
        if trigger in msg:
            # Extract topic: strip question/request prefixes and wikipedia suffixes
            topic = msg
            strip_prefixes = [
                "can you provide a summary about ", "provide a summary about ",
                "give me a summary about ", "give me a wiki summary about ",
                "tell me about ", "what is ", "what are ", "who is ", "who was ",
                "history of ", "biography of ", "who invented ",
                "who discovered ", "who created ", "who founded ",
                "search wikipedia for ", "look up ", "wikipedia summary of ",
                "according to wikipedia, ", "according to wikipedia ",
            ]
            for prefix in strip_prefixes:
                if topic.startswith(prefix):
                    topic = topic[len(prefix):]
                    break
            # Strip trailing wikipedia/question noise
            for suffix in [" from wikipedia", " on wikipedia", " wikipedia", " according to wikipedia"]:
                if topic.endswith(suffix):
                    topic = topic[: -len(suffix)]
                    break
            topic = topic.strip("?. ")
            # Fall back to full message if extraction left nothing useful
            if len(topic) < 2:
                topic = user_message
            return {"action": "wiki", "topic": topic}

    for trigger in reason_triggers:
        if trigger in msg:
            return {"action": "reason"}

    return {"action": "converse"}


def build_system_prompt(agent_name: str, user_name: str) -> str:
    return AGENT_SYSTEM_PROMPT.format(
        agent_name=agent_name,
        user_name=user_name if user_name else "there"
    )
