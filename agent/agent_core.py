"""
agent_core.py
Central orchestration layer.
  - Accepts user input (text)
  - Routes to the right LLM / tool
  - Manages conversation history
  - Detects response loops
  - Checks internet / Ollama availability
  - Returns final response text
"""

import json
import os
from datetime import datetime

from agent.llm_handler import (
    query_llm, route_query, build_system_prompt,
    is_ollama_running, LLM_FAST, LLM_REASON
)
from agent import web_search, wiki_handler

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
HISTORY_FILE = os.path.join(DATA_DIR, "chat_history.json")
SETTINGS_FILE = os.path.join(DATA_DIR, "settings.json")

# Number of recent messages kept in LLM context window.
# Larger models (qwen2.5 3b/7b) handle longer context well on 16GB RAM.
MAX_HISTORY_CONTEXT = 12

# Loop detection: if the last N responses all contain apology phrases, redirect
LOOP_DETECTION_WINDOW = 3
LOOP_PHRASES = [
    "i'm sorry", "i apologize", "i don't understand",
    "i cannot", "i'm unable", "i don't know how"
]


def load_settings() -> dict:
    try:
        with open(SETTINGS_FILE, "r") as f:
            return json.load(f)
    except Exception:
        return {"agent_name": "Semi", "user_name": "", "voice": "male", "muted": False}


def load_history() -> list:
    try:
        with open(HISTORY_FILE, "r") as f:
            return json.load(f)
    except Exception:
        return []


def save_history(history: list):
    try:
        with open(HISTORY_FILE, "w") as f:
            json.dump(history, f, indent=2)
    except Exception as e:
        print(f"[History Save Error] {e}")


def clear_history():
    save_history([])


_online_cache: dict = {"status": None, "checked_at": 0.0}
_ONLINE_CACHE_TTL = 60.0  # seconds


def _is_online() -> bool:
    """Check internet connectivity, cached for 60s to avoid per-message latency."""
    import time
    import urllib.request
    now = time.monotonic()
    if _online_cache["status"] is None or (now - _online_cache["checked_at"]) > _ONLINE_CACHE_TTL:
        try:
            urllib.request.urlopen("https://duckduckgo.com", timeout=3)
            _online_cache["status"] = True
        except Exception:
            _online_cache["status"] = False
        _online_cache["checked_at"] = now
    return _online_cache["status"]


def _detect_loop(recent_responses: list) -> bool:
    """Return True if the last few responses look like the agent is stuck."""
    if len(recent_responses) < LOOP_DETECTION_WINDOW:
        return False
    window = recent_responses[-LOOP_DETECTION_WINDOW:]
    # Detect exact duplicate responses
    if len(set(window)) == 1:
        return True
    loop_count = sum(
        1 for r in window
        if any(phrase in r.lower() for phrase in LOOP_PHRASES)
    )
    return loop_count >= LOOP_DETECTION_WINDOW


def _trim_history_for_context(full_history: list) -> list:
    """Return only the most recent messages to keep context manageable."""
    # Keep only role + content for LLM context
    context = []
    for entry in full_history[-MAX_HISTORY_CONTEXT:]:
        context.append({"role": entry["role"], "content": entry["content"]})
    return context


