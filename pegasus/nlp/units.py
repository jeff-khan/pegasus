"""Units of measurement: which unit a question asks for, and whether a sentence has one.

"Mass of the Sun in kilograms?" asks for a *mass*. A sentence such as "the Sun makes up 99.86%
of the mass of the Solar System" contains a number, but a percentage is not a mass, so it does
not answer the question. This module groups units into *families* (mass, length, area...) so the
ranking can insist on a number with a unit from the right family.
"""

from __future__ import annotations

import re

# family -> regular expression matching its unit words (after a number)
UNIT_PATTERNS: dict[str, str] = {
    "mass": r"kg|kilo(?:gram|gramme)s?|grams?|g|tonnes?|tons?|pounds?|lbs?|solar mass(?:es)?|"
            r"earth mass(?:es)?|ounces?|oz",
    "length": r"km|kilomet(?:re|er)s?|met(?:re|er)s?|m|cm|centimet(?:re|er)s?|mm|millimet(?:re|er)s?|ft|feet|"
              r"foot|miles?|mi|inch(?:es)?|yards?|yd|light[- ]years?|ly|au|astronomical units?|nautical miles?",
    "area": r"km2|km²|m2|m²|sq\.? ?(?:km|mi|m|ft)|square (?:kilomet(?:re|er)s?|met(?:re|er)s?|miles?|feet)|"
            r"hectares?|ha|acres?",
    "temperature": r"°\s?[CFK]|degrees?(?: (?:celsius|fahrenheit|centigrade))?|celsius|fahrenheit|kelvin|K",
    "speed": r"km/h|kph|mph|m/s|km/s|miles per hour|kilomet(?:re|er)s per (?:hour|second)|"
             r"met(?:re|er)s per second|knots?",
    "time": r"years?|days?|hours?|minutes?|seconds?|weeks?|months?|centuries|decades?",
    "population": r"people|inhabitants|residents|citizens|persons|individuals",
    "money": r"dollars?|usd|euros?|eur|pounds? sterling|gbp|rupees?|yen|taka|bdt",
    "volume": r"litres?|liters?|l|ml|gallons?|cubic (?:met(?:re|er)s?|kilomet(?:re|er)s?)|m3|m³|km3|km³",
    "energy": r"joules?|j|kj|calories?|kcal|kwh|watts?|w|kw|mw|gw|electronvolts?|ev",
}
_FAMILY_RX = {family: re.compile(rf"^(?:{pattern})$", re.IGNORECASE) for family, pattern in UNIT_PATTERNS.items()}

# The attribute or adjective in a question -> the family of the answer's unit.
ATTRIBUTE_FAMILIES: dict[str, str] = {
    "mass": "mass", "weight": "mass", "heavy": "mass", "weigh": "mass",
    "height": "length", "tall": "length", "high": "length", "length": "length", "long": "length",
    "distance": "length", "far": "length", "diameter": "length", "radius": "length", "depth": "length",
    "deep": "length", "wide": "length", "width": "length", "elevation": "length", "circumference": "length",
    "area": "area", "temperature": "temperature", "hot": "temperature", "cold": "temperature",
    "speed": "speed", "fast": "speed", "population": "population", "volume": "volume",
    "price": "money", "cost": "money", "gdp": "money", "salary": "money", "worth": "money",
    "net worth": "money", "energy": "energy", "power": "energy", "lifespan": "time",
}

# A number: "1,234", "3.5", "1.989 × 10^30", "1.989×1030" (Wikipedia plain text loses superscripts),
# optionally with "million"/"billion" or a currency sign in front.
# Decimals may be grouped with spaces, as in "1.988 416" (common in scientific writing).
NUMBER = (r"(?:[$€£]\s?)?\d[\d,]*(?:\.\d+(?: \d{3})*)?(?:\s?(?:×|x|\*|·)\s?10\s?\^?\s?[-−⁻]?[\d⁰¹²³⁴⁵⁶⁷⁸⁹]{1,3})?"
          r"(?:\s?(?:million|billion|trillion|thousand))?")


def unit_family(word: str) -> str | None:
    """"kilograms" -> "mass"; "km" -> "length"; unknown -> None."""
    word = word.strip().lower()
    for family, rx in _FAMILY_RX.items():
        if rx.match(word):
            return family
    return None


_QUESTION_UNIT = re.compile(r"\s+(?:in|into|using|as)\s+(?:the\s+)?(?P<unit>[a-z°²³/ ]{1,25}?)\s*$", re.IGNORECASE)


