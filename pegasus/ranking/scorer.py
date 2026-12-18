"""Rank candidate answer sentences from all documents.

Every sentence from every source becomes a *candidate*. Each candidate gets
a score between roughly 0 and 1.3, built from several signals:

=================  ======  ===================================================
Signal             Weight  Meaning
=================  ======  ===================================================
keyword match      0.40    BM25 score against the question (normalised)
subject coverage   0.25    how many of the subject's words are present
answer type        0.20    does it contain what was asked for (a date for
                           "when", a number for "how many", a name for "who")
predicate          0.07    does it mention the verb/attribute ("built")
position           0.08    sentences near the top of a page score higher
source trust       +0.15   small bonus for reliable sites (see config)
agreement          +0.15   bonus when several sites give the same value
=================  ======  ===================================================

The weights are hand-tuned and documented here so they can be changed.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

from pegasus.config import Config
from pegasus.nlp.question import AnswerType, ParsedQuestion
from pegasus.nlp.text import content_terms, split_sentences, stem
from pegasus.nlp.units import ATTRIBUTE_FAMILIES, number_near_word, number_with_unit, numeric_value, restore_exponents
from pegasus.ranking.bm25 import BM25
from pegasus.search.base import Document

WEIGHTS = {"bm25": 0.38, "coverage": 0.25, "type": 0.17, "predicate": 0.12, "position": 0.08}
# For questions that want one specific value (a date, number, person or place),
# containing that kind of value matters more than sharing many words.
VALUE_WEIGHTS = {"bm25": 0.30, "coverage": 0.22, "type": 0.28, "predicate": 0.12, "position": 0.08}

# Query expansion: related words a source may use instead of the user's word.
# ("How many moons does Mars have?" -> a page says "two natural satellites".)
RELATED_TERMS: dict[str, tuple[str, ...]] = {
    "moon": ("satellite", "lunar"), "moons": ("satellites",), "sun": ("solar",), "tall": ("height", "metres", "feet"),
    "high": ("height", "elevation"), "old": ("age", "born"), "far": ("distance",),
    "big": ("size", "area"), "large": ("size", "area"), "long": ("length",), "heavy": ("weight", "mass"), "weigh": ("weight", "mass"),
    "founded": ("established", "incorporated", "founder"), "wrote": ("author", "written"),
    "invented": ("inventor", "invention"), "died": ("death",), "born": ("birth",),
    "population": ("inhabitants", "people", "residents"), "capital": ("seat",),
    "discovered": ("discovery",), "built": ("constructed", "construction", "completed"),
    "deep": ("depth",), "hot": ("temperature",), "cold": ("temperature",), "fast": ("speed",),
}

QUESTION_WORD_STEMS = {stem(w) for w in (
    "who", "what", "when", "where", "why", "how", "which", "whose", "whom", "many", "much",
    "old", "tell", "about", "explain", "describe", "define", "definition", "meaning", "mean",
)}

# Verbs too general to show whether a sentence is on topic ("how does X *work*").
GENERIC_STEMS = {stem(w) for w in (
    "work", "works", "happen", "mean", "called", "use", "used", "make", "do", "get", "go", "come",
    "have", "take", "look", "thing", "things", "really", "exactly",
)}

MONTHS = ("january|february|march|april|may|june|july|august|september|october|november|"
          "december|jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec")
YEAR_RE = re.compile(r"\b(1[0-9]{3}|20[0-9]{2})\b(?:\s*(?:BC|BCE|AD|CE))?")
FULL_DATE_RE = re.compile(rf"\b(?:\d{{1,2}}\s+(?:{MONTHS})\.?\s+\d{{3,4}}|(?:{MONTHS})\.?\s+\d{{1,2}},?\s+\d{{3,4}})\b",
                          re.IGNORECASE)
NUMBER_RE = re.compile(r"\b\d[\d,]*(?:\.\d+)?\b(?:\s*(?:%|percent|million|billion|trillion|thousand|"
                       r"km|kilometres|kilometers|miles|mi|m|metres|meters|feet|ft|kg|tonnes|tons|"
                       r"years|year|degrees|°[CF]?|people|inhabitants|residents))?", re.IGNORECASE)
NUMBER_WORDS_RE = re.compile(r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
                             r"dozen|hundred|thousand|million|billion)\b", re.IGNORECASE)
NAME_RE = re.compile(r"\b([A-Z][a-z]+(?:\s+(?:[A-Z]\.\s*)?(?:de |van |von |da )?[A-Z][a-z]+)+)\b")
CAPITALISED_RE = re.compile(r"\b([A-Z][a-zA-Z\-]+(?:\s+(?:of\s+)?[A-Z][a-zA-Z\-]+)*)\b")
SKIP_FIRST_WORDS = {"The", "In", "It", "He", "She", "They", "This", "On", "At", "A", "An", "Its",
                    "His", "Her", "Their", "As", "After", "Before", "During", "However", "Since"}
DEFINITION_VERBS = re.compile(r"\b(?:is|are|was|were|refers to|means|describes|denotes)\b", re.IGNORECASE)
REASON_RE = re.compile(r"\b(?:because|due to|caused by|as a result|the reason|result of|since|"
                       r"leads to|so that|which is why|owing to|explained by)\b", re.IGNORECASE)
METHOD_RE = re.compile(r"\b(?:by|through|process|uses?|using|steps?|first|then|converts?|involves?|"
                       r"works by|in order to)\b", re.IGNORECASE)
PLACE_RE = re.compile(r"\b(?:in|at|located|situated|capital|city|near|on the|north|south|east|west)\b",
                      re.IGNORECASE)
JUNK_RE = re.compile(r"(?:click here|subscribe|cookie|sign up|log in|advertisement|all rights reserved|"
                     r"©|javascript|your browser|read more|share this|terms of use|privacy policy)",
                     re.IGNORECASE)


@dataclass
class Candidate:
    """A sentence that might answer the question, plus where it came from."""

    text: str
    document: Document
    paragraph_index: int
    sentence_index: int
    terms: list[str] = field(default_factory=list)
    score: float = 0.0
    parts: dict[str, float] = field(default_factory=dict)
    value: str = ""        # key answer value (a year, number, name...) if one was found

    @property
    def url(self) -> str:
        return self.document.url


# ---------------------------------------------------------------------------
# Answer-value extraction (also used for conflict detection)
# ---------------------------------------------------------------------------

def extract_value(sentence: str, answer_type: AnswerType, exclude_terms: set[str],
                  unit_family: str | None = None) -> str:
    """Pull out the key value a sentence offers for the answer type, if any."""
    if answer_type == AnswerType.NUMBER and unit_family:
        return number_with_unit(sentence, unit_family)
    if answer_type == AnswerType.DATE:
        full = FULL_DATE_RE.search(sentence)
        if full:
            year = YEAR_RE.search(full.group(0))
            return year.group(1) if year else full.group(0)
        year = YEAR_RE.search(sentence)
        return year.group(1) if year else ""
    if answer_type == AnswerType.NUMBER:
        for match in NUMBER_RE.finditer(sentence):
            token = match.group(0).strip()
            if YEAR_RE.fullmatch(token) and len(token) == 4:
                continue  # a bare year is rarely the number asked for
            return token
        return ""
    if answer_type in (AnswerType.PERSON, AnswerType.PLACE):
        pattern = NAME_RE if answer_type == AnswerType.PERSON else CAPITALISED_RE
        for match in pattern.finditer(sentence):
            name = match.group(1)
            if name.split()[0] in SKIP_FIRST_WORDS:
                continue
            name_terms = set(content_terms(name))
            if not name_terms or name_terms & exclude_terms:
                continue            # that is the subject itself, not the answer
            return name
        return ""
    return ""


# Words that, next to a figure, show which quantity the figure is. Only for families where the
# unit alone is ambiguous (a sentence can hold many masses or lengths).
NEAR_FAMILIES = {"mass", "length", "area", "temperature", "speed", "volume", "energy"}
ANCHOR_WORDS: dict[str, tuple[str, ...]] = {
    "mass": ("mass", "masses", "weight", "weighs", "weigh", "weighing", "heavy"),
    "weight": ("mass", "weight", "weighs", "weigh", "weighing"),
    "heavy": ("mass", "weight", "weighs", "weigh", "weighing", "heavy"),
    "weigh": ("mass", "weight", "weighs", "weigh", "weighing"),
    "tall": ("tall", "height", "high", "stands", "rises"),
    "height": ("tall", "height", "high", "stands", "rises"),
    "high": ("tall", "height", "high", "elevation", "altitude", "stands", "rises"),
    "far": ("far", "distance", "away", "distant"),
    "distance": ("far", "distance", "away", "distant"),
    "long": ("long", "length"), "length": ("long", "length"),
    "deep": ("deep", "depth"), "depth": ("deep", "depth"),
    "wide": ("wide", "width", "across"), "width": ("wide", "width", "across"),
    "hot": ("hot", "temperature"), "cold": ("cold", "temperature"),
    "fast": ("fast", "speed", "speeds", "velocity"), "speed": ("fast", "speed", "speeds", "velocity"),
}


def title_terms_of(c: "Candidate") -> set[str]:
    """Content terms of the candidate's page title, e.g. {"solar", "mass"}."""
    return set(content_terms(c.document.title))


