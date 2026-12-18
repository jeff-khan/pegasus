"""Short, direct answers: the figure first, details only on "more".

Covers Jim's report (Dec 2026): "whats the mass of the sun" was answered with a long sentence
about fusion ("...600 billion kg of hydrogen..."), and "i didnt ask for THIS MUCH ANSWERS".
"""

import random

from tests.fakes import make_bot

from pegasus.answer.composer import ResponseKind, compose_answer, lead_line, trim_sentence
from pegasus.config import Config
from pegasus.nlp.question import parse_question
from pegasus.nlp.text import expand_slang, normalize
from pegasus.nlp.units import number_near_word
from pegasus.personality.persona import Persona
from pegasus.ranking.scorer import rank
from pegasus.search.base import Document

FUSION = ("Fusing four free protons into a single alpha particle releases around 0.7% of the fused mass "
          "as energy, so the Sun releases energy at the mass–energy conversion rate of 4.26 billion kg/s "
          "(which requires 600 billion kg of hydrogen), for 384.6 yottawatts.")
MASS = {"mass", "weight"}


def doc(url, title, *paragraphs):
    return Document(url=url, title=title, paragraphs=list(paragraphs), provider="web")


def answer(question, *docs):
    q = parse_question(expand_slang(normalize(question)))     # as the engine does
    ranked = rank(q, list(docs), Config())
    return compose_answer(q, ranked, Config(), Persona(random.Random(0)))


# --- the figure must sit next to the word asked about ----------------------------------------

def test_figure_far_from_the_attribute_word_is_not_the_answer():
    assert number_near_word(FUSION, "mass", MASS) == ""          # "mass–energy" is another word
    assert number_near_word("The mass of the Sun is 1.988 416 × 10^30 kg.", "mass", MASS) == \
        "1.988 416 × 10^30 kg"
    assert number_near_word("The tower is 330 metres (1,083 ft) tall.", "length", {"tall"}) == "330 metres"


def test_fusion_sentence_loses_to_a_real_mass_sentence():
    response = answer("whats the mass of the sun",
                      doc("https://en.wikipedia.org/wiki/Sun", "Sun", FUSION),
                      doc("https://www.ck12.org/sun", "Mass of the Sun",
                          "The mass of the sun is approximately 1.99 x 10^30 kg."))
    assert "600 billion" not in response.text
    assert response.text.startswith("The mass of the Sun is about 1.99 x 10^30 kg. [")


def test_only_a_fusion_sentence_means_no_answer():
    response = answer("whats the mass of the sun", doc("https://en.wikipedia.org/wiki/Sun", "Sun", FUSION))
    assert response.kind == ResponseKind.UNKNOWN
    assert "600 billion" not in response.text


def test_engine_does_not_answer_sun_mass_with_fusion_figures():
    response = make_bot().handle("whats the mass of the sun")
    assert "600 billion" not in response.text and "kg/s" not in response.text


# --- short replies ---------------------------------------------------------------------------

def test_quantity_answers_are_one_short_line():
    bot = make_bot()
    assert bot.handle("what is the mass of the Moon").text == "The mass of the Moon is about 7.342×10^22 kg. [1]"
    assert bot.handle("how far is the Moon from Earth").text == "The Moon is about 384,400 km from Earth. [1]"
    assert bot.handle("how tall is the Eiffel Tower").text == "The Eiffel Tower is about 330 metres tall. [1]"


def test_lead_line_needs_a_quantity_question():
    q = parse_question("when was the Eiffel Tower built")
    ranked = rank(q, [doc("https://x.org", "Eiffel Tower", "The Eiffel Tower was built from 1887 to 1889.")],
                  Config())
    assert lead_line(q, ranked[0]) == ""


def test_fact_answers_show_one_sentence_without_intro():
    text = make_bot().handle("when was the Eiffel Tower built").text
    assert "\n" not in text and text.count("[") == 1
    assert not text.startswith(("Here's what", "According to", "This is what"))


def test_long_sentences_are_trimmed_to_the_part_with_the_value():
    long = ("The city, which has been settled since ancient times and was rebuilt many times over the "
            "centuries by different rulers; was finally granted its charter in 1889 after a long campaign, "
            "and it later became the regional capital of the whole northern province.")
    trimmed = trim_sentence(long, "1889")
    assert "1889" in trimmed and len(trimmed.split()) < len(long.split())
    assert trimmed.startswith("…")
    assert trim_sentence("A short sentence stays as it is.", "x") == "A short sentence stays as it is."


# --- details only on request -----------------------------------------------------------------

def test_more_shows_held_back_details_then_says_so():
    bot = make_bot()
    first = bot.handle("how tall is the Eiffel Tower")
    assert first.more                                            # something was held back
    more = bot.handle("more")
    assert more.kind == ResponseKind.ANSWER and "330 metres (1,083 ft)" in more.text and more.sources
    done = bot.handle("tell me more")
    assert done.kind == ResponseKind.CHAT and "[" not in done.text


def test_more_without_an_answer_is_just_chat():
    bot = make_bot()
    bot.handle("hi")
    assert bot.handle("more").kind == ResponseKind.CHAT
    bot.handle("how tall is the Eiffel Tower")
    bot.handle("cool")                                           # the moment has passed
    assert "330 metres (1,083 ft)" not in bot.handle("more").text


def test_how_much_does_it_weigh_is_a_mass_question():
    q = parse_question("how much does the Moon weigh")
    assert q.unit_family == "mass" and q.predicate == "weigh" and q.entity == "Moon"
    assert make_bot().handle("how much does the Moon weigh").text == \
        "The Moon has a mass of about 7.342×10^22 kg. [1]"


# --- Jim's live run after the first fix: too strict ------------------------------------------

def test_sun_mass_found_in_the_solar_mass_article():
    """Wikipedia's "Sun" text has no kg figure; the "Solar mass" article does. PEGASUS also looks
    up "mass of the sun" on Wikipedia, and treats "solar" as a form of "Sun"."""
    bot = make_bot()
    response = bot.handle("whats the mass of the sun")
    assert response.text == "The mass of the Sun is about 2×10^30 kg. [1]"
    assert response.sources[0].title == "Solar mass"
    assert "mass of the sun" in bot.search.wikipedia.lookups


def test_rates_are_not_amounts():
    assert number_near_word("Its mass loss is 4 million tonnes per second.", "mass", MASS) == ""


def test_unknown_reply_does_not_repeat_itself():
    from pegasus.personality.persona import TEMPLATES
    assert not any("looked:" in t for t in TEMPLATES["unknown_unit"])


def test_wikipedia_links_from_web_results_are_read_through_the_api():
    from pegasus.search.manager import _wiki_title
    assert _wiki_title("https://en.wikipedia.org/wiki/Solar_mass") == "Solar mass"
    assert _wiki_title("https://en.wikipedia.org/wiki/Caf%C3%A9") == "Café"
