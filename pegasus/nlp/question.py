"""Question understanding: what is being asked, about what, expecting what.

Example::

    >>> q = parse_question("When was the Eiffel Tower built?")
    >>> q.qtype, q.answer_type, q.subject, q.predicate
    (<QType.WHEN: 'when'>, <AnswerType.DATE: 'date'>, 'the Eiffel Tower', 'built')

The parser uses ordered patterns plus a few word lists. It is not a full
grammar, but it covers the common shapes of factual English questions.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum

from pegasus.nlp.text import STOPWORDS, content_terms, normalize, words
from pegasus.nlp.units import ATTRIBUTE_FAMILIES, split_unit


class QType(Enum):
    WHO = "who"
    WHAT = "what"
    WHEN = "when"
    WHERE = "where"
    WHY = "why"
    HOW = "how"
    HOW_MANY = "how_many"
    WHICH = "which"
    YES_NO = "yes_no"
    DEFINITION = "definition"
    TOPIC = "topic"          # "tell me about X", or a bare topic like "black holes"


class AnswerType(Enum):
    PERSON = "person"
    DATE = "date"
    PLACE = "place"
    NUMBER = "number"
    DEFINITION = "definition"
    REASON = "reason"
    METHOD = "method"
    BOOLEAN = "boolean"
    TEXT = "text"


@dataclass
class ParsedQuestion:
    """The result of parsing one question."""

    text: str                      # the cleaned question
    qtype: QType
    answer_type: AnswerType
    subject: str                   # main noun phrase, e.g. "the capital of France"
    entity: str                    # best single thing it is about, e.g. "France"
    predicate: str = ""            # verb or attribute, e.g. "built", "capital"
    attribute: str = ""            # for "the X of Y" questions: X
    keywords: list[str] = field(default_factory=list)
    unit_family: str | None = None # e.g. "mass" for "...in kilograms?" or "how heavy..."
    unit: str = ""                 # the unit word the user asked for, e.g. "kilograms"

    @property
    def search_query(self) -> str:
        """Text to send to a web search engine."""
        return self.text.rstrip("?.! ")

    @property
    def topic_query(self) -> str:
        """Short text naming the topic, for encyclopedia lookups."""
        return strip_determiners(self.entity or self.subject) or self.search_query


# ---------------------------------------------------------------------------
# Word lists
# ---------------------------------------------------------------------------

AUXILIARIES = {
    "is", "are", "was", "were", "do", "does", "did", "can", "could", "will",
    "would", "should", "has", "have", "had", "may", "might", "shall", "am",
}
DETERMINERS = {"the", "a", "an", "this", "that", "these", "those"}

# Attribute nouns in "the X of Y" -> expected answer type.
ATTRIBUTE_TYPES: dict[str, AnswerType] = {
    "capital": AnswerType.PLACE, "location": AnswerType.PLACE, "birthplace": AnswerType.PLACE,
    "headquarters": AnswerType.PLACE, "origin": AnswerType.PLACE,
    "population": AnswerType.NUMBER, "height": AnswerType.NUMBER, "area": AnswerType.NUMBER,
    "size": AnswerType.NUMBER, "length": AnswerType.NUMBER, "weight": AnswerType.NUMBER,
    "mass": AnswerType.NUMBER, "age": AnswerType.NUMBER, "distance": AnswerType.NUMBER,
    "speed": AnswerType.NUMBER, "temperature": AnswerType.NUMBER, "diameter": AnswerType.NUMBER,
    "depth": AnswerType.NUMBER, "price": AnswerType.NUMBER, "cost": AnswerType.NUMBER,
    "gdp": AnswerType.NUMBER, "radius": AnswerType.NUMBER, "elevation": AnswerType.NUMBER,
    "president": AnswerType.PERSON, "founder": AnswerType.PERSON, "ceo": AnswerType.PERSON,
    "author": AnswerType.PERSON, "inventor": AnswerType.PERSON, "leader": AnswerType.PERSON,
    "king": AnswerType.PERSON, "queen": AnswerType.PERSON, "director": AnswerType.PERSON,
    "creator": AnswerType.PERSON, "owner": AnswerType.PERSON, "mayor": AnswerType.PERSON,
    "prime minister": AnswerType.PERSON, "father": AnswerType.PERSON, "mother": AnswerType.PERSON,
    "wife": AnswerType.PERSON, "husband": AnswerType.PERSON,
    "birthday": AnswerType.DATE, "date": AnswerType.DATE, "anniversary": AnswerType.DATE,
    "meaning": AnswerType.DEFINITION, "definition": AnswerType.DEFINITION,
}

HOW_NUMBER_WORDS = {
    "old", "tall", "long", "far", "big", "high", "deep", "wide", "heavy", "large",
    "fast", "hot", "cold", "small", "short", "often", "late", "early",
}

# Common irregular past participles (regular ones end in "-ed").
IRREGULAR_PARTICIPLES = {
    "built", "born", "made", "written", "found", "founded", "invented", "discovered",
    "known", "located", "situated", "called", "named", "drawn", "painted", "sung",
    "won", "lost", "begun", "done", "seen", "given", "taken", "held", "set", "led",
    "killed", "elected", "created", "formed", "established", "released", "published",
    "launched", "opened", "closed", "used", "spoken", "worn", "grown", "thrown",
    "dug", "sold", "bought", "told", "shot", "hit", "split", "run", "come", "become",
}
LEADING_FILLER = re.compile(
    r"^(?:(?:and|so|ok|okay|well|also|now|then|um|uh|hey|pegasus)[\s,]+)+", re.IGNORECASE
)
TRAILING_FILLER = re.compile(r"[\s,]+(?:please|pegasus|then|exactly|again)\W*$", re.IGNORECASE)


def strip_determiners(phrase: str) -> str:
    """Remove a leading "the/a/an/this..." from a phrase."""
    parts = phrase.split()
    while parts and parts[0].lower() in DETERMINERS:
        parts = parts[1:]
    return " ".join(parts)


def clean_question(text: str) -> str:
    """Normalise and remove filler words around the question."""
    text = normalize(text)
    text = LEADING_FILLER.sub("", text)
    text = TRAILING_FILLER.sub("", text)
    return text.strip().rstrip("?.! ").strip()


def _looks_like_participle(word: str) -> bool:
    w = word.lower()
    return w in IRREGULAR_PARTICIPLES or (w.endswith("ed") and len(w) > 4)


def proper_noun_spans(text: str) -> list[str]:
    """Find runs of Capitalised Words, e.g. "Eiffel Tower", "Bank of England".

    The first word of the text is ignored if it is a question word or
    auxiliary, because it is capitalised only as the start of a sentence.
    """
    tokens = words(text)
    spans: list[str] = []
    current: list[str] = []
    connectors = {"of", "the", "de", "da", "von", "van", "and", "&"}
    for i, tok in enumerate(tokens):
        lower = tok.lower()
        is_cap = tok[:1].isupper() or (tok[:1].isdigit() and bool(current))
        if i == 0 and (lower in AUXILIARIES or lower in STOPWORDS or lower in {
            "who", "what", "when", "where", "why", "how", "which", "tell", "define",
            "explain", "describe", "search", "find", "list", "give", "show",
        }):
            is_cap = False
        if is_cap and lower not in {"i"}:
            current.append(tok)
        elif current and lower in connectors and i + 1 < len(tokens) and tokens[i + 1][:1].isupper():
            current.append(tok)
        else:
            if current:
                spans.append(" ".join(current))
            current = []
    if current:
        spans.append(" ".join(current))
    # Drop trailing connectors ("Bank of" -> "Bank").
    cleaned = []
    for span in spans:
        parts = span.split()
        while parts and parts[-1].lower() in connectors:
            parts.pop()
        if parts and parts[-1].endswith("'s"):
            parts[-1] = parts[-1][:-2]          # "France's" -> "France"
        if parts:
            cleaned.append(" ".join(parts))
    return cleaned


def _split_attribute(subject: str) -> tuple[str, str]:
    """For "the capital of France" return ("capital", "France")."""
    possessive = re.match(r"^(?:the\s+)?(.+?)'s?\s+(.+)$", subject)
    if possessive and possessive.group(0).count("'") == 1:
        # "France's population" -> ("population", "France")
        return possessive.group(2).strip(), possessive.group(1).strip()
    match = re.match(r"^(?:the\s+)?(.+?)\s+of\s+(.+)$", subject, re.IGNORECASE)
    if not match:
        return "", ""
    attribute, owner = match.group(1).strip(), match.group(2).strip()
    if len(attribute.split()) > 3:
        return "", ""
    return attribute, owner


def _choose_entity(subject: str, owner: str, text: str) -> str:
    spans = proper_noun_spans(text)
    if spans:
        # The first name is usually the subject: "how far is the Moon from Earth" -> "Moon".
        return spans[0]
    if owner:
        return strip_determiners(owner)
    return strip_determiners(subject)


# ---------------------------------------------------------------------------
# Main parser
# ---------------------------------------------------------------------------

_P = re.IGNORECASE
_PATTERNS: list[tuple[re.Pattern[str], QType]] = [
    (re.compile(r"^(?:tell me|teach me|talk) (?:more )?about (?P<rest>.+)$", _P), QType.TOPIC),
    (re.compile(r"^(?:what|how) about (?P<rest>.+)$", _P), QType.TOPIC),
    (re.compile(r"^(?:describe|summari[sz]e|explain(?: to me)?)(?: what)? (?P<rest>.+)$", _P), QType.TOPIC),
    (re.compile(r"^(?:search(?: for| the web for)?|look up|google|find(?: out)?(?: about)?)"
                r" (?P<rest>.+)$", _P), QType.TOPIC),
    (re.compile(r"^(?:define|definition of|meaning of|what(?:'s| is) the (?:meaning|definition) of)"
                r" (?P<rest>.+)$", _P), QType.DEFINITION),
    (re.compile(r"^what (?:does|do) (?P<rest>.+?) mean$", _P), QType.DEFINITION),
    (re.compile(r"^(?:do you know|i want to know|i'd like to know|can you tell me|could you tell me)"
                r" (?P<rest>.+)$", _P), QType.WHAT),  # re-parsed below
    (re.compile(r"^how (?:many|much)\b(?P<rest>.*)$", _P), QType.HOW_MANY),
    (re.compile(r"^how (?P<adj>" + "|".join(sorted(HOW_NUMBER_WORDS)) + r")\b(?P<rest>.*)$", _P),
     QType.HOW_MANY),
    (re.compile(r"^(?:who|whom|whose)\b(?P<rest>.*)$", _P), QType.WHO),
    (re.compile(r"^when\b(?P<rest>.*)$", _P), QType.WHEN),
    (re.compile(r"^where\b(?P<rest>.*)$", _P), QType.WHERE),
    (re.compile(r"^why\b(?P<rest>.*)$", _P), QType.WHY),
    (re.compile(r"^which\b(?P<rest>.*)$", _P), QType.WHICH),
    (re.compile(r"^how\b(?P<rest>.*)$", _P), QType.HOW),
    (re.compile(r"^what(?:'s)?\b(?P<rest>.*)$", _P), QType.WHAT),
    (re.compile(r"^(?:is|are|was|were|do|does|did|can|could|will|would|should|has|have|had)\b"
                r"(?P<rest>.*)$", _P), QType.YES_NO),
]

_DEFAULT_ANSWER = {
    QType.WHO: AnswerType.PERSON, QType.WHEN: AnswerType.DATE, QType.WHERE: AnswerType.PLACE,
    QType.WHY: AnswerType.REASON, QType.HOW: AnswerType.METHOD, QType.HOW_MANY: AnswerType.NUMBER,
    QType.WHICH: AnswerType.TEXT, QType.YES_NO: AnswerType.BOOLEAN,
    QType.DEFINITION: AnswerType.DEFINITION, QType.TOPIC: AnswerType.DEFINITION,
    QType.WHAT: AnswerType.TEXT,
}


def parse_question(raw: str) -> ParsedQuestion:
    """Parse a question (or topic request) into a :class:`ParsedQuestion`."""
    text = clean_question(raw)
    # "mass of the Sun in kilograms" -> "mass of the Sun", unit family "mass".
    text, family, unit_word = split_unit(text)
    qtype = QType.TOPIC
    rest = text
    for pattern, kind in _PATTERNS:
        match = pattern.match(text)
        if match:
            qtype, rest = kind, match.group("rest").strip()
            if pattern.pattern.startswith("^(?:do you know"):
                # "Do you know who wrote Hamlet" -> parse "who wrote Hamlet".
                inner = parse_question(rest)
                inner.text = text
                return inner
            break

    answer = _DEFAULT_ANSWER[qtype]
    tokens = rest.split()
    predicate = ""

    # Remove a leading auxiliary: "was the Eiffel Tower built" -> "the Eiffel Tower built".
    aux = ""
    if tokens and tokens[0].lower() in AUXILIARIES and qtype not in (QType.TOPIC, QType.DEFINITION):
        aux = tokens[0].lower()
        tokens = tokens[1:]

    if qtype == QType.HOW_MANY:
        adj = re.match(r"^how (\w+)", text, re.IGNORECASE)
        if adj and adj.group(1).lower() in HOW_NUMBER_WORDS:
            predicate = adj.group(1).lower()
        # "how many moons does Mars have" -> drop trailing "have"; noun after "many" is predicate.
        # ("how much does the Sun weigh": no noun; the verb at the end is the predicate.)
        elif tokens and not aux:
            predicate = tokens[0]
            tokens = tokens[1:]
            if tokens and tokens[0].lower() in AUXILIARIES:
                aux = tokens[0].lower()
                tokens = tokens[1:]
        if tokens and tokens[-1].lower() in {"have", "has", "contain", "there"}:
            tokens = tokens[:-1]
        if tokens and tokens[0].lower() in {"is", "are", "was", "were"}:
            tokens = tokens[1:]

    elif qtype == QType.HOW and not aux and tokens and tokens[0].lower() == "to":
        tokens = tokens[1:]                       # "how to bake bread"

    # A trailing verb belongs to the predicate: "the Eiffel Tower built", "World War 2 end".
    if len(tokens) > 1 and qtype not in (QType.TOPIC, QType.DEFINITION):
        last = tokens[-1]
        if _looks_like_participle(last) or (aux in {"do", "does", "did"} and not last[:1].isupper()
                                            and not last[:1].isdigit()):
            predicate = predicate or last.lower()
            tokens = tokens[:-1]

    # "who founded Tesla" / "who wrote Hamlet": first word is a verb, not part of the subject.
    if qtype in (QType.WHO, QType.WHAT, QType.WHICH) and not aux and len(tokens) > 1:
        first = tokens[0].lower()
        if first.endswith(("ed", "es")) or first in IRREGULAR_PARTICIPLES or first in {
            "wrote", "won", "made", "discovered", "invented", "painted", "built", "sang",
            "directed", "owns", "runs", "leads", "plays", "killed", "became", "said", "started",
        }:
            predicate = predicate or first
            tokens = tokens[1:]

    subject = " ".join(tokens).strip(" ,")

    attribute, owner = _split_attribute(subject)
    if attribute:
        key = attribute.lower()
        key = strip_determiners(key)
        if key in ATTRIBUTE_TYPES and qtype in (QType.WHAT, QType.WHO, QType.WHICH, QType.HOW_MANY, QType.TOPIC):
            answer = ATTRIBUTE_TYPES[key]
        predicate = predicate or key

    # "what is X" / "who is X" with nothing else -> definition-style answer.
    if qtype == QType.WHAT and aux in {"is", "are", "was", "were"} and not attribute and not predicate:
        qtype, answer = QType.DEFINITION, AnswerType.DEFINITION
    if qtype == QType.WHO and aux in {"is", "was"} and not attribute and not predicate:
        if not subject.lower().startswith(("the ", "a ", "an ")):
            answer = AnswerType.DEFINITION       # "who is Ada Lovelace"

    if family and answer not in (AnswerType.NUMBER,):
        answer = AnswerType.NUMBER
    entity = _choose_entity(subject, owner, rest)
    return ParsedQuestion(
        text=text,
        qtype=qtype,
        answer_type=answer,
        subject=subject or rest,
        entity=entity,
        predicate=predicate,
        attribute=strip_determiners(attribute.lower()) if attribute else "",
        keywords=content_terms(text),
        unit_family=family or ATTRIBUTE_FAMILIES.get(strip_determiners(attribute.lower()) if attribute else "")
        or ATTRIBUTE_FAMILIES.get(predicate),
        unit=unit_word,
    )
