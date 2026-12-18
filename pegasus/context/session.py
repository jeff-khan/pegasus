"""Conversation state for one PEGASUS session.

The session remembers recent turns, the things (entities) talked about, the
last question asked, and any clarification PEGASUS is waiting for. All of it
lives in memory and is lost when the program exits (Stage 1 requirement).
"""

from __future__ import annotations

import re
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING

from pegasus.memory.session_memory import SessionMemory

if TYPE_CHECKING:  # imported only for type hints, avoids import cycles
    from pegasus.answer.composer import Source
    from pegasus.nlp.question import ParsedQuestion


class EntityKind(Enum):
    """Rough category of a thing, used to match pronouns ("he" -> PERSON)."""

    PERSON = "person"
    PLACE = "place"
    THING = "thing"
    GROUP = "group"
    UNKNOWN = "unknown"


@dataclass
class Mention:
    """Something the conversation referred to, e.g. "Eiffel Tower"."""

    text: str
    kind: EntityKind = EntityKind.UNKNOWN
    turn: int = 0


@dataclass
class Turn:
    """One user message and PEGASUS's reply."""

    user_text: str
    resolved_text: str
    reply: str
    kind: str
    sources: list["Source"] = field(default_factory=list)
    time: datetime = field(default_factory=datetime.now)


@dataclass
class Clarification:
    """A question PEGASUS asked the user, waiting for an answer.

    ``options`` are the choices offered (e.g. Wikipedia article titles) and
    ``question`` is the original question to re-run with the chosen option.
    """

    options: list[str]
    question: "ParsedQuestion"
    term: str


# Words that describe people / places, used to guess an entity's kind
# from a sentence like "Ada Lovelace was an English mathematician".
PERSON_WORDS = {
    "person", "man", "woman", "boy", "girl", "actor", "actress", "singer", "writer", "author",
    "poet", "novelist", "playwright", "scientist", "physicist", "chemist", "biologist",
    "mathematician", "engineer", "inventor", "entrepreneur", "businessman", "businesswoman",
    "business magnate", "investor", "politician", "president", "king", "queen", "emperor",
    "philosopher", "artist", "painter", "composer", "musician", "rapper", "athlete", "player",
    "footballer", "cricketer", "director", "producer", "explorer", "astronaut", "economist",
    "lawyer", "judge", "general", "soldier", "leader", "minister", "chancellor", "monarch",
    "prince", "princess", "pope", "saint", "programmer", "journalist", "historian", "comedian",
    "model", "designer", "architect", "doctor", "physician", "surgeon", "chef", "pharaoh",
    "industrialist", "magnate", "founder", "ceo", "statesman", "activist", "astronomer",
}
PLACE_WORDS = {
    "country", "city", "town", "village", "capital", "state", "province", "island",
    "continent", "mountain", "river", "lake", "ocean", "sea", "desert", "county", "nation",
    "republic", "kingdom", "peninsula", "valley", "district", "municipality", "metropolis",
    "archipelago", "territory", "volcano", "landmark", "park",
}
GROUP_WORDS = {
    "band", "group", "team", "people", "company", "corporation", "organization",
    "organisation", "party", "club", "family", "tribe", "duo", "trio",
}
_ROLE_RE = re.compile(r"\b(?:is|was|are|were)\s+(?:an?|the|one of the)\s+", re.IGNORECASE)
_ROLE_STOP = {"of", "who", "which", "that", "in", "from", "for", "with", "by", "on", "at"}


def guess_kind(sentence: str) -> EntityKind:
    """Guess what kind of thing a definition sentence describes.

    Looks at up to eight words after "is a/an/the" in the sentence:
    "Paris is the capital and largest city of France" -> PLACE,
    "Ada Lovelace was an English mathematician" -> PERSON.
    """
    match = _ROLE_RE.search(sentence)
    if not match:
        return EntityKind.UNKNOWN
    following = re.split(r"[,;:.()]", sentence[match.end():])[0].lower().split()
    window: list[str] = []
    for word in following[:8]:
        if word in _ROLE_STOP:
            break
        window.append(word)
    for i, word in enumerate(window):
        singular = word[:-1] if word.endswith("s") and word[:-1] in PERSON_WORDS | PLACE_WORDS | GROUP_WORDS else word
        pair = " ".join(window[i:i + 2])
        if singular in PERSON_WORDS or pair in PERSON_WORDS:
            return EntityKind.PERSON
        if singular in PLACE_WORDS:
            return EntityKind.PLACE
        if singular in GROUP_WORDS:
            return EntityKind.GROUP
    return EntityKind.THING


class Session:
    """Holds everything PEGASUS remembers during one run."""

    def __init__(self, history_limit: int = 50, auto_search: bool = False, creator_name: str = "") -> None:
        self.turns: deque[Turn] = deque(maxlen=history_limit)
        self.mentions: list[Mention] = []
        self.last_question: ParsedQuestion | None = None
        self.pending: Clarification | None = None
        self.memory = SessionMemory()          # facts the user told us (session only)
        # PEGASUS only searches when asked. auto_search=True restores "search every question".
        self.auto_search = auto_search
        self.offer: str | None = None          # a search PEGASUS offered, waiting for "yes"
        self.awaiting_query = False            # user said "search" without saying what
        self.self_topic: str | None = None     # last small-talk topic about PEGASUS ("self_creator")
        self.creator_name = creator_name       # who built PEGASUS (Config.creator_name)
        # Held-back sentences of the last answer, for "more". None = the last reply was not an
        # answer; [] = it was, but everything has been shown.
        self.more: list | None = None
        self.turn_count = 0

    # -- mentions ------------------------------------------------------------
    def add_mention(self, text: str, kind: EntityKind = EntityKind.UNKNOWN) -> None:
        """Record that ``text`` was talked about in the current turn."""
        text = text.strip()
        if not text:
            return
        # Move an existing mention to the end (most recent) and keep the more specific kind.
        for old in list(self.mentions):
            if old.text.lower() == text.lower():
                if kind == EntityKind.UNKNOWN:
                    kind = old.kind
                self.mentions.remove(old)
        self.mentions.append(Mention(text, kind, self.turn_count))
        self.mentions = self.mentions[-20:]

    def set_kind(self, text: str, kind: EntityKind) -> None:
        for mention in self.mentions:
            if mention.text.lower() == text.lower() and kind != EntityKind.UNKNOWN:
                mention.kind = kind

    def recent_mentions(self) -> list[Mention]:
        """Mentions, most recent first."""
        return list(reversed(self.mentions))

    # -- turns ---------------------------------------------------------------
    def add_turn(self, turn: Turn) -> None:
        self.turns.append(turn)
        self.turn_count += 1

    @property
    def last_sources(self) -> list["Source"]:
        for turn in reversed(self.turns):
            if turn.sources:
                return turn.sources
        return []

    @property
    def chat_mode(self) -> bool:
        """True while PEGASUS is only chatting (not searching every question)."""
        return not self.auto_search

    def reset(self) -> None:
        """Forget the whole conversation (the ``/reset`` command)."""
        self.__init__(self.turns.maxlen or 50, self.auto_search, self.creator_name)
