"""Intent detection: deciding what kind of message the user sent.

An *intent* is the purpose of a message: a greeting, a thank-you, a factual
question and so on. PEGASUS detects intents with ordered regular-expression
rules. The first rule that matches wins, so specific rules come first.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum

from pegasus.nlp.text import normalize


class Intent(Enum):
    EMPTY = "empty"
    GREETING = "greeting"
    FAREWELL = "farewell"
    THANKS = "thanks"
    HOW_ARE_YOU = "how_are_you"
    ABOUT_BOT = "about_bot"
    CAPABILITIES = "capabilities"
    JOKE = "joke"
    AFFIRM = "affirm"
    DENY = "deny"
    PRAISE = "praise"
    COMPLAINT = "complaint"
    QUESTION = "question"
    STATEMENT = "statement"


@dataclass
class IntentResult:
    """What ``detect_intent`` found.

    ``greeted`` is True when a greeting came in front of something else,
    e.g. "hi, who wrote Hamlet?" -> intent QUESTION, greeted True.
    ``remainder`` is the message with that greeting removed.
    """

    intent: Intent
    remainder: str
    greeted: bool = False


def _rx(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern, re.IGNORECASE)


# Greeting at the very start of a message (and what follows it).
_GREETING_PREFIX = _rx(
    r"^(?:hi|hello|hey|hiya|howdy|greetings|yo|good (?:morning|afternoon|evening|day)"
    r"|hi there|hello there|hey there)(?![\w'])(?:\s+(?:pegasus|there|buddy|friend))?[\s,!.]*"
)

# (intent, pattern) pairs, checked in order against the whole message.
_RULES: list[tuple[Intent, re.Pattern[str]]] = [
    (Intent.FAREWELL, _rx(r"^(?:bye|goodbye|good bye|see (?:you|ya)(?: later)?|farewell|"
                          r"good ?night|later|cya|take care|i(?:'m| am) (?:leaving|off))\W*$")),
    (Intent.THANKS, _rx(r"^(?:thanks?(?: you)?(?: (?:so|very) much)?|thank u|thx|ty|cheers|"
                        r"much appreciated|appreciate it)(?: pegasus)?\W*$")),
    (Intent.HOW_ARE_YOU, _rx(r"^(?:how are you|how're you|how are u|how do you do|"
                             r"how(?:'s| is) it going|what'?s up|how have you been|"
                             r"how are things)(?: doing| today)?\W*$")),
    (Intent.ABOUT_BOT, _rx(r"^(?:who are you|what are you|what(?:'s| is) your name|introduce yourself|"
                           r"are you (?:a )?(?:bot|robot|ai|human|real)|tell me about yourself)\W*$")),
    (Intent.CAPABILITIES, _rx(r"^(?:what can you do|help|what do you do|how do you work|"
                              r"how can you help(?: me)?|what are you able to do)\W*$")),
    (Intent.JOKE, _rx(r"^(?:tell me a joke|(?:say|tell) (?:me )?something funny|"
                      r"make me laugh|know any jokes|another joke|joke)\W*$")),
    (Intent.AFFIRM, _rx(r"^(?:yes|yeah|yep|yup|sure|ok|okay|correct|right|exactly|"
                        r"that'?s right|indeed|of course)\W*$")),
    (Intent.DENY, _rx(r"^(?:no+|nope|nah|not really|wrong|that'?s wrong|incorrect)(?:[\s,!.]+(?:no+|nope|nah))*\W*$")),
    (Intent.PRAISE, _rx(r"^(?:(?:that'?s |you(?:'re| are) )?(?:a |such a |so )?(?:great|awesome|amazing|cool|nice|"
                        r"perfect|brilliant|helpful|smart|good job|well done|good boy|good bot|good|the best)"
                        r"(?: job| boy| bot)?\W*)$")),
    (Intent.COMPLAINT, _rx(r"^(?:(?:that'?s |you(?:'re| are) )?(?:useless|dumb|stupid|"
                           r"not helpful|unhelpful|bad|terrible)\W*|that'?s not what i asked\W*)$")),
]

_QUESTION_START = _rx(
    r"^(?:who|whom|whose|what|when|where|why|which|how|is|are|was|were|do|does|did|"
    r"can|could|will|would|should|has|have|had|may|might|shall)\b"
)
_COMMAND_START = _rx(
    r"^(?:tell me|explain|define|describe|search(?: for)?|look up|find(?: out)?|"
    r"give me|show me|i want to know|i'd like to know|do you know|what about|"
    r"how about|and (?:what about )?|summari[sz]e|list)\b"
)


def detect_intent(message: str) -> IntentResult:
    """Classify ``message`` into an :class:`Intent`."""
    text = normalize(message)
    if not text:
        return IntentResult(Intent.EMPTY, "")

    greeted = False
    match = _GREETING_PREFIX.match(text)
    if match:
        remainder = text[match.end():].strip()
        if not remainder:
            return IntentResult(Intent.GREETING, "", greeted=True)
        greeted = True
        text = remainder

    for intent, pattern in _RULES:
        if pattern.match(text):
            return IntentResult(intent, text, greeted)

    if text.endswith("?") or _QUESTION_START.match(text) or _COMMAND_START.match(text):
        return IntentResult(Intent.QUESTION, text, greeted)
    return IntentResult(Intent.STATEMENT, text, greeted)
