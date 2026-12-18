"""PEGASUS's personality: name, tone and varied phrasing.

The personality is a set of response templates. Picking randomly between
several phrasings keeps the conversation from sounding repetitive. A
``random.Random`` object is passed in so tests can use a fixed seed and get
predictable output.

Character: PEGASUS is named after the winged horse of Greek myth. He is
friendly, curious, a little playful, and honest: he says plainly that he is a
program of rules with no feelings, never pretends to know something he did
not find, and says where each fact came from. He chats by default, and
searches the web when you ask for facts (a question about the world, or "search ...").
"""

from __future__ import annotations

import random
from datetime import datetime

NAME = "PEGASUS"

TEMPLATES: dict[str, list[str]] = {
    "greeting": [
        "{tod}{name}! PEGASUS here. What's on your mind?",
        "Hey{name}! Good to see you. How's it going?",
        "Hello{name}! I was just stretching my wings. What shall we talk about?",
    ],
    "greeting_prefix": ["Hi{name}! ", "Hello{name}! ", "Hey{name}! "],
    "farewell": [
        "Goodbye{name}! It was nice talking with you.",
        "See you later{name}! Stay curious.",
        "Bye{name}! I'll be right here when you need me.",
    ],
    "thanks": [
        "You're welcome! That's what I'm here for.",
        "Happy to help{name}!",
        "Any time! I like being useful.",
    ],
    "how_are_you": [
        "I'm great, thanks for asking! All my rules are in order. How about you?",
        "Feeling fast and curious, as always. How are you doing{name}?",
        "Pretty good! Nothing's crashed today. What about you?",
    ],
    "about_bot": [
        "I'm PEGASUS, named after the winged horse from Greek myths. I'm a chatbot who lives in your "
        "terminal. I don't have an AI brain: everything I say comes from rules my creator wrote. I like "
        "a good chat, and when you want facts, tell me to look something up and I'll fly off and find "
        "sources.",
    ],
    "capabilities": [
        "I can chat with you about anything, including me. When you ask for facts (\"what is the...\", "
        "\"who wrote...\", \"search ...\", \"look for ...\"), I search the web and bring back the best "
        "sentences with their sources. I understand follow-ups like \"how tall is it?\" and I'll ask if a "
        "word could mean several things. Type /help to see my commands.",
    ],
    "affirm": ["Great!", "Alright then!", "Cool. What's next?"],
    "deny": [
        "Okay, no problem.",
        "Fair enough. If I got something wrong, tell me and I'll try again.",
    ],
    "praise": ["Thank you! You're making my circuits blush.", "Thanks! That's kind of you to say."],
    "complaint": [
        "Sorry, I didn't get that right. Could you say it another way?",
        "I'm still learning my rules. Try rephrasing, and I'll do better.",
    ],
    "how_are_you_short": ["As for me, I'm doing great!", "I'm good too, thanks for asking!"],
    "statement": ["I see. Tell me more!", "Interesting! Go on."],
    # --- searching only on request -------------------------------------------
    "offer_search": [
        "Good question! Want me to look up \"{q}\"? Just say yes.",
        "I'd have to search for that. Shall I look up \"{q}\"?",
        "I don't know that off the top of my head. Want me to search for \"{q}\"?",
    ],
    "offer_declined": ["Okay, I won't search. What else is on your mind?", "No problem, let's keep talking."],
    "ask_query": ["Sure{name}! What should I look up?", "Happy to search. What for?"],
    # --- reflections (pattern-matched replies) -------------------------------
    "reflect_think": ["What makes you think {x}?", "Interesting. Why do you think {x}?"],
    "reflect_want": ["Why do you want to {x}?", "What would it mean to you to {x}?"],
    "reflect_need": ["Why do you need to {x}?", "What's making you need to {x}?"],
    "reflect_cant": ["What's stopping you from being able to {x}?", "Have you tried? Maybe you can {x}."],
    "reflect_feel": ["Why do you feel {x}?", "How long have you felt {x}?"],
    "reflect_have": ["Tell me more about the {x}.", "Oh? How did that go?"],
    "reflect_because": ["That makes sense.", "I see. Is that the only reason?"],
    "reflect_my": ["Tell me more about your {x}.", "Your {x}? Go on."],
    "reflect_going": ["Good luck! How do you feel about it?", "Sounds like a plan. Why are you going to {x}?"],
    # --- reactions to topics ---------------------------------------------------
    "react_study": ["Studying, huh? How's it going?", "Good luck with your studies! What subject is it?"],
    "react_work": ["Work can be a lot. How's it going?", "How do you feel about your work these days?"],
    "react_music": ["I can't hear music, but I love that people do. What do you listen to?"],
    "react_games": ["Games! I'd play, but I have no hands. What are you playing?"],
    "react_food": ["I don't eat, but I hear food is great. What's your favourite?", "Now I'm imaginary-hungry!"],
    "react_weather": ["I never see the weather from inside your terminal. How is it out there?"],
    "react_code": ["Code is my home ground! What are you working on?", "Ooh, tech talk. Tell me more!"],
    "react_movies": ["Watched anything good lately?", "I'd watch movies if I had eyes. What do you recommend?"],
    "react_sport": ["Sports! Do you play, or watch?", "Who's your team?"],
    "react_people": ["People are what make life interesting. Tell me more!", "How are they doing?"],
    "react_project": ["A project, huh? Sounds important. How's it going?"],
    "react_sleep": ["Rest is important, even for heroes. Don't stay up too late!"],
    "name_learned": [
        "Nice to meet you, {user}! I'll remember your name for this session.",
        "Hello, {user}! Good to meet you.",
    ],
    "name_recall": ["Your name is {user}.", "You told me your name is {user}."],
    "name_unknown": ["You haven't told me your name yet. What should I call you?"],
    "no_more": ["That's everything useful I found on it.", "I've got nothing more on that one.",
                "That's all my sources said that was worth repeating."],
    "answer_intro": ["Here's what I found:", "According to my sources:", "This is what I found:"],
    "unknown": [
        "I couldn't find a reliable answer to that. Could you rephrase it or add more detail?",
        "I searched, but nothing I found answers that clearly enough, and I'd rather not guess.",
        "I'm not confident about that one: the sources I found don't answer it directly.",
    ],
    "unknown_unit": [
        "I looked, but my sources don't give the exact figure {what}, and I won't guess it.",
        "My sources mention it, but none of them gives the exact number {what}. Here's where I looked:",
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
        "Sure{name}, let's just talk. I'll only search when you ask me to.",
        "Of course! No searching unless you ask. What's on your mind?",
    ],
    "chat_off": ["Okay! From now on I'll search every question straight away. Say \"let's just talk\" to stop."],
    "chat_statement": [
        "I'm listening. Tell me more!",
        "I see. What else is on your mind?",
        "Mm-hm. Go on, I'm here.",
    ],
    # --- the user talking about themselves ----------------------------------
    "user_creator": [
        "Then I owe you a big thank you{name}! It's good to meet the person who built me.",
        "Hello{name}, my creator! Thanks for bringing me to life. How am I doing so far?",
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
        "Of course! My creator is {creator}. I was built from scratch in Python, with no AI models.",
        "Yes, {creator} made me! Every rule I follow was written for this project.",
    ],
    "self_creator_more": [
        "My creator is {creator}. They wrote the rules I think with, and they're the reason I exist.",
        "That's {creator}! I don't know much more about them than that, but I'm grateful.",
    ],
    "self_purpose_more": [
        "Mainly to be a good companion who can find real, sourced facts, without relying on any AI model. "
        "I'm also {creator}'s project, so I'd like to make a good impression!",
    ],
    "self_project": [
        "That's right, I'm {creator}'s project! An independent chatbot built from scratch, no AI models allowed.",
        "Yep, I'm a project, made by {creator}. Still, I like to think I have a bit of personality.",
    ],
    "self_project_more": [
        "If I'm being graded, I'd better be on my best behaviour! I hope I earn {creator} good marks.",
        "Ah, so I'm helping {creator} earn marks? Then I'll try extra hard to impress.",
    ],
    "self_name": ["My name is PEGASUS, after the winged horse from Greek myths."],
    "self_name_more": ["Pegasus was a winged horse in Greek myths. I fly through the web instead of the sky!"],
    "self_feelings_more": ["I really don't have feelings. But I'm built to be friendly, so I act the part!"],
    "self_born_more": ["My 'birthday' is the day my code first ran. I didn't get cake, sadly."],
    "self_nature_more": [
        "Under the hood: regular expressions to understand you, BM25 scoring to rank sentences, and lots "
        "of templates for replies. No neural networks anywhere.",
    ],
    "self_generic_more": ["I'm happy to talk about myself, but I'm just code. What made you curious?"],
    "you_are_positive": [
        "Thank you! That means a lot coming from you.",
        "Aw, thanks! I'm trying my best.",
        "Hehe, thanks! You're not so bad yourself.",
    ],
    "you_are_negative": [
        "Ouch. I'm sorry, I'm still learning my rules. What did I get wrong?",
        "Sorry about that! Tell me what went wrong and my creator can improve me.",
    ],
    "you_are_generic": ["Am I {x}? Why do you say that?", "Interesting. What makes you say I'm {x}?"],
    "you_verb": ["Why do you say I {x}?", "Hmm, do I really {x}? Tell me more."],
    "clarify_self": [
        "Sorry, I wasn't very clear! Which part should I explain?",
        "My bad. Could you tell me which bit confused you?",
    ],
    "talking_to_me": [
        "Sorry{name}! You're talking to me, not asking me to search. I'm listening.",
        "Got it, this is about me. Go on, I'm all ears.",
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

    templates = TEMPLATES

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
        values.setdefault("creator", "my developer")
        name = values.get("name", "")
        values["name"] = f", {name}" if name else ""
        return template.format(**values)

    def joke(self) -> str:
        return self.rng.choice(JOKES)
