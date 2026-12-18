from pegasus.answer.composer import ResponseKind, compose_answer, find_conflict
import pytest
from pegasus.config import Config
from pegasus.nlp.question import parse_question
from pegasus.personality.persona import Persona
from pegasus.ranking.bm25 import BM25
from pegasus.ranking.scorer import build_candidates, extract_value, rank
from pegasus.nlp.question import AnswerType
from pegasus.search.base import Document

import random


def doc(url, title, *paragraphs, snippet=False):
    return Document(url=url, title=title, paragraphs=list(paragraphs), provider="web", is_snippet=snippet)


def test_bm25_prefers_rare_matching_terms():
    bm = BM25([["eiffel", "tower", "paris"], ["tower", "london"], ["cat", "dog"]])
    scores = bm.scores({"eiffel": 1.0, "tower": 1.0})
    assert scores[0] > scores[1] > scores[2] == 0


def test_build_candidates_filters_junk_short_and_duplicates():
    d = doc("https://a.com", "A", "Short one. Click here to subscribe to our newsletter today! "
            "This sentence is long enough to be kept as a candidate.",
            "This sentence is long enough to be kept as a candidate.")
    texts = [c.text for c in build_candidates([d], Config())]
    assert texts == ["This sentence is long enough to be kept as a candidate."]


def test_rank_picks_sentence_with_the_date_for_when_questions():
    q = parse_question("When was the Golden Gate Bridge opened?")
    d = doc("https://bridge.example.org", "Golden Gate Bridge",
            "The Golden Gate Bridge is a suspension bridge spanning the Golden Gate strait.",
            "The Golden Gate Bridge opened to traffic on May 27, 1937, after four years of construction.",
            "The bridge is painted in a colour called International Orange.")
    ranked = rank(q, [d], Config())
    assert "1937" in ranked[0].text
    assert ranked[0].value == "1937"


def test_rank_uses_related_terms():
    q = parse_question("How many moons does Mars have?")
    d = doc("https://space.example.org", "Mars",
            "Mars is the fourth planet from the Sun and is often called the Red Planet.",
            "Mars has two natural satellites, Phobos and Deimos.")
    assert rank(q, [d], Config())[0].text.startswith("Mars has two natural satellites")


def test_agreement_between_sites_boosts_a_value():
    q = parse_question("When did the Titanic sink?")
    docs = [doc("https://a.com", "Titanic", "The Titanic sank in the North Atlantic in 1912 after hitting an iceberg."),
            doc("https://b.org", "Titanic facts", "RMS Titanic sank on 15 April 1912 on her maiden voyage."),
            doc("https://c.net", "Ship myths", "Some claim the Titanic sank in 1915, which is not correct at all.")]
    ranked = rank(q, docs, Config())
    assert ranked[0].value == "1912"
    assert ranked[0].parts.get("agreement", 0) > 0


def test_extract_value_skips_subject_name():
    assert extract_value("Tesla was founded by Martin Eberhard in 2003.", AnswerType.PERSON, {"tesla"}) == \
        "Martin Eberhard"
    assert extract_value("The population is 68.4 million people.", AnswerType.NUMBER, set()) == "68.4 million"


def test_compose_says_unknown_below_threshold():
    q = parse_question("Who won the 2087 chess championship?")
    d = doc("https://a.com", "Cooking", "Bread is made from flour, water, yeast and a little salt.")
    response = compose_answer(q, rank(q, [d], Config()), Config(), Persona(random.Random(0)))
    assert response.kind == ResponseKind.UNKNOWN
    assert "flour" not in response.text            # never presents an unrelated sentence as an answer


def test_compose_numbers_sources_and_reports_conflicts():
    q = parse_question("When was the Brooklyn Bridge completed?")
    docs = [doc("https://one.org", "Brooklyn Bridge", "The Brooklyn Bridge was completed in 1883 in New York City."),
            doc("https://two.com", "Bridge facts", "The Brooklyn Bridge was completed in 1884 according to this page.")]
    ranked = rank(q, docs, Config())
    response = compose_answer(q, ranked, Config(), Persona(random.Random(0)))
    assert response.kind == ResponseKind.ANSWER
    assert [s.number for s in response.sources] == [1, 2]
    assert "don't fully agree" in response.text
    assert find_conflict(q, ranked, ranked[:1])


