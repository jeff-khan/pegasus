"""Basic text tools written from scratch: cleaning, tokens, sentences, stems.

PEGASUS does not use NLTK or spaCy, because their tokenizers and taggers rely
on trained statistical models. Everything here is plain rules and regular
expressions, so every decision can be read and changed.
"""

from __future__ import annotations

import re
import unicodedata

# ---------------------------------------------------------------------------
# Normalising
# ---------------------------------------------------------------------------

_QUOTE_MAP = str.maketrans({
    "\u2018": "'", "\u2019": "'", "\u201b": "'", "\u2032": "'",
    "\u201c": '"', "\u201d": '"', "\u201f": '"', "\u2033": '"',
    "\u2013": "-", "\u2014": "-", "\u2212": "-",
    "\u00a0": " ", "\u2009": " ", "\u200b": "",
})
_SPACES = re.compile(r"\s+")


def normalize(text: str) -> str:
    """Return ``text`` with unified quotes/dashes and single spaces.

    NFKC normalisation turns look-alike characters (for example the
    ligature "ﬁ") into their plain forms.
    """
    text = unicodedata.normalize("NFKC", text or "")
    text = text.translate(_QUOTE_MAP)
    return _SPACES.sub(" ", text).strip()


# ---------------------------------------------------------------------------
# Chat slang
# ---------------------------------------------------------------------------

# Common chat abbreviations -> standard English. Only *lower-case* tokens are replaced, so
# names and acronyms written in capitals ("R", "U.S.") are left alone.
SLANG: dict[str, str] = {
    "u": "you", "r": "are", "ur": "your", "urs": "yours", "ya": "you", "yu": "you",
    "gd": "good", "gud": "good", "gr8": "great", "boi": "boy", "noice": "nice", "luv": "love",
    "pls": "please", "plz": "please", "thx": "thanks", "thnx": "thanks", "tq": "thank you",
    "wat": "what", "wut": "what", "wht": "what", "y": "why", "cuz": "because", "coz": "because",
    "bc": "because", "abt": "about", "smth": "something", "sth": "something", "ppl": "people",
    "rn": "right now", "tbh": "to be honest", "ngl": "not going to lie", "hru": "how are you",
    "wdym": "what do you mean", "wbu": "what about you", "hbu": "how about you", "sup": "what's up",
    "wassup": "what's up", "whatsup": "what's up", "lemme": "let me", "gimme": "give me",
    "dunno": "don't know", "kinda": "kind of", "sorta": "sort of", "bday": "birthday",
    "im": "i'm", "ive": "i've", "dont": "don't", "cant": "can't", "wont": "won't", "doesnt": "doesn't",
    "isnt": "isn't", "didnt": "didn't", "whats": "what's", "thats": "that's", "youre": "you're",
}
_SLANG_TOKEN = re.compile(r"\b[a-z0-9]+\b")


def expand_slang(text: str) -> str:
    """"u r gd boi" -> "you are good boy". Capitalised words are never changed."""
    return _SLANG_TOKEN.sub(lambda m: SLANG.get(m.group(0), m.group(0)), text)


# ---------------------------------------------------------------------------
# Tokens
# ---------------------------------------------------------------------------

# A token is a run of letters/digits, optionally with an inner apostrophe
# ("don't", "France's") or a decimal part ("3.14"), or a hyphenated word.
_TOKEN = re.compile(r"[A-Za-z0-9]+(?:[.,][0-9]+)*(?:['\-][A-Za-z0-9]+)*")


def tokenize(text: str) -> list[str]:
    """Split text into lowercase word tokens."""
    return [t.lower() for t in _TOKEN.findall(normalize(text))]


def words(text: str) -> list[str]:
    """Split text into word tokens, keeping their original capitalisation."""
    return _TOKEN.findall(normalize(text))


