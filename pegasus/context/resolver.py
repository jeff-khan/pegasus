"""Reference resolution: working out what "it", "he", "there" refer to.

Example conversation::

    You: When was the Eiffel Tower built?
    You: How tall is it?        ->  "How tall is Eiffel Tower"
    You: What about Big Ben?    ->  "When was Big Ben built"? No: the last
                                    question was "How tall is it", so
                                    "How tall is Big Ben".

Algorithm (rule based):

1. Find pronouns in the message.
2. For each pronoun, pick the most recent mention whose kind is compatible
   ("he/she" need a PERSON or UNKNOWN thing; "it" needs a non-person).
3. Replace the pronoun. Possessives become "the X of Entity"
   ("its population" -> "the population of France").
4. Handle "what about X?" / "and X?" by re-using the previous question with
   the old entity swapped for the new one.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from pegasus.context.session import EntityKind, Mention, Session
from pegasus.nlp.question import AUXILIARIES, QType
from pegasus.nlp.text import STOPWORDS, normalize

# pronoun -> (kind it refers to, is it possessive?)
PRONOUNS: dict[str, tuple[EntityKind, bool]] = {
    "he": (EntityKind.PERSON, False), "him": (EntityKind.PERSON, False),
    "his": (EntityKind.PERSON, True), "she": (EntityKind.PERSON, False),
    "her": (EntityKind.PERSON, True), "hers": (EntityKind.PERSON, False),
    "himself": (EntityKind.PERSON, False), "herself": (EntityKind.PERSON, False),
    "it": (EntityKind.THING, False), "its": (EntityKind.THING, True),
    "itself": (EntityKind.THING, False),
    "they": (EntityKind.GROUP, False), "them": (EntityKind.GROUP, False),
    "their": (EntityKind.GROUP, True),
    "there": (EntityKind.PLACE, False),
    "this": (EntityKind.THING, False), "that": (EntityKind.THING, False),
}

COMPATIBLE: dict[EntityKind, set[EntityKind]] = {
    EntityKind.PERSON: {EntityKind.PERSON, EntityKind.UNKNOWN},
    EntityKind.THING: {EntityKind.THING, EntityKind.PLACE, EntityKind.GROUP, EntityKind.UNKNOWN},
    EntityKind.GROUP: {EntityKind.GROUP, EntityKind.PERSON, EntityKind.THING, EntityKind.UNKNOWN},
    EntityKind.PLACE: {EntityKind.PLACE, EntityKind.UNKNOWN, EntityKind.THING},
}

_FOLLOWUP = re.compile(
    r"^(?:(?:and|but|ok|okay|so)\s+)?(?:what|how)\s+about\s+(?P<new>.+)$"
    r"|^(?:and|also)\s+(?P<new2>[^\s].*)$",
    re.IGNORECASE,
)
_TOKEN_SPLIT = re.compile(r"(\W+)")


@dataclass
class Resolution:
    """Result of resolving a message."""

    text: str                                   # message with references replaced
    replacements: list[tuple[str, str]] = field(default_factory=list)
    unresolved: list[str] = field(default_factory=list)
    followup: bool = False                      # built from the previous question

    @property
    def changed(self) -> bool:
        return bool(self.replacements) or self.followup


def _pick(kind: EntityKind, mentions: list[Mention]) -> Mention | None:
    """Most recent compatible mention; an exact kind match in the latest turn wins."""
    allowed = COMPATIBLE[kind]
    candidates = [m for m in mentions if m.kind in allowed]
    if not candidates:
        return None
    newest_turn = candidates[0].turn
    for mention in candidates:
        if mention.turn == newest_turn and mention.kind == kind:
            return mention
    return candidates[0]


def _is_pronoun_use(word: str, tokens: list[str], index: int) -> bool:
    """Filter out words that look like pronouns but are not references."""
    lower = word.lower()
    prev = tokens[index - 2].lower() if index >= 2 else ""
    nxt = tokens[index + 2].lower() if index + 2 < len(tokens) else ""
    if lower == "there" and (prev in {"is", "are", "was", "were"} or nxt in {
            "is", "are", "was", "were", "be"}):
        return False                       # "is there ...", "there are ..."
    if lower == "it" and nxt in {"take", "takes", "rain", "rains", "snow", "mean", "means"}:
        return False                       # "how long does it take", "what does it mean"
    if lower in {"this", "that"}:
        # Only a reference when it stands alone: "when was that built", "who made this".
        return nxt == "" or nxt in AUXILIARIES or nxt.endswith("ed") or nxt in {"built", "made"}
    return True


def _noun_phrase_after(tokens: list[str], index: int) -> tuple[str, int]:
    """Collect the words after a possessive: "its [average population]"."""
    collected: list[str] = []
    end = index + 1
    j = index + 2                     # tokens alternate word, separator, word...
    while j < len(tokens):
        tok = tokens[j]
        if tokens[j - 1].strip():     # punctuation between words ends the phrase
            break
        if not re.match(r"^[A-Za-z0-9\-]+$", tok) or tok.lower() in STOPWORDS or tok.lower() in AUXILIARIES:
            break
        collected.append(tok)
        end = j + 1
        j += 2
        if len(collected) == 4:
            break
    return " ".join(collected), end


def resolve(message: str, session: Session) -> Resolution:
    """Replace references in ``message`` using what ``session`` remembers."""
    text = normalize(message)
    mentions = session.recent_mentions()

    # --- "what about X?" follow-ups --------------------------------------
    match = _FOLLOWUP.match(text.rstrip("?.! "))
    last = session.last_question
    if match and last is not None:
        new = (match.group("new") or match.group("new2") or "").strip().rstrip("?.! ")
        # "and its population?" is a pronoun question, not a swap: handled below.
        first_word = new.split()[0].lower() if new else ""
        if new and first_word not in PRONOUNS and first_word not in {"what", "who", "when", "where",
                                                                       "why", "how", "which"}:
            old = last.entity
            if last.qtype not in (QType.TOPIC, QType.DEFINITION) and old and old.lower() in last.text.lower():
                swapped = re.sub(re.escape(old), new, last.text, count=1, flags=re.IGNORECASE)
                return Resolution(swapped, [(old, new)], followup=True)
            return Resolution(f"tell me about {new}", [], followup=True)

    # --- pronouns ------------------------------------------------------------
    tokens = _TOKEN_SPLIT.split(text)        # keeps separators at odd indexes
    out: list[str] = []
    replacements: list[tuple[str, str]] = []
    unresolved: list[str] = []
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        lower = tok.lower()
        if lower in PRONOUNS and _is_pronoun_use(tok, tokens, i):
            kind, possessive = PRONOUNS[lower]
            if lower == "her":
                # "her" is possessive before a noun ("her age"), otherwise an object ("about her").
                nxt = tokens[i + 2] if i + 2 < len(tokens) else ""
                possessive = bool(nxt) and nxt.lower() not in STOPWORDS
            mention = _pick(kind, mentions)
            if mention is None:
                unresolved.append(tok)
                out.append(tok)
                i += 1
                continue
            if possessive:
                phrase, j = _noun_phrase_after(tokens, i)
                if phrase:
                    out.append(f"the {phrase} of {mention.text}")
                    replacements.append((f"{tok} {phrase}", f"the {phrase} of {mention.text}"))
                    i = j
                    continue
                out.append(f"{mention.text}'s")
            elif lower == "there":
                prev = tokens[i - 2].lower() if i >= 2 else ""
                out.append(mention.text if prev in {"in", "from", "to", "at", "near"} else f"in {mention.text}")
            else:
                out.append(mention.text)
            replacements.append((tok, mention.text))
            i += 1
            continue
        out.append(tok)
        i += 1

    resolved = "".join(out)
    # A follow-up like "and its population?" lost its question word; keep it readable.
    resolved = re.sub(r"^(?:and|also|so)\s+", "", resolved, flags=re.IGNORECASE)
    return Resolution(resolved, replacements, unresolved)
