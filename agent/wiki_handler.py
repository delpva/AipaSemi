"""
wiki_handler.py
Looks up and summarizes Wikipedia articles.
Always prefixes summaries with "According to Wikipedia..."
"""

import wikipedia


def lookup(topic: str, sentences: int = 5) -> str:
    """
    Look up a topic on Wikipedia and return a summary.
    Returns a formatted string prefixed with 'According to Wikipedia...'
    """
    try:
        wikipedia.set_lang("en")
        summary = wikipedia.summary(topic, sentences=sentences, auto_suggest=True)
        return f"According to Wikipedia, {summary}"

    except wikipedia.exceptions.DisambiguationError as e:
        # Multiple matches — pick the first option
        try:
            summary = wikipedia.summary(e.options[0], sentences=sentences)
            return f"According to Wikipedia, {summary}"
        except Exception:
            options = ", ".join(e.options[:5])
            return f"According to Wikipedia, '{topic}' could refer to several things: {options}. Could you be more specific?"

    except wikipedia.exceptions.PageError:
        return f"I couldn't find a Wikipedia article for '{topic}'. Would you like me to search the web instead?"

    except Exception as e:
        return f"I had trouble accessing Wikipedia right now. Would you like me to try a web search instead?"


def get_full_section(topic: str, section: str = None) -> str:
    """
    Retrieve a specific section or the full content of a Wikipedia article.
    """
    try:
        page = wikipedia.page(topic, auto_suggest=True)
        if section:
            content = page.section(section)
            if content:
                return f"According to Wikipedia ({topic} - {section}):\n\n{content}"
            else:
                return f"According to Wikipedia, I couldn't find a section called '{section}' in the article on {topic}."
        else:
            # Return intro + first 1000 chars of content
            return f"According to Wikipedia:\n\n{page.content[:1500]}..."
    except Exception:
        return lookup(topic)
