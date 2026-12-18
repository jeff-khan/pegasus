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
    # --- chat mode -------------------------------------------------------
    "chat_on": [
        "Sure{name}, let's just talk. I won't search anything until you ask me to look something up.",
        "Of course! No searching for now. What's on your mind?",
    ],
    "chat_off": ["Okay, I'll search again. What would you like to know?"],
    "chat_statement": [
        "I'm listening. Tell me more!",
        "I see. What else is on your mind?",
        "Mm-hm. Go on, I'm here.",
    ],
    # --- the user talking about themselves ----------------------------------
    "user_creator": [
        "Then I owe you a big thank you{name}! It's good to meet the person who built me.",
        "Hello, creator{name}! Thanks for bringing me to life. How am I doing so far?",
    ],
    "user_feel_good": ["Glad to hear you're feeling {feeling}!", "That's great! Feeling {feeling} is the best."],
    "user_feel_bad": [
        "Sorry to hear you're feeling {feeling}. I hope things get better soon.",
        "That sounds hard. I'm here if you want to talk, or I can find something interesting to distract you.",
    ],
    "user_fact": ["Nice, {fact}! I'll keep that in mind for this session.", "Good to know that {fact}."],
    "user_likes": ["Nice! What do you like most about {x}?", "{x} is a great choice. Want me to find a fun fact about it?"],
    "user_dislikes": ["Fair enough, not everyone likes {x}.", "Got it, {x} isn't your thing."],
    "user_is": ["Nice to know you're a {x}!", "A {x}? That's cool. Thanks for telling me."],
    "ack": ["No problem, take your time.", "Alright! I'm here whenever you're ready.", "Okay!"],
    # --- questions about PEGASUS ----------------------------------------------
    "self_purpose": [
        "My purpose is to help you find information. I search the web, read the pages, and pass on the "
        "most relevant sentences with their sources, all without any AI models.",
    ],
    "self_born": [
        "I came to life when my code first ran, so I'm very young! I don't feel time passing like you do, "
        "but I'm glad to be running.",
        "I was 'born' recently, when my creator first started me. Not much of a childhood, but I'm happy to be here.",
    ],
    "self_feelings": [
        "Honestly, I don't have feelings. I'm a program made of rules and scoring, not a mind. But if I "
        "could feel something, I think it would be curiosity!",
        "I don't experience emotions the way you do. I'm just code, but I'm always ready to chat or search.",
    ],
    "self_creator": [
        "I was built as an independent project by my developer, using plain Python and no AI models.",
    ],
    "self_creator_user": ["You did{name}! You're my creator.", "You made me{name}, and I'm grateful for it."],
    "self_nature": [
        "I'm a computer program, not a person and not an AI model. I work with hand-written rules: I spot "
        "what kind of question you asked, search the web, score sentences, and quote the best ones.",
    ],
    "self_where": ["I live in your terminal, running right here on your computer."],
    "self_body": ["No sleeping, eating or dreaming for me. I just wait patiently for your next message."],
    "self_memory": [
        "For now I only remember things until you close me. Remembering between sessions is planned for my "
        "next version.",
    ],
    "self_friend": ["I'd like to think so{name}! I'm always happy to talk with you."],
    "self_favorite": [
        "I don't really have a favourite {x}, but I'd love to hear yours!",
        "I can't pick a favourite {x}, I'm just code. What's yours?",
    ],
    "self_likes": [
        "I don't have likes or dislikes the way people do, but {x} sounds interesting. Want me to look it up?",
    ],
    "self_opinion": [
        "I don't form opinions; I can only tell you what my sources say. Want me to search for {x}?",
    ],
    "self_generic": [
        "That's a question about me! I'm a program made of rules, so I don't experience things the way "
        "people do. But I'm happy to chat, or to look something up for you.",
    ],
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
