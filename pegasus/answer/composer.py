"""Build the final reply from ranked sentences.

PEGASUS never writes facts of its own. A reply is:

* a short framing phrase from the personality ("Here's what I found:"),
* one to three sentences copied from the sources, each tagged ``[n]``,
* a numbered list of the sources with their links.

If the best sentence scores below ``Config.min_answer_score`` PEGASUS says it
could not find a reliable answer instead of guessing.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from pegasus.config import Config
from pegasus.nlp.question import AnswerType, ParsedQuestion
from pegasus.personality.persona import Persona
from pegasus.ranking.scorer import Candidate, normalise_value


class ResponseKind(Enum):
    CHAT = "chat"            # small talk, greetings, jokes
    ANSWER = "answer"        # a sourced answer
    CLARIFY = "clarify"      # PEGASUS asks the user to choose a meaning
    UNKNOWN = "unknown"      # nothing reliable was found
    ERROR = "error"          # network or search failure


@dataclass
class Source:
    number: int
    title: str
    url: str


@dataclass
class Response:
    """Everything the interface needs to show one reply."""

    text: str
    kind: ResponseKind = ResponseKind.CHAT
    sources: list[Source] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    options: list[str] = field(default_factory=list)
    confidence: float = 0.0
    debug: list[str] = field(default_factory=list)
    end_conversation: bool = False   # True after "bye": the app should exit


VALUE_TYPES = (AnswerType.DATE, AnswerType.NUMBER, AnswerType.PERSON, AnswerType.PLACE)


def _overlap(a: Candidate, b: Candidate) -> float:
    """Jaccard similarity of two sentences' terms (0 = nothing shared, 1 = same)."""
    sa, sb = set(a.terms), set(b.terms)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def select_sentences(question: ParsedQuestion, ranked: list[Candidate], config: Config) -> list[Candidate]:
    """Choose which ranked sentences to show."""
    top = ranked[0]
    chosen = [top]
    limit = config.max_answer_sentences
    if question.answer_type in VALUE_TYPES:
        limit = min(limit, 2)            # a direct fact needs little extra text

    # Definitions and topics read best as consecutive sentences of one source.
    if question.answer_type in (AnswerType.DEFINITION, AnswerType.METHOD, AnswerType.REASON):
        for c in ranked[1:40]:
            if len(chosen) >= limit:
                break
            if (c.document is top.document and c.paragraph_index == top.paragraph_index
                    and c.sentence_index == chosen[-1].sentence_index + 1
                    and c.score >= 0.45 * top.score):
                chosen.append(c)

    for c in ranked[1:]:
        if len(chosen) >= limit:
            break
        if c.score < 0.75 * top.score:
            break
        if any(_overlap(c, s) > 0.45 for s in chosen):
            continue
        if question.answer_type in VALUE_TYPES and top.value and c.value and \
                normalise_value(c.value) != normalise_value(top.value):
            continue                         # a disagreeing value goes in the conflict note instead
        chosen.append(c)
    return chosen


def find_conflict(question: ParsedQuestion, ranked: list[Candidate], chosen: list[Candidate]) -> list[Candidate]:
    """Return strong candidates from other sites that give a *different* value."""
    if question.answer_type not in VALUE_TYPES or not ranked[0].value:
        return []
    top = ranked[0]
    top_value = normalise_value(top.value)
    conflicts: list[Candidate] = []
    domains = {c.document.domain for c in chosen}
    for c in ranked[1:15]:
        if c.score < 0.8 * top.score:
            break
        if not c.value or c.document.domain in domains:
            continue
        if (normalise_value(c.value) != top_value and top.value.lower() not in c.text.lower()
                and c.value.lower() not in top.text.lower()):
            conflicts.append(c)
            domains.add(c.document.domain)
        if conflicts:
            break
    return conflicts


def compose_answer(question: ParsedQuestion, ranked: list[Candidate], config: Config,
                   persona: Persona) -> Response:
    """Turn ranked candidates into a :class:`Response`."""
    if not ranked or ranked[0].score < config.min_answer_score:
        key, values = "unknown", {}
        if question.unit_family:
            nouns = {"length": "distance or length", "mass": "mass", "population": "population",
                     "money": "amount", "temperature": "temperature", "speed": "speed", "area": "area"}
            what = f"in {question.unit}" if question.unit else \
                f"for the {nouns.get(question.unit_family, question.unit_family)}"
            key, values = "unknown_unit", {"what": what}
        response = Response(persona.say(key, **values), ResponseKind.UNKNOWN,
                            confidence=ranked[0].score if ranked else 0.0)
        # Point to the closest sources so the user can look for themselves.
        seen: set[str] = set()
        for c in ranked[:10]:
            if c.url not in seen and not c.document.is_snippet:
                seen.add(c.url)
                response.sources.append(Source(len(response.sources) + 1, c.document.title, c.url))
            if len(response.sources) == 2:
                break
        return response

    chosen = select_sentences(question, ranked, config)
    conflicts = find_conflict(question, ranked, chosen)

    sources: list[Source] = []
    numbers: dict[str, int] = {}

    def number_for(c: Candidate) -> int:
        if c.url not in numbers:
            numbers[c.url] = len(numbers) + 1
            sources.append(Source(numbers[c.url], c.document.title, c.url))
        return numbers[c.url]

    lines = [f"{c.text} [{number_for(c)}]" for c in chosen]
    text = persona.say("answer_intro") + "\n" + " ".join(lines)
    if conflicts:
        details = ", ".join(
            [f"{chosen[0].value} [{number_for(chosen[0])}]"] +
            [f"{c.value} [{number_for(c)}]" for c in conflicts])
        text += "\n" + persona.say("conflict", details=details)
    return Response(text, ResponseKind.ANSWER, sources=sources, confidence=ranked[0].score)


def compose_clarification(term: str, options: list[str], persona: Persona) -> Response:
    lines = [persona.say("clarify", term=term)]
    lines += [f"  {i}. {option}" for i, option in enumerate(options, start=1)]
    lines.append(persona.say("clarify_hint"))
    return Response("\n".join(lines), ResponseKind.CLARIFY, options=list(options))
