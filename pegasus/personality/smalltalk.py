"""Conversation that is about PEGASUS or about the user, not about the world.

Not every message is a request to search. People ask the bot about itself
("what's your purpose?", "how do you feel?"), tell it about themselves
("I'm your creator", "I'm tired"), or reply briefly ("not yet", "hmm").
Searching the web for those gives silly results, so this module answers
them with rules, in the style of classic pattern-matching chatbots such as
ELIZA (1966): match a pattern, then fill a reply template.

``reply(text, session, persona)`` returns a :class:`SmallTalk` (the reply
text and any change of mode) or ``None`` when the message is not small talk.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pegasus.context.session import Session
    from pegasus.personality.persona import Persona


@dataclass
class SmallTalk:
    text: str
    chat_mode: bool | None = None     # True = stop searching, False = searching allowed again
    topic: str | None = None          # what this exchange was about, for follow-ups ("who are they?")


# Informal spellings -> standard forms, so one pattern covers both.
_INFORMAL = [
    (r"\bim\b", "i'm"), (r"\bwhats\b", "what's"), (r"\bdont\b", "don't"), (r"\bcant\b", "can't"),
    (r"\bwont\b", "won't"), (r"\bur\b", "your"), (r"\bu\b", "you"), (r"\bwanna\b", "want to"),
    (r"\bgonna\b", "going to"), (r"\bya\b", "you"), (r"\bthats\b", "that's"), (r"\bdidnt\b", "didn't"),
    (r"\bive\b", "i've"), (r"\byoure\b", "you're"), (r"\bpls\b", "please"),
    (r"\bheres\b", "here's"), (r"\bwhos\b", "who's"), (r"\bu r\b", "you are"), (r"\bisnt\b", "isn't"),
]


def standardise(text: str) -> str:
    """Lower-case, fix informal spellings and drop "bro", "pegasus", trailing punctuation."""
    t = text.lower().strip()
    for pattern, replacement in _INFORMAL:
        t = re.sub(pattern, replacement, t)
    t = re.sub(r"[()\[\]\"]", " ", t)
    t = re.sub(r"\bpegasus(?: ai| bot)?\b,?", " ", t)
    t = re.sub(r"\b(?:bro|dude|man|mate)\b,?", " ", t)
    # "ur cool" / "your so smart" usually mean "you're".
    t = re.sub(r"\byour (?=(?:so |very |really |such |a |an |the |just |kind of |pretty )?"
               r"(?:cool|smart|great|awesome|nice|good|funny|amazing|helpful|best|clever|fast|brilliant|kind|"
               r"sweet|fun|interesting|genius|dumb|stupid|useless|bad|slow|boring|annoying|wrong|weird|broken|"
               r"terrible|right|project|bot|robot|program|joke)\b)", "you're ", t)
    t = re.sub(r"\s+", " ", t).strip(" ,.!?")
    return t


def _rx(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern)


# Requests to just talk (stop searching) and to start searching again.
CHAT_ON = _rx(
    r"(?:want|would like|like) to (?:just )?(?:talk|chat)|let's (?:just )?(?:talk|chat)|"
    r"just (?:talk|chat)|don't (?:want you to )?(?:search|look (?:anything|something|it) up|find)|"
    r"(?:no|stop|without) search|not (?:to )?search|talk to you first|chat with you|have a chat|"
    r"don't want you to find"
)
CHAT_OFF = _rx(
    r"^(?:ok(?:ay)?,? )?you can (?:search|look (?:things |stuff )?up)(?: things| stuff)?"
    r"(?: now| automatically| whenever| any ?time| on your own| by yourself)?$|"
    r"^(?:turn on |start |resume )?(?:auto(?:matic)?[ -]?search|search mode)(?: on)?$|"
    r"^search (?:everything|every question|automatically)$"
)

# Questions about PEGASUS itself: (pattern, template key)
SELF_RULES: list[tuple[re.Pattern[str], str]] = [
    (_rx(r"what(?:'s| is) your (?:purpose|goal|job|mission|function|aim|point)|"
         r"why (?:were|was) you (?:made|created|built)|what (?:are|were) you (?:made|built|created|for)|"
         r"what do you do\b|what's the point of you"), "self_purpose"),
    (_rx(r"(?:being|been|get|getting) (?:born|made|created)|when were you (?:born|made|created|built)|"
         r"how old are you|your (?:birthday|age)\b|when is your birthday"), "self_born"),
    (_rx(r"how do you feel|do you (?:have|feel) (?:any )?(?:feelings|emotions)|can you feel|"
         r"are you (?:happy|sad|lonely|bored|tired|angry|scared|ok|okay|alright|alive|conscious|sentient|"
         r"real|self.aware)|do you (?:get|ever get) (?:sad|lonely|bored|tired|angry)"), "self_feelings"),
    (_rx(r"who (?:made|created|built|programmed|designed|wrote|coded) you|who is your "
         r"(?:creator|maker|developer|father|owner)|who are your (?:creators|makers|parents)"), "self_creator"),
    (_rx(r"are you (?:an? )?(?:ai|robot|bot|machine|program|computer|chatgpt|human|person|llm)|"
         r"are you smart|how do you work|how are you (?:made|built)|do you use ai"), "self_nature"),
    (_rx(r"where (?:are you|do you live|are you from|do you come from)"), "self_where"),
    (_rx(r"do you (?:sleep|eat|dream|breathe|get tired)"), "self_body"),
    (_rx(r"(?:can|will) you (?:remember|learn)|do you (?:remember|learn)|will you remember"), "self_memory"),
    (_rx(r"do you like me|are we friends|do you love me|will you be my friend"), "self_friend"),
]
FAVORITE = _rx(r"what(?:'s| is| are) your fav(?:ou?rite)? (?P<x>[a-z ]+)")
LIKES = _rx(r"^do you (?:like|love|enjoy|hate|prefer) (?P<x>.+)$")
OPINION = _rx(r"^what do you think (?:about|of) (?P<x>.+)$|^what's your (?:opinion|view) (?:on|of|about) (?P<y>.+)$")
# A question to "you" that is really a request for information: leave those to search.
INFO_REQUEST = _rx(r"^(?:can|could|would|will) you (?:please )?(?:tell|explain|find|search|look|show|give|define|"
                   r"describe|help)|^do you know\b|^have you heard (?:of|about)|^what do you know about")

# Things the user says about themselves.
CREATOR = _rx(r"^i(?:'m| am) (?:your|the one who) (?:creator|maker|developer|programmer|builder|dad|father|"
              r"mom|mother|parent|owner|made you|built you|created you)|^i (?:made|created|built|programmed|coded) you")
FEELING = _rx(r"^i(?:'m| am| feel| feel so| am feeling|'m feeling) (?:so |really |very |a bit |kind of |quite )?"
              r"(?P<f>happy|great|good|fine|ok|okay|excited|glad|awesome|sad|tired|bored|stressed|angry|"
              r"upset|lonely|sick|worried|nervous|down|exhausted|confused)\b")
I_AM = _rx(r"^i(?:'m| am) (?:a |an )(?P<x>[a-z][a-z \-]{1,40})$")
I_DO = _rx(r"^i (?P<v>study|work as|work at|work in|live in|come from) (?P<x>[a-z][a-z \-&]{1,50})$")
I_FROM = _rx(r"^i(?:'m| am) from (?P<x>[a-z][a-z \-]{1,40})$")
I_LIKE = _rx(r"^i (?:really )?(?P<v>like|love|enjoy|hate|dislike) (?P<x>[a-z][a-z \-]{1,50})$")
ACK = _rx(r"^(?:not yet|not now|maybe(?: later)?|later|nothing|nothing really|never ?mind|nvm|idk|"
          r"i don't know|i'm not sure|not sure|hmm+|h+m+|lol|haha+|ha|cool|ok cool|nice|alright|all right|"
          r"fine|i see|interesting|wow|oh|ah|really|whatever|same|me too|true|fair enough|got it|"
          r"you're welcome|your welcome|no problem|np|anytime|bruh|lmao|omg)$")
POSITIVE = {"happy", "great", "good", "fine", "ok", "okay", "excited", "glad", "awesome"}


def reply(text: str, session: "Session", persona: "Persona") -> SmallTalk | None:
    """Return a small-talk reply, or None if ``text`` should be handled as a question/topic."""
    t = standardise(text)
    if not t:
        return None
    name = session.memory.recall("name", "")
    say = persona.say

    if CHAT_OFF.search(t):
        return SmallTalk(say("chat_off"), chat_mode=False)
    if CHAT_ON.search(t):
        return SmallTalk(say("chat_on", name=name), chat_mode=True)

    # --- about the user --------------------------------------------------
    if CREATOR.search(t):
        session.memory.remember("creator", name or "you")
        return SmallTalk(say("user_creator", name=name))
    m = FEELING.search(t)
    if m:
        key = "user_feel_good" if m.group("f") in POSITIVE else "user_feel_bad"
        text_out = say(key, feeling=m.group("f"), name=name)
        if re.search(r"\b(?:how about you|and you|what about you|wbu|hbu|how are you)\b", t):
            text_out += " " + say("how_are_you_short")
        return SmallTalk(text_out)
    m = I_DO.match(t)
    if m:
        session.memory.remember(m.group("v"), m.group("x"))
        return SmallTalk(say("user_fact", fact=f"you {m.group('v')} {m.group('x')}"))
    m = I_FROM.match(t)
    if m:
        session.memory.remember("from", m.group("x"))
        return SmallTalk(say("user_fact", fact=f"you're from {m.group('x').title()}"))
    m = I_LIKE.match(t)
    if m:
        key = "user_dislikes" if m.group("v") in ("hate", "dislike") else "user_likes"
        return SmallTalk(say(key, x=m.group("x")))
    m = I_AM.match(t)
    if m:
        session.memory.remember("is_a", m.group("x"))
        return SmallTalk(say("user_is", x=m.group("x")))
    if ACK.match(t):
        return SmallTalk(say("ack"))

    # --- about PEGASUS -----------------------------------------------------
    topic = session.self_topic
    # "do you know when the war ended": the "you" belongs to the request, not the topic.
    rest = INFO_REQUEST.sub("", t)
    second_person = bool(SECOND_PERSON.search(rest))
    key = self_topic(t) if second_person else None

    # Follow-ups to the last exchange about PEGASUS: "who are they?", "why?", "for marks".
    if topic and f"{topic}_more" in persona.templates and (key == topic or (key is None and _is_followup(t))):
        return SmallTalk(say(f"{topic}_more", name=name, creator=_creator(session)), topic=topic)

    if rest != t and not second_person:
        return None

    m = YOU_ARE.match(t)
    if m:
        return _about_you_are(m.group("x"), session, persona)
    m = YOU_VERB.match(t)
    if m:
        return SmallTalk(say("you_verb", x=reflect(m.group("x"))), topic="self_generic")

    if key:
        if key == "self_creator" and session.memory.recall("creator", ""):
            return SmallTalk(say("self_creator_user", name=name), topic=key)
        return SmallTalk(say(key, name=name, creator=_creator(session)), topic=key)
    m = FAVORITE.search(t)
    if m:
        return SmallTalk(say("self_favorite", x=m.group("x").strip()))
    m = LIKES.match(t)
    if m:
        return SmallTalk(say("self_likes", x=m.group("x").strip()))
    m = OPINION.match(t)
    if m:
        return SmallTalk(say("self_opinion", x=(m.group("x") or m.group("y")).strip()))
    if WHAT_DO_YOU_MEAN.match(t):
        return SmallTalk(say("clarify_self"))
    if second_person and TALKING_TO_YOU.search(t):
        return SmallTalk(say("talking_to_me", name=name))
    # Any other question or remark addressed to "you" is about PEGASUS: never a search.
    if second_person:
        return SmallTalk(say("self_generic", name=name), topic="self_generic")
    return None


# ---------------------------------------------------------------------------
# Helpers for talk about PEGASUS
# ---------------------------------------------------------------------------

WHAT_DO_YOU_MEAN = _rx(r"^(?:what do you mean|what does that mean|huh|what|i don't understand|you lost me|"
                       r"what are you (?:on about|talking about|saying))$")
SECOND_PERSON = _rx(r"\b(?:you|your|yours|yourself|you're|you've|you'll|you'd)\b")
TALKING_TO_YOU = _rx(r"(?:talking|speaking|saying (?:it |this |that )?|asking|referring) to you|"
                     r"(?:i mean|i meant|i'm asking) you|not (?:a )?search")
YOU_ARE = _rx(r"^(?:but |so |well |no,? |yes,? )?(?:you're|you are|you r) (?:just |only |really |so |such )?"
              r"(?:a |an |the |my )?(?P<x>[a-z][a-z' \-]{0,60})$")
YOU_VERB = _rx(r"^(?:but |so )?you (?P<x>(?:don't|can't|never|always|didn't|keep|should|need to|have to|must|"
               r"won't|seem|sound|look) .+)$")

# Keyword groups used when a message mentions "you": checked in order.
_SELF_KEYWORDS: list[tuple[str, re.Pattern[str]]] = [
    ("self_purpose", _rx(r"\bwhy\b.*\b(?:created|made|built|exist|born|programmed|developed)\b|"
                         r"\b(?:purpose|goal|mission|point of you|reason you|what are you for|what do you do|"
                         r"what were you made for|what were you created for)\b")),
    ("self_creator", _rx(r"\b(?:creator|creators|developer|developers|maker|makers|programmer|author|owner|"
                         r"father|dad|mother|mom|parents?|inventor)\b|\bwho\b.*\b(?:made|created|built|"
                         r"programmed|coded|developed|wrote|designed|owns)\b")),
    ("self_born", _rx(r"\b(?:born|birthday|how old|your age|when were you (?:made|created|built))\b")),
    ("self_feelings", _rx(r"\b(?:feel|feeling|feelings|emotions?|happy|sad|lonely|bored|angry|scared|alive|"
                          r"conscious|sentient|self.aware|love|hurt)\b")),
    ("self_nature", _rx(r"\b(?:ai|robot|bot|machine|program|computer|chatgpt|human|person|llm|smart|"
                        r"intelligent|how do you work|made of|real)\b")),
    ("self_where", _rx(r"\bwhere\b.*\b(?:live|from|are you|come from|located)\b")),
    ("self_body", _rx(r"\b(?:sleep|eat|dream|breathe|body)\b")),
    ("self_memory", _rx(r"\b(?:remember|memory|forget|learn)\b")),
    ("self_friend", _rx(r"\b(?:friend|friends|like me|love me)\b")),
    ("self_project", _rx(r"\b(?:project|assignment|coursework|marks|grade|graded|university|college|school)\b")),
    ("self_name", _rx(r"\b(?:name|called|named)\b")),
]

POSITIVE_WORDS = {"cool", "smart", "great", "awesome", "nice", "good", "funny", "amazing", "helpful", "best",
                  "the best", "clever", "fast", "brilliant", "kind", "sweet", "fun", "interesting", "genius"}
NEGATIVE_WORDS = {"dumb", "stupid", "useless", "bad", "slow", "boring", "annoying", "wrong", "weird",
                  "broken", "rubbish", "terrible", "idiot", "confusing", "repetitive"}


def self_topic(t: str) -> str | None:
    """Which question-about-PEGASUS template fits ``t`` (already standardised)?"""
    for pattern, key in SELF_RULES:
        if pattern.search(t):
            return key
    for key, pattern in _SELF_KEYWORDS:
        if pattern.search(t):
            return key
    return None


def _creator(session: "Session") -> str:
    """Who built PEGASUS: from config (``Config.creator_name``) or what the user said this session."""
    return session.memory.recall("creator", "") or session.creator_name or "my developer"


_FOLLOWUP_START = _rx(r"^(?:and |so |but |ok |okay )?(?:why|how|really|seriously|tell me more|what else|who|"
                      r"what|when|where|is that|are they|do you know)\b")
_FOLLOWUP_PRONOUN = _rx(r"\b(?:they|them|their|he|him|his|she|her|it|that|this|those|these)\b")


_FOLLOWUP_FILLER = {"know", "tell", "more", "really", "seriously", "else", "here's", "mean", "say"}


def _is_followup(t: str) -> bool:
    """A short message that continues the last topic: "who are they?", "why?", "tell me more".

    It must not bring in a new subject: "do you know when the Eiffel Tower was built" has
    several content words, so it is a new question, not a follow-up.
    """
    if len(t.split()) > 9:
        return False
    from pegasus.nlp.text import STOPWORDS
    content = [w for w in re.findall(r"[a-z']+", t) if w not in STOPWORDS and w not in _FOLLOWUP_FILLER]
    if len(content) > 1:
        return False
    return bool(_FOLLOWUP_START.match(t) or _FOLLOWUP_PRONOUN.search(t)
                or re.match(r"^(?:for|to|with|about|because|since|as) ", t))


def _about_you_are(x: str, session: "Session", persona: "Persona") -> SmallTalk:
    """Replies to "you are ..." statements."""
    x = x.strip()
    words = set(x.split())
    say = persona.say
    creator = _creator(session)
    if words & NEGATIVE_WORDS:
        return SmallTalk(say("you_are_negative", x=x), topic="self_generic")
    if words & POSITIVE_WORDS or x in POSITIVE_WORDS:
        return SmallTalk(say("you_are_positive", x=x), topic="self_generic")
    key = self_topic(x)
    if key in ("self_project", "self_nature"):
        return SmallTalk(say(key, creator=creator, name=session.memory.recall("name", "")), topic=key)
    return SmallTalk(say("you_are_generic", x=reflect(x).replace("I ", "I ")), topic="self_generic")


# ---------------------------------------------------------------------------
# Search requests: PEGASUS only searches when asked
# ---------------------------------------------------------------------------

_SEARCH_PREFIX = re.compile(
    r"^(?:(?:can|could|would|will) you (?:please )?|please |go |now |ok(?:ay)? |so |then |and )?"
    r"(?:search(?: the web| online| the internet| google)?(?: for| about| up)?|look up|look (?:it|that|this) up|"
    r"google|find out(?: about)?|research|check online(?: for)?|look for)"
    r"(?:\s+(?P<q>.+?))?\s*$"
)
_SEARCH_SUFFIX = re.compile(r"^(?P<q>.+?),?\s+(?:look it up|search it(?: up)?|search for it|google it|look that up)$")
_TRAILING = re.compile(r"\s+(?:for me|please|now|online|on the internet|on the web)$")


def search_request(text: str) -> str | None:
    """If ``text`` asks PEGASUS to search, return what to search for.

    Returns ``""`` when the user asked to search but gave no query ("ok search"),
    and ``None`` when the message is not a search request at all.
    """
    t = standardise(text)
    m = _SEARCH_PREFIX.match(t) or _SEARCH_SUFFIX.match(t)
    if not m:
        return None
    query = (m.group("q") or "").strip()
    previous = None
    while previous != query:
        previous = query
        query = _TRAILING.sub("", query).strip()
    # Return the query with its original capitals ("France", not "france"): capitals help
    # the question parser find names.
    original = re.sub(r"\s+", " ", text).strip()
    start = original.lower().find(query)
    if query and start >= 0:
        return original[start:start + len(query)]
    return query


# ---------------------------------------------------------------------------
# Reacting to statements (ELIZA-style reflections and topic reactions)
# ---------------------------------------------------------------------------

# Swap first and second person when echoing the user's words back.
_REFLECT = {"i": "you", "me": "you", "my": "your", "mine": "yours", "am": "are", "i'm": "you're",
            "myself": "yourself", "you": "I", "your": "my", "yours": "mine", "you're": "I'm",
            "was": "were", "i've": "you've", "i'll": "you'll"}


def reflect(fragment: str) -> str:
    """"my exams are hard" -> "your exams are hard"; "you are cool" -> "I am cool"."""
    out: list[str] = []
    words = fragment.split()
    for i, w in enumerate(words):
        r = _REFLECT.get(w, w)
        # "you" as an object becomes "me": "i like you" -> "you like me".
        if w == "you" and i > 0 and words[i - 1] not in {"and", "that", "if", "because", "when", "but"}:
            r = "me"
        out.append(r)
    text = " ".join(out)
    text = re.sub(r"\bI are\b", "I am", text)
    text = re.sub(r"\bI were\b", "I was", text)
    return text


REFLECTIONS: list[tuple[re.Pattern[str], str]] = [
    (_rx(r"^i think (?P<x>.+)$"), "reflect_think"),
    (_rx(r"^i (?:want|wish|would like) (?:to )?(?P<x>.+)$"), "reflect_want"),
    (_rx(r"^i need (?:to )?(?P<x>.+)$"), "reflect_need"),
    (_rx(r"^i (?:can't|cannot|can not) (?P<x>.+)$"), "reflect_cant"),
    (_rx(r"^i feel (?P<x>.+)$"), "reflect_feel"),
    (_rx(r"^i (?:had|have) (?:a |an )?(?P<x>.+)$"), "reflect_have"),
    (_rx(r"^because (?P<x>.+)$"), "reflect_because"),
    (_rx(r"^my (?P<x>.+)$"), "reflect_my"),
    (_rx(r"^(?:i'm|i am) (?:going to|gonna) (?P<x>.+)$"), "reflect_going"),
]

# Keyword -> reaction template key. The first keyword found wins.
TOPIC_REACTIONS: list[tuple[set[str], str]] = [
    ({"marks", "grade", "grades", "graded", "coursework"}, "react_project"),
    ({"exam", "exams", "test", "school", "college", "university", "homework", "assignment", "class",
      "lecture", "semester", "study", "studying"}, "react_study"),
    ({"job", "work", "boss", "office", "shift", "career", "interview"}, "react_work"),
    ({"music", "song", "songs", "album", "band", "singer", "guitar", "piano"}, "react_music"),
    ({"game", "games", "gaming", "playstation", "xbox", "minecraft", "fortnite", "valorant"}, "react_games"),
    ({"food", "hungry", "eat", "eating", "dinner", "lunch", "breakfast", "pizza", "biryani", "cook"},
     "react_food"),
    ({"weather", "rain", "raining", "hot", "cold", "sunny", "snow", "storm"}, "react_weather"),
    ({"code", "coding", "python", "program", "programming", "bug", "computer", "electronics", "circuit",
      "engineering"}, "react_code"),
    ({"movie", "movies", "film", "series", "show", "anime", "netflix"}, "react_movies"),
    ({"football", "soccer", "cricket", "basketball", "match", "gym", "sport", "sports"}, "react_sport"),
    ({"friend", "friends", "family", "mom", "dad", "brother", "sister", "girlfriend", "boyfriend"},
     "react_people"),
    ({"sleep", "sleepy", "tired", "night", "bed"}, "react_sleep"),
]


def react(text: str, session: "Session", persona: "Persona") -> str | None:
    """A conversational reaction to a statement, or None if nothing fits."""
    t = standardise(text)
    for pattern, key in REFLECTIONS:
        m = pattern.match(t)
        if m:
            return persona.say(key, x=reflect(m.group("x")))
    words = set(re.findall(r"[a-z']+", t))
    for keywords, key in TOPIC_REACTIONS:
        if words & keywords:
            return persona.say(key)
    return None