def value_anchors(q: ParsedQuestion) -> set[str]:
    """Words a figure must sit near to answer a quantity question (empty set = no check)."""
    if q.unit_family not in NEAR_FAMILIES:
        return set()
    anchors: set[str] = set()
    for word in f"{q.attribute} {q.predicate}".lower().split():
        if word in ANCHOR_WORDS or word in ATTRIBUTE_FAMILIES:
            anchors.add(word)
            anchors.update(ANCHOR_WORDS.get(word, ()))
    return anchors


def _type_score(c: Candidate, q: ParsedQuestion, subject_terms: set[str]) -> float:
    text = c.text
    t = q.answer_type
    if t == AnswerType.DATE:
        if FULL_DATE_RE.search(text):
            return 1.0
        return 0.85 if YEAR_RE.search(text) else 0.0
    if t == AnswerType.NUMBER and q.unit_family:
        # The question asks for a quantity of a certain kind (a mass, a length...): only a number
        # with a matching unit answers it. "99.86% of the mass" is not a mass.
        if number_with_unit(text, q.unit_family):
            anchors = value_anchors(q)
            if not anchors or number_near_word(text, q.unit_family, anchors):
                return 1.0
            # A figure of the right kind, but far from the word asked about: in "the mass–energy
            # conversion rate of 4.26 billion kg/s (which requires 600 billion kg of hydrogen)"
            # the 600 billion kg is not the Sun's mass.
            return 0.4
        return 0.15 if NUMBER_RE.search(re.sub(YEAR_RE, "", text)) else 0.0
    if t == AnswerType.NUMBER:
        if q.predicate == "old" and re.search(r"\b(?:born|aged?|years old)\b", text, re.IGNORECASE):
            return 1.0
        if NUMBER_RE.search(re.sub(YEAR_RE, "", text)):
            return 1.0
        return 0.5 if NUMBER_WORDS_RE.search(text) else 0.0
    if t == AnswerType.PERSON:
        return 1.0 if extract_value(text, t, subject_terms) else 0.1
    if t == AnswerType.PLACE:
        has_place_word = bool(PLACE_RE.search(text))
        has_name = bool(extract_value(text, t, subject_terms))
        return 0.5 * has_place_word + 0.5 * has_name
    if t == AnswerType.DEFINITION:
        first_words = " ".join(text.split()[:14])
        starts_with_subject = bool(set(content_terms(" ".join(text.split()[:6]))) & subject_terms)
        score = 0.0
        if DEFINITION_VERBS.search(first_words):
            score += 0.5
        if starts_with_subject:
            score += 0.5
        return score
    if t == AnswerType.REASON:
        return 1.0 if REASON_RE.search(text) else 0.2
    if t == AnswerType.METHOD:
        return 0.8 if METHOD_RE.search(text) else 0.3
    return 0.5


