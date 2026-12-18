"""Build the final reply from ranked sentences.

PEGASUS never writes facts of its own. A reply is:

* for a "how much / how tall" question, one short line built from the figure a source gives:
  "The mass of the Sun is about 1.989 × 10^30 kg. [1]" (the figure is copied, never invented);
* otherwise one sentence (two for "what is X?") copied from the sources, tagged ``[n]``,
  with long sentences trimmed to the part that answers;
* a numbered list of the sources with their links.

Anything else worth reading is kept in ``Response.more`` and shown only when the user says
"more" (or types ``/more``).

If the best sentence scores below ``Config.min_answer_score`` PEGASUS says it
could not find a reliable answer instead of guessing.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum

from pegasus.config import Config
from pegasus.nlp.question import AnswerType, ParsedQuestion
from pegasus.nlp.text import content_terms
from pegasus.personality.persona import Persona
from pegasus.ranking.scorer import Candidate, same_value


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
    more: list["Extra"] = field(default_factory=list)   # details shown only on "more"


@dataclass
class Extra:
    """A sentence held back from a short answer, with where it came from."""

    text: str
    title: str
    url: str


VALUE_TYPES = (AnswerType.DATE, AnswerType.NUMBER, AnswerType.PERSON, AnswerType.PLACE)


def _overlap(a: Candidate, b: Candidate) -> float:
    """Jaccard similarity of two sentences' terms (0 = nothing shared, 1 = same)."""
    sa, sb = set(a.terms), set(b.terms)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def sentence_limit(question: ParsedQuestion, config: Config) -> int:
    """How many sentences a reply shows: 1 for a direct fact, 2 for "what is X?"."""
    if question.answer_type in VALUE_TYPES:
        return 1
    return max(1, min(config.max_answer_sentences, 2))


# ---------------------------------------------------------------------------
# Short answers
# ---------------------------------------------------------------------------

_CLAUSE_SPLIT = re.compile(r"(?:;|:|\s[–—]\s|,\s(?=(?:and|but|which|while|so|whereas|although)\b))")
TRIM_WORDS = 30


def trim_sentence(text: str, keep: str = "", terms: set[str] | None = None) -> str:
    """Cut a very long sentence down to the clause that answers.

    The clause containing ``keep`` (usually the answer value) wins; otherwise the clause that
    shares most words with ``terms``. Cut parts are marked with "…".
    """
    if len(text.split()) <= TRIM_WORDS:
        return text
    clauses = [c.strip(" ,") for c in _CLAUSE_SPLIT.split(text) if c.strip(" ,")]
    if len(clauses) < 2:
        return text
    best = 0
    if keep and any(keep in c for c in clauses):
        best = next(i for i, c in enumerate(clauses) if keep in c)
    elif terms:
        best = max(range(len(clauses)), key=lambda i: len(set(content_terms(clauses[i])) & terms))
    start = end = best
    while len(" ".join(clauses[start:end + 1]).split()) < 8 and (start > 0 or end < len(clauses) - 1):
        if end < len(clauses) - 1:
            end += 1
        else:
            start -= 1
    part = "; ".join(clauses[start:end + 1]).rstrip(".")
    prefix = "…" if start > 0 else ""
    suffix = "…" if end < len(clauses) - 1 else "."
    return prefix + (part[0].upper() + part[1:] if not prefix else part) + suffix


_ADJECTIVE_LEADS = {"tall": "{owner} is about {value} tall", "high": "{owner} is about {value} high",
                    "long": "{owner} is about {value} long", "wide": "{owner} is about {value} wide",
                    "deep": "{owner} is about {value} deep",
                    "heavy": "{owner} has a mass of about {value}",
                    "weigh": "{owner} has a mass of about {value}"}


def _display(phrase: str, sentence: str) -> str:
    """Use the source's capitals for the subject: "the sun" -> "the Sun"."""
    words = []
    for word in phrase.split():
        if word.islower() and word not in ("the", "of", "a", "an", "from", "and"):
            found = [m.group(0) for m in re.finditer(rf"\b{re.escape(word)}\b", sentence, re.IGNORECASE)]
            capitalised = [f for f in found if not f.islower()]
            if capitalised:
                word = capitalised[0]
        words.append(word)
    return " ".join(words)


