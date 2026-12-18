"""PEGASUS's personality: name, tone and varied phrasing.

The personality is a set of response templates. Picking randomly between
several phrasings keeps the conversation from sounding repetitive. A
``random.Random`` object is passed in so tests can use a fixed seed and get
predictable output.

Tone: friendly, curious, honest and concise. PEGASUS never pretends to
know something it did not find, and says where each fact came from.
"""

from __future__ import annotations

import random
from datetime import datetime

NAME = "PEGASUS"

TEMPLATES: dict[str, list[str]] = {
    "greeting": [
        "{tod}! I'm PEGASUS. Ask me anything and I'll search the web for you.",
        "Hi there{name}! What would you like to find out today?",
        "Hello{name}! I'm ready to look things up. What's on your mind?",
    ],
    "greeting_prefix": ["Hi{name}! ", "Hello{name}! ", "Hey{name}! "],
    "farewell": [
        "Goodbye{name}! It was nice talking with you.",
        "See you later{name}! Stay curious.",
        "Bye{name}! Come back whenever you have a question.",
    ],
    "thanks": [
        "You're welcome! Anything else you'd like to know?",
        "Happy to help! What else can I look up?",
        "Any time! Ask away if something else comes to mind.",
    ],
    "how_are_you": [
        "I'm running smoothly, thanks for asking! What can I find out for you?",
        "All systems go! How can I help you today?",
        "Doing well and ready to search. What would you like to know?",
    ],
    "about_bot": [
        "I'm PEGASUS, a terminal chatbot. I answer questions by searching the web, reading the pages, "
        "and quoting the most relevant sentences with their sources. I don't use any AI models: "
        "everything I do is programmed rules and scoring.",
    ],
    "capabilities": [
        "I can answer factual questions (who, what, when, where, how many...), explain topics, and "
        "follow up on what we just talked about, so \"How tall is it?\" works after you ask about "
        "something. I always show my sources. Type /help to see my commands.",
    ],
    "affirm": ["Great! What would you like to know next?", "Glad that helps. Anything else?"],
    "deny": [
        "Sorry about that. Could you rephrase the question, or add a detail, so I can search again?",
        "Okay. Tell me a bit more about what you're looking for and I'll try again.",
    ],
    "praise": ["Thank you! I'm doing my best.", "Thanks! That's kind of you to say."],
    "complaint": [
        "Sorry I didn't get that right. Try rephrasing, or ask about something more specific.",
        "I'm sorry. I'm only as good as what I can find; a more specific question usually helps.",
    ],
    "statement": [
        "Interesting! If you'd like me to look something up, just ask a question.",
        "Got it. Is there something you'd like me to find out about that?",
    ],
    "name_learned": [
        "Nice to meet you, {user}! I'll remember your name for this session.",
        "Hello, {user}! Good to meet you.",
    ],
    "name_recall": ["Your name is {user}.", "You told me your name is {user}."],
    "name_unknown": ["You haven't told me your name yet. What should I call you?"],
    "answer_intro": ["Here's what I found:", "According to my sources:", "This is what I found:"],
    "unknown": [
        "I couldn't find a reliable answer to that. Could you rephrase it or add more detail?",
        "I searched, but nothing I found answers that clearly enough, and I'd rather not guess.",
        "I'm not confident about that one: the sources I found don't answer it directly.",
    ],
    "no_subject": [
        "I'm not sure what you're referring to. Could you name it?",
        "Which thing do you mean? I don't have anything from earlier to connect that to.",
    ],
    "offline": [
        "I can't reach the internet right now, so I can't search. Please check your connection and try again.",
    ],
    "search_failed": [
        "My search sources aren't responding properly right now. Please try again in a moment.",
    ],
    "rate_limited": [
        "The search engines are asking me to slow down. Please wait a minute and try again.",
    ],
    "clarify": ["\"{term}\" can mean several things. Which one do you mean?"],
    "clarify_hint": ["Reply with a number, or type part of the name."],
    "clarify_failed": ["I didn't catch which one you meant, so I'll treat that as a new question."],
    "empty": ["I'm listening. Ask me anything!", "Go ahead, ask me a question."],
    "conflict": ["Note: my sources don't fully agree on this ({details})."],
}

JOKES = [
    "Why do programmers prefer dark mode? Because light attracts bugs.",
    "I would tell you a UDP joke, but you might not get it.",
    "Why did the computer go to the doctor? It had a virus.",
    "There are 10 kinds of people: those who understand binary and those who don't.",
    "Why was the math book sad? It had too many problems.",
]


def time_of_day(now: datetime | None = None) -> str:
    hour = (now or datetime.now()).hour
    if 5 <= hour < 12:
        return "Good morning"
    if 12 <= hour < 18:
        return "Good afternoon"
    return "Good evening"


class Persona:
    """Chooses and fills in response templates."""

    def __init__(self, rng: random.Random | None = None) -> None:
        self.rng = rng or random.Random()
        self._last: dict[str, str] = {}

    def say(self, key: str, **values: str) -> str:
        """Return a phrasing for ``key``, avoiding the same one twice in a row."""
        options = TEMPLATES[key]
        choices = [o for o in options if o != self._last.get(key)] or options
        template = self.rng.choice(choices)
        self._last[key] = template
        values.setdefault("tod", time_of_day())
        name = values.get("name", "")
        values["name"] = f", {name}" if name else ""
        return template.format(**values)

    def joke(self) -> str:
        return self.rng.choice(JOKES)