def _clean_sentence(sentence: str) -> str:
    sentence = sentence.strip().strip("…").strip()
    sentence = re.sub(r"^\.{3}\s*|\s*\.{3}$", "", sentence)
    sentence = re.sub(r"^[A-Z][a-z]{2} \d{1,2}, \d{4}\s*[-–—·]\s*", "", sentence)  # "Mar 3, 2020 - " snippet dates
    sentence = restore_exponents(sentence)
    return sentence.strip()


def build_candidates(documents: list[Document], config: Config) -> list[Candidate]:
    """Split every document into sentences and keep the usable ones."""
    candidates: list[Candidate] = []
    seen: set[str] = set()
    for doc in documents:
        for p_index, paragraph in enumerate(doc.paragraphs[:80]):
            for s_index, sentence in enumerate(split_sentences(paragraph)):
                sentence = _clean_sentence(sentence)
                key = sentence.lower()
                if (len(sentence) < config.min_sentence_chars or len(sentence) > config.max_sentence_chars
                        or key in seen or JUNK_RE.search(sentence)):
                    continue
                seen.add(key)
                candidates.append(Candidate(sentence, doc, p_index, s_index, content_terms(sentence)))
    return candidates


def _trust(doc: Document, config: Config) -> float:
    domain = doc.domain
    for known, bonus in config.trusted_domains.items():
        if domain == known or domain.endswith("." + known):
            return bonus
    for suffix, bonus in config.trusted_suffixes.items():
        if domain.endswith(suffix):
            return bonus
    return 0.0