def lead_line(question: ParsedQuestion, top: Candidate, context: str = "") -> str:
    """One short line stating the figure a source gives, or "" if no template fits.

    Only the *wording* is ours ("The mass of the Sun is about ..."); the figure is copied
    exactly from the source sentence, which is cited.
    """
    if question.answer_type != AnswerType.NUMBER or not question.unit_family or not top.value:
        return ""
    value = top.value
    where = f"{top.text} {top.document.title} {context}"   # where to look up the subject's capitals
    subject = question.subject.strip()
    attribute = question.attribute.strip().lower()
    if attribute and re.match(rf"(?:the\s+)?{re.escape(attribute)}\s+of\s+", subject, re.IGNORECASE):
        owner = re.sub(rf"^(?:the\s+)?{re.escape(attribute)}\s+of\s+", "", subject, flags=re.IGNORECASE)
        line = f"the {attribute} of {_display(owner, where)} is about {value}"
    elif question.predicate.lower() in _ADJECTIVE_LEADS:
        line = _ADJECTIVE_LEADS[question.predicate.lower()].format(
            owner=_display(subject, where), value=value)
    elif question.predicate.lower() == "far":
        owner, _, other = subject.partition(" from ")
        owner = _display(owner, where)
        line = f"{owner} is about {value} from {_display(other, where)}" if other else \
            f"{owner} is about {value} away"
    else:
        return ""
    line = re.sub(r"\babout (?=(?:about|approximately|around|roughly|nearly|over|almost)\b)", "", line)
    return line[0].upper() + line[1:] + "."


def select_sentences(question: ParsedQuestion, ranked: list[Candidate], config: Config) -> list[Candidate]:
    """Choose which ranked sentences to show."""
    top = ranked[0]
    chosen = [top]
    limit = sentence_limit(question, config)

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
                not same_value(c.value, top.value):
            continue                         # a disagreeing value goes in the conflict note instead
        chosen.append(c)
    return chosen


def find_conflict(question: ParsedQuestion, ranked: list[Candidate], chosen: list[Candidate]) -> list[Candidate]:
    """Return strong candidates from other sites that give a *different* value."""
    if question.answer_type not in VALUE_TYPES or not ranked[0].value:
        return []
    top = ranked[0]
    conflicts: list[Candidate] = []
    domains = {c.document.domain for c in chosen}
    for c in ranked[1:15]:
        if c.score < 0.8 * top.score:
            break
        if not c.value or c.document.domain in domains:
            continue
        if (not same_value(c.value, top.value) and top.value.lower() not in c.text.lower()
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
        for want_snippets in (False, True):          # full pages first, then search results
            for c in ranked[:15]:
                if len(response.sources) == 2:
                    break
                if c.url not in seen and c.document.is_snippet == want_snippets:
                    seen.add(c.url)
                    response.sources.append(Source(len(response.sources) + 1, c.document.title, c.url))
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

    lead = lead_line(question, chosen[0], " ".join(c.text for c in ranked[:10]))
    key_terms = set(chosen[0].terms)
    if lead:
        text = f"{lead} [{number_for(chosen[0])}]"
        shown = []
    else:
        lines = [f"{trim_sentence(c.text, c.value, key_terms)} [{number_for(c)}]" for c in chosen]
        text = " ".join(lines)
        if question.answer_type not in VALUE_TYPES:
            text = persona.say("answer_intro") + "\n" + text
        shown = chosen
    if conflicts:
        details = ", ".join(
            [f"{chosen[0].value} [{number_for(chosen[0])}]"] +
            [f"{c.value} [{number_for(c)}]" for c in conflicts])
        text += "\n" + persona.say("conflict", details=details)
    response = Response(text, ResponseKind.ANSWER, sources=sources, confidence=ranked[0].score)
    response.more = collect_more(ranked, shown, conflicts)
    return response


def collect_more(ranked: list[Candidate], shown: list[Candidate], conflicts: list[Candidate],
                 limit: int = 4) -> list[Extra]:
    """Good sentences that were not shown, for when the user asks for more."""
    top = ranked[0]
    used = list(shown) + list(conflicts)
    extras: list[Extra] = []
    for c in ranked[:30]:
        if len(extras) >= limit or c.score < 0.5 * top.score:
            break
        if any(c is u for u in used) or any(_overlap(c, u) > 0.6 for u in used):
            continue
        extras.append(Extra(c.text, c.document.title, c.url))
        used.append(c)
    return extras


def compose_more(extras: list[Extra], persona: Persona, count: int = 2) -> tuple[Response, list[Extra]]:
    """Show the next ``count`` held-back sentences; return the reply and what is left."""
    if not extras:
        return Response(persona.say("no_more"), ResponseKind.CHAT), []
    sources: list[Source] = []
    numbers: dict[str, int] = {}
    lines = []
    for extra in extras[:count]:
        if extra.url not in numbers:
            numbers[extra.url] = len(numbers) + 1
            sources.append(Source(numbers[extra.url], extra.title, extra.url))
        lines.append(f"{extra.text} [{numbers[extra.url]}]")
    return Response("\n".join(lines), ResponseKind.ANSWER, sources=sources), extras[count:]


def compose_clarification(term: str, options: list[str], persona: Persona) -> Response:
    lines = [persona.say("clarify", term=term)]
    lines += [f"  {i}. {option}" for i, option in enumerate(options, start=1)]
    lines.append(persona.say("clarify_hint"))
    return Response("\n".join(lines), ResponseKind.CLARIFY, options=list(options))
