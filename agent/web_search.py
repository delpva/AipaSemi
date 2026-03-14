"""
web_search.py
Performs DuckDuckGo searches using the duckduckgo-search package.
Returns a summary-ready string of top results.
"""

import threading

try:
    from ddgs import DDGS
except ImportError:
    from duckduckgo_search import DDGS

SEARCH_TIMEOUT = 10  # seconds


def search(query: str, max_results: int = 5) -> str:
    """
    Search DuckDuckGo for the query and return a formatted string of results.
    Returns an empty string if no results found, on error, or on timeout.
    """
    result_holder = [None]
    error_holder = [None]

    def _do_search():
        try:
            with DDGS() as ddgs:
                results = list(ddgs.text(query, max_results=max_results))
            result_holder[0] = results
        except Exception as e:
            error_holder[0] = str(e)

    thread = threading.Thread(target=_do_search, daemon=True)
    thread.start()
    thread.join(timeout=SEARCH_TIMEOUT)

    if thread.is_alive() or result_holder[0] is None:
        return None  # Timed out or errored

    results = result_holder[0]
    if not results:
        return None

    formatted = []
    for i, r in enumerate(results, 1):
        title = r.get("title", "").strip()
        body = r.get("body", "").strip()
        if title or body:
            formatted.append(f"{i}. {title}\n   {body}")

    return "\n\n".join(formatted) if formatted else None


def search_with_context(query: str) -> str:
    """
    Search and return a prompt-ready context block for the LLM.
    Returns None if the search failed or timed out.
    """
    results = search(query)
    if results is None:
        return None
    return f"Web search results for '{query}':\n\n{results}"