def rank(question: ParsedQuestion, documents: list[Document], config: Config) -> list[Candidate]:
    """Return candidates sorted best-first, with ``score`` and ``parts`` filled in."""
    candidates = build_candidates(documents, config)
    if not candidates:
        return []

    subject_terms = {t for t in content_terms(question.entity or question.subject)} - QUESTION_WORD_STEMS
    if not subject_terms:
        subject_terms = {t for t in content_terms(question.subject)} - QUESTION_WORD_STEMS
    predicate_terms = set(content_terms(f"{question.predicate} {question.attribute}")) - QUESTION_WORD_STEMS
    query: dict[str, float] = {}
    for term in content_terms(question.text):
        if term in QUESTION_WORD_STEMS:
            continue
        weight = 1.0
        if term in subject_terms:
            weight = 1.5
        elif term in predicate_terms:
            weight = 1.3
        query[term] = max(query.get(term, 0.0), weight)
    for word in set(question.text.lower().split()) | {question.predicate.lower()}:
        for related in RELATED_TERMS.get(word.strip("?.,!"), ()):
            term = stem(related)
            query.setdefault(term, 0.8)
            if word in (question.predicate.lower(), question.attribute.lower()):
                predicate_terms.add(term)
    related_stems: dict[str, set[str]] = {}
    for word, others in RELATED_TERMS.items():
        related_stems.setdefault(stem(word), set()).update(stem(o) for o in others)
    key_terms = [t for t in dict.fromkeys(content_terms(question.text))
                 if t not in QUESTION_WORD_STEMS and t not in GENERIC_STEMS]
    required = max(1, math.ceil(0.75 * len(key_terms))) if key_terms else 0
    weights = VALUE_WEIGHTS if question.answer_type in (
        AnswerType.DATE, AnswerType.NUMBER, AnswerType.PERSON, AnswerType.PLACE) else WEIGHTS

    anchors = value_anchors(question) if question.answer_type == AnswerType.NUMBER else set()
    bm25 = BM25([c.terms for c in candidates])
    raw = bm25.scores(query)
    top = max(raw) or 1.0

    for c, bm in zip(candidates, raw):
        terms = set(c.terms)
        # A subject word counts if it or a related form appears ("Sun" / "solar").
        present = terms | title_terms_of(c)
        covered = sum(1 for t in subject_terms if t in present or related_stems.get(t, set()) & present)
        coverage = covered / len(subject_terms) if subject_terms else 0.0
        # Sentences in an article *about* the subject often say "It" instead of the name.
        title_terms = set(content_terms(c.document.title))
        if subject_terms and subject_terms <= title_terms:
            coverage = max(coverage, 0.7)
        predicate = 1.0 if predicate_terms and terms & predicate_terms else 0.0
        position = 1.0 / (1.0 + 0.25 * c.paragraph_index + 0.1 * c.sentence_index)
        parts = {
            "bm25": bm / top,
            "coverage": coverage,
            "type": _type_score(c, question, subject_terms),
            "predicate": predicate,
            "position": position,
        }
        score = sum(weights[k] * v for k, v in parts.items())
        parts["trust"] = _trust(c.document, config)
        score += parts["trust"]
        if c.text.endswith("?"):
            score *= 0.3                      # a question is not an answer
        if question.unit_family and question.answer_type == AnswerType.NUMBER and parts["type"] < 1.0:
            score *= 0.45                     # no number with the right kind of unit: not an answer
        elif predicate_terms and not predicate and question.answer_type in (AnswerType.DATE, AnswerType.NUMBER):
            score *= 0.6                      # "how far": a sentence with no distance word is off target
        if c.document.is_snippet:
            score *= 0.85                     # snippets are often cut off
        if not query or bm == 0:
            score *= 0.5                      # shares no words with the question
        # Relevance gate: most of the question's key words (or related words) must appear in
        # the sentence or its page title. Stops on-trend but off-topic sentences winning.
        if key_terms:
            available = terms | title_terms
            matched = sum(1 for t in key_terms if t in available or related_stems.get(t, set()) & available)
            parts["relevance"] = matched / len(key_terms)
            if matched < required:
                score *= 0.35
        c.parts = parts
        c.score = score
        c.value = extract_value(c.text, question.answer_type, subject_terms, question.unit_family)
        if anchors and c.value:
            c.value = number_near_word(c.text, question.unit_family, anchors) or c.value

    _add_agreement(candidates, question)
    candidates.sort(key=lambda c: c.score, reverse=True)
    return candidates