STOPWORDS: frozenset[str] = frozenset("""
a about above after again against all am an and any are aren't as at be
because been before being below between both but by can can't cannot could
couldn't did didn't do does doesn't doing don't down during each few for from
further had hadn't has hasn't have haven't having he he'd he'll he's her here
here's hers herself him himself his how how's i i'd i'll i'm i've if in into
is isn't it it's its itself let's me more most mustn't my myself no nor not of
off on once only or other ought our ours ourselves out over own same shan't
she she'd she'll she's should shouldn't so some such than that that's the
their theirs them themselves then there there's these they they'd they'll
they're they've this those through to too under until up very was wasn't we
we'd we'll we're we've were weren't what what's when when's where where's
which while who who's whom why why's with won't would wouldn't you you'd
you'll you're you've your yours yourself yourselves also just tell please
know want like get give show find say said does many much
""".split())


def stem(word: str) -> str:
    """Reduce a word to a rough stem with a few suffix rules.

    This is a deliberately small, predictable stemmer (a simplified idea of
    the Porter stemmer). It only needs to make "planets"/"planet" and
    "founded"/"founding"/"found" look alike often enough to help matching.
    """
    w = word.lower()
    if len(w) <= 3 or not w.isalpha():
        return w
    if w.endswith("'s"):
        w = w[:-2]
    for suffix, replacement in (
        ("ational", "ate"), ("ization", "ize"), ("iveness", "ive"),
        ("fulness", "ful"), ("ousness", "ous"), ("sses", "ss"),
        ("ies", "y"), ("ied", "y"), ("ing", ""), ("edly", ""), ("ed", ""),
        ("ly", ""), ("ment", ""), ("ness", ""), ("s", ""),
    ):
        if w.endswith(suffix) and len(w) - len(suffix) >= 3:
            if suffix == "s" and (w.endswith("ss") or w.endswith("us") or w.endswith("is")):
                return w
            w = w[: len(w) - len(suffix)] + replacement
            break
    # "stopped" -> "stopp" -> "stop"
    if len(w) > 3 and w[-1] == w[-2] and w[-1] not in "lsz":
        w = w[:-1]
    return w


def content_terms(text: str) -> list[str]:
    """Tokens with stopwords removed, then stemmed. Used for matching."""
    return [stem(t) for t in tokenize(text) if t not in STOPWORDS]


# ---------------------------------------------------------------------------
# Sentences
# ---------------------------------------------------------------------------

# Words that end with a full stop but do not end a sentence.
ABBREVIATIONS: frozenset[str] = frozenset("""
mr mrs ms dr prof sr jr st mt ft no vs etc inc ltd co corp jan feb mar apr
jun jul aug sep sept oct nov dec e.g i.e approx dept est fig gen gov lt col
sgt capt rev u.s u.k u.n a.d b.c c ca cf al vol pp ed eds univ
""".split())

_BOUNDARY = re.compile(r"[.!?]+[\"')\]]*\s+")


def split_sentences(text: str) -> list[str]:
    """Split a paragraph into sentences.

    Rule: a sentence ends at ``.``, ``!`` or ``?`` followed by whitespace,
    unless the word before the full stop is a known abbreviation ("Dr."),
    a single initial ("J."), or the next text starts with a lowercase letter.
    """
    text = normalize(text)
    if not text:
        return []
    sentences: list[str] = []
    start = 0
    for match in _BOUNDARY.finditer(text):
        end = match.end()
        chunk = text[start:match.start() + 1]
        following = text[end:end + 1]
        last_word = chunk.split()[-1].rstrip(".!?\"')]").lower() if chunk.split() else ""
        punct = match.group(0).strip()[0]
        if punct == ".":
            if last_word in ABBREVIATIONS or (len(last_word) == 1 and last_word.isalpha()):
                continue
            if following and following.islower():
                continue
        sentence = text[start:end].strip()
        if sentence:
            sentences.append(sentence)
        start = end
    tail = text[start:].strip()
    if tail:
        sentences.append(tail)
    return sentences


def capitalize_first(text: str) -> str:
    """Upper-case the first character only (``str.capitalize`` lowers the rest)."""
    return text[:1].upper() + text[1:] if text else text