def test_no_conflict_when_one_sentence_mentions_both_values():
    q = parse_question("When was the Eiffel Tower built?")
    docs = [doc("https://one.org", "Eiffel Tower", "The Eiffel Tower was built from 1887 to 1889 in Paris."),
            doc("https://two.com", "Fair", "The Eiffel Tower was built for the World's Fair of 1889 in Paris.")]
    ranked = rank(q, docs, Config())
    assert find_conflict(q, ranked, ranked[:1]) == []


# --- quantities need the right kind of unit (Jim's "mass of the sun in kilograms?") ---
from pegasus.nlp.units import number_with_unit, split_unit, unit_family
from tests.fakes import make_bot
from pegasus.answer.composer import ResponseKind as RK


def test_unit_helpers():
    assert unit_family("kilograms") == "mass" and unit_family("km") == "length"
    assert split_unit("mass of the sun in kilograms") == ("mass of the sun", "mass", "kilograms")
    assert number_with_unit("The Moon has a mass of about 7.342×1022 kg.", "mass") == "7.342×1022 kg"
    assert number_with_unit("makes up about 99.86% of the mass", "mass") == ""
    assert number_with_unit("a population of about 68.4 million", "population") == "68.4 million"


def test_percentage_is_not_a_mass():
    # The Sun article only offers "99.86% of the mass"; the answer must come from "Solar mass".
    r = make_bot().handle("mass of the sun in kilograms?")
    assert "99.86%" not in r.text and r.text.startswith("The mass of the Sun is about 2×10^30 kg.")
    q = parse_question("mass of the sun in kilograms?")
    sun_only = doc("https://en.wikipedia.org/wiki/Sun", "Sun",
                   "The Sun is a G-type star that makes up about 99.86% of the mass of the Solar System.")
    response = compose_answer(q, rank(q, [sun_only], Config()), Config(), Persona(random.Random(0)))
    assert response.kind == RK.UNKNOWN and "kilograms" in response.text


def test_mass_with_kg_is_an_answer():
    r = make_bot().handle("what is the mass of the Moon in kg?")
    assert r.kind == RK.ANSWER and "7.342×10^22 kg" in r.text


def test_length_question_needs_a_length():
    r = make_bot().handle("how far is the Moon from Earth?")
    assert r.kind == RK.ANSWER and "384,400 km" in r.text


def test_numbers_written_differently_agree():
    from pegasus.ranking.scorer import same_value
    from pegasus.nlp.units import numeric_value, restore_exponents
    assert restore_exponents("M = 1.988 416 × 1030 kg") == "M = 1.988 416 × 10^30 kg"
    assert numeric_value("1.988 416 × 10^30 kg") == pytest.approx(1.988416e30)
    assert same_value("1.988 416 × 10^30 kg", "1.99 x 10^30 kg")
    assert not same_value("1883", "1884") and same_value("68.4 million", "68,400,000")


def test_no_false_conflict_for_rounded_figures():
    q = parse_question("what is the mass of the sun")
    docs = [doc("https://en.wikipedia.org/wiki/Solar_mass", "Solar mass",
                "The mass of the Sun is M = 1.988 416 × 1030 kg according to the IAU."),
            doc("https://ck12.org/sun", "Sun mass", "The mass of the sun is approximately 1.99 x 1030 kg.")]
    ranked = rank(q, docs, Config())
    response = compose_answer(q, ranked, Config(), Persona(random.Random(0)))
    assert "10^30" in response.text
    assert "don't fully agree" not in response.text


def test_extractor_keeps_superscript_exponents():
    from pegasus.search.extractor import extract_document
    html = "<html><body><p>The Sun has a mass of 1.989 × 10<sup>30</sup> kg, which is very large indeed.</p></body></html>"
    assert "10^30" in extract_document(html, "https://x.org").paragraphs[0]