class AgentCore:
    def __init__(self):
        self.settings = load_settings()
        self.full_history = load_history()
        self._recent_responses = []  # For loop detection

    def reload_settings(self):
        self.settings = load_settings()

    def get_history(self) -> list:
        return self.full_history

    def clear_chat_history(self):
        self.full_history = []
        self._recent_responses = []
        clear_history()

    def _append_to_history(self, role: str, content: str):
        entry = {
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat()
        }
        self.full_history.append(entry)
        save_history(self.full_history)

    def process_message(self, user_text: str, status_callback=None) -> str:
        """
        Main entry point. Given user_text, returns the agent's response string.
        status_callback(msg): optional callable for status updates shown in UI
        (e.g., "Searching the web...", "Thinking...")
        """
        self.reload_settings()
        agent_name = self.settings.get("agent_name", "Semi")
        user_name = self.settings.get("user_name", "")

        self._append_to_history("user", user_text)

        # Check Ollama
        if not is_ollama_running():
            response = (
                f"I'm sorry, {user_name or 'there'} — I can't reach my language model right now. "
                "Please make sure Ollama is running (open a terminal and type: ollama serve)."
            )
            self._append_to_history("assistant", response)
            return response

        system_prompt = build_system_prompt(agent_name, user_name)
        history_context = _trim_history_for_context(self.full_history[:-1])  # Exclude the just-added user msg

        # Loop detection check
        if _detect_loop(self._recent_responses):
            self._recent_responses = []
            response = (
                f"I seem to be having trouble understanding what you need, {user_name or 'there'}. "
                "Let me start fresh on this — could you try rephrasing your question? "
                "I want to make sure I give you the best help I can!"
            )
            self._append_to_history("assistant", response)
            return response

        # Route the query
        route = route_query(user_text)
        action = route["action"]

        try:
            if action == "search":
                if not _is_online():
                    response = self._offline_response(user_text, system_prompt, history_context, user_name)
                else:
                    query = route.get("query", user_text)
                    if status_callback:
                        status_callback(f"Searching the web for: {query}...")
                    search_context = web_search.search_with_context(query)
                    if search_context is None:
                        response = (
                            f"I tried searching the web for that, {user_name or 'there'}, "
                            "but the search didn't return any results. "
                            "You could try checking a weather site directly, or rephrase your question."
                        )
                    else:
                        augmented_prompt = (
                            f"{user_text}\n\n"
                            f"[Search context — use this to answer the user's question directly:]\n{search_context}\n\n"
                            "Answer the user's question using the search results above. Be specific and concise."
                        )
                        response = query_llm(LLM_REASON, augmented_prompt, system=system_prompt, history=history_context)

            elif action == "wiki":
                topic = route.get("topic", user_text)
                if status_callback:
                    status_callback(f"Looking up '{topic}' on Wikipedia...")
                wiki_result = wiki_handler.lookup(topic)
                augmented_prompt = (
                    f"{user_text}\n\n"
                    f"[Wikipedia content to reference in your response:]\n{wiki_result}\n\n"
                    "Use the Wikipedia content above to answer. Begin your response with 'According to Wikipedia...'"
                )
                response = query_llm(LLM_REASON, augmented_prompt, system=system_prompt, history=history_context)

            elif action == "reason":
                if status_callback:
                    status_callback("Thinking deeply about this...")
                response = query_llm(LLM_REASON, user_text, system=system_prompt, history=history_context)

            else:  # converse
                if status_callback:
                    status_callback("Thinking...")
                response = query_llm(LLM_FAST, user_text, system=system_prompt, history=history_context)

        except ConnectionError as e:
            response = str(e)
        except TimeoutError:
            response = "That took longer than expected. Could you try asking again?"
        except Exception as e:
            response = f"Something went wrong on my end. Could you try again? (Error: {e})"

        self._recent_responses.append(response)
        self._append_to_history("assistant", response)
        return response

    def _offline_response(self, user_text: str, system_prompt: str, history_context: list, user_name: str) -> str:
        """Respond using only the local LLM when offline, with a notice."""
        offline_notice = (
            "[Note: Internet is currently unavailable. Answer from your training knowledge only. "
            "Inform the user you are offline and that you can provide better answers once connected.]"
        )
        augmented = f"{user_text}\n\n{offline_notice}"
        return query_llm(LLM_FAST, augmented, system=system_prompt, history=history_context)

    def run_first_time_setup(self) -> list:
        """
        Returns a list of setup steps as (question_key, question_text) tuples.
        The GUI handles displaying these and saving the answers.
        """
        return [
            ("user_name", "Hi there! I'm Semi, your personal AI assistant. What's your name?"),
            ("agent_name", "Great! Would you like to call me something other than 'Semi'? "
                           "(You can also call me 'Aipa' if you'd prefer a female voice, "
                           "or just press Enter to keep 'Semi'.)"),
        ]