def split_unit(text: str) -> tuple[str, str | None, str]:
    """Remove "in kilograms" from the end of a question.

    Returns (text without the unit phrase, unit family or None, unit word).
    """
    m = _QUESTION_UNIT.search(text)
    if m:
        family = unit_family(m.group("unit"))
        if family:
            return text[:m.start()].rstrip(), family, m.group("unit").strip()
    return text, None, ""


def number_with_unit(sentence: str, family: str) -> str:
    """The first "<number> <unit>" in ``sentence`` whose unit is in ``family`` ("" if none)."""
    rx = re.compile(rf"(?<![\w.]){NUMBER}\s?(?:\(\s?)?(?:{UNIT_PATTERNS[family]})(?![\w/])", re.IGNORECASE)
    m = rx.search(sentence)
    if m:
        return m.group(0).strip()
    # Populations and money are often written without a unit word: "about 68.4 million".
    if family in ("population", "money"):
        bare = re.search(r"(?:[$€£]\s?)?\d[\d,]*(?:\.\d+)?\s?(?:million|billion|trillion)|\d{1,3}(?:,\d{3})+", sentence)
        if family == "money":
            bare = re.search(r"[$€£]\s?\d[\d,]*(?:\.\d+)?(?:\s?(?:million|billion|trillion))?", sentence) or bare
        if bare:
            return bare.group(0).strip()
    return ""


_RATE_AFTER = re.compile(r"\s*(?:per|a|an|each|every)\s+(?:second|minute|hour|day|week|month|year)s?\b",
                         re.IGNORECASE)
_WORD_RE = re.compile(r"[\w'’]+(?:[-–—][\w]+)*")


def number_near_word(sentence: str, family: str, anchors: set[str], after: int = 10, before: int = 5) -> str:
    """The first "<number> <unit>" of ``family`` that sits close to one of the ``anchors``.

    "The mass of the Sun is 1.989 × 10^30 kg" -> "1.989 × 10^30 kg" (the value comes a few words
    after "mass"). In "...the mass–energy conversion rate of 4.26 billion kg/s (which requires
    600 billion kg of hydrogen)" the figure is far from the word "mass" ("mass–energy" is a
    different word), so it is *not* the Sun's mass and "" is returned.

    ``after`` is how many words the value may come after the anchor word; ``before`` how many
    words it may come before it ("7.3 × 10^22 kg in mass").
    """
    rx = re.compile(rf"(?<![\w.]){NUMBER}\s?(?:\(\s?)?(?:{UNIT_PATTERNS[family]})(?![\w/])", re.IGNORECASE)
    words = [(m.start(), m.group(0).lower()) for m in _WORD_RE.finditer(sentence)]
    anchor_positions = [i for i, (_, w) in enumerate(words) if w in anchors]
    if not anchor_positions:
        return ""
    for m in rx.finditer(sentence):
        if _RATE_AFTER.match(sentence, m.end()):
            continue                            # "4 million tonnes per second" is a rate
        first = sum(1 for start, _ in words if start < m.start())   # index of the value's first word
        last = sum(1 for start, _ in words if start < m.end())      # index just past the value
        for a in anchor_positions:
            if 0 < first - a <= after:          # "mass of about 7.3 × 10^22 kg"
                return m.group(0).strip()
            if 0 <= a - last <= before:         # "330 metres (1,083 ft) tall"
                return m.group(0).strip()
    return ""


_SUPERSCRIPTS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")
_MULTIPLIERS = {"thousand": 1e3, "million": 1e6, "billion": 1e9, "trillion": 1e12}


def restore_exponents(text: str) -> str:
    """Put back powers of ten lost in plain text: "1.99 × 1030 kg" -> "1.99 × 10^30 kg"."""
    return re.sub(r"([×·]|\bx)(\s?)10\s?([1-9]\d?)\b", r"\1\g<2>10^\3", text)


def numeric_value(text: str) -> float | None:
    """Turn "1.988 416 × 10^30 kg" or "68.4 million" into a float (None if no number)."""
    text = text.translate(_SUPERSCRIPTS)
    m = re.search(r"\d[\d,]*(?:\.\d+(?: \d{3})*)?", text)
    if not m:
        return None
    try:
        value = float(m.group(0).replace(",", "").replace(" ", ""))
    except ValueError:
        return None
    rest = text[m.end():]
    exp = re.match(r"\s?(?:×|x|\*|·)\s?10\s?\^?\s?([-−]?\d{1,3})", rest)
    if exp:
        value *= 10 ** int(exp.group(1).replace("−", "-"))
    word = re.match(r"\s?(thousand|million|billion|trillion)", rest[exp.end() if exp else 0:], re.IGNORECASE)
    if word:
        value *= _MULTIPLIERS[word.group(1).lower()]
    return value