def normalise_value(value: str) -> str:
    return re.sub(r"[\s,]+", "", value.lower())


def same_value(a: str, b: str) -> bool:
    """True if two extracted values agree: numbers within 2% of each other, otherwise same text.

    "1.988 416 × 10^30 kg" and "1.99 x 10^30 kg" are the same mass, written differently.
    """
    x, y = numeric_value(a), numeric_value(b)
    if x is not None and y is not None and re.search(r"\d", a) and re.search(r"\d", b):
        if x == y:
            return True
        # Rounded measurements ("1.99 × 10^30" vs "1.988 416 × 10^30") may differ slightly, but
        # whole numbers such as years or counts must match exactly.
        approximate = re.compile(r"\.\d|[×·]|\bx\s?10|million|billion|trillion|thousand", re.IGNORECASE)
        if (approximate.search(a) or approximate.search(b)) or min(abs(x), abs(y)) >= 100_000:
            return abs(x - y) / max(abs(x), abs(y)) <= 0.02
        return False
    return normalise_value(a) == normalise_value(b)


def _add_agreement(candidates: list[Candidate], question: ParsedQuestion) -> None:
    """Boost values (years, numbers, names) that several different sites agree on."""
    if question.answer_type not in (AnswerType.DATE, AnswerType.NUMBER, AnswerType.PERSON, AnswerType.PLACE):
        return
    best = sorted(candidates, key=lambda c: c.score, reverse=True)[:25]
    for c in best:
        if c.value:
            sites = len({o.document.domain for o in best if o.value and same_value(o.value, c.value)})
            bonus = min(0.15, 0.05 * (sites - 1))
            c.parts["agreement"] = bonus
            c.score += bonus
