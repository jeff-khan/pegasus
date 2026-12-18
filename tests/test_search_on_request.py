"""PEGASUS's default: he chats, and searches when you ask for facts.

Asking for facts = a search command ("search ...", "look for ...") or a question about the world
("what is the ...", "who wrote ..."). Talk about PEGASUS, and statements, are conversation.
A bare topic ("black holes") gets an offer first.
"""

import pytest

from pegasus.answer.composer import ResponseKind
from pegasus.personality.smalltalk import react, search_request, reflect
from pegasus.context.session import Session
from pegasus.personality.persona import Persona
from tests.fakes import make_bot


@pytest.mark.parametrize("text,query", [
    ("search who wrote Hamlet", "who wrote Hamlet"),
    ("look up black holes", "black holes"),
    ("can you search for the capital of France please", "the capital of France"),
    ("pegasus, google the Eiffel Tower", "the Eiffel Tower"),
    ("find out when the Titanic sank", "when the Titanic sank"),
    ("the population of Japan, look it up", "the population of Japan"),
    ("ok search", ""),
    ("look it up", ""),
])
def test_search_request_detection(text, query):
    assert search_request(text) == query


@pytest.mark.parametrize("text", ["who wrote Hamlet?", "you can search now", "i searched for my keys",
                                  "what is research"])
def test_not_search_requests(text):
    assert search_request(text) is None


def test_factual_question_is_searched_straight_away():
    bot = make_bot(auto_search=False)
    answer = bot.handle("What is the capital of France?")
    assert answer.kind == ResponseKind.ANSWER and "Paris" in answer.text
    assert bot.handle("how tall is the Eiffel Tower?").kind == ResponseKind.ANSWER


@pytest.mark.parametrize("line", ["look for the population of Germany", "can you search the capital of France",
                                  "search when the Eiffel Tower was built", "what is the capital of France"])
def test_jims_search_phrasings(line):
    assert make_bot(auto_search=False).handle(line).kind == ResponseKind.ANSWER


def test_questions_about_pegasus_are_not_searched():
    bot = make_bot(auto_search=False)
    for line in ["do you know who your creator is", "what is your purpose", "how do you feel"]:
        r = bot.handle(line)
        assert r.kind == ResponseKind.CHAT and not r.sources, line


def test_bare_topic_gets_offer_then_yes_searches():
    bot = make_bot(auto_search=False)
    offer = bot.handle("black holes")
    assert offer.kind == ResponseKind.CHAT and not offer.sources
    assert "look up" in offer.text.lower() or "search" in offer.text.lower()
    assert bot.handle("yes").kind == ResponseKind.ANSWER


def test_offer_can_be_declined():
    bot = make_bot(auto_search=False)
    bot.handle("photosynthesis")
    assert bot.handle("no").kind == ResponseKind.CHAT
    assert bot.session.offer is None
    assert bot.handle("yes").kind == ResponseKind.CHAT        # nothing left to search


def test_explicit_search_and_follow_up():
    bot = make_bot(auto_search=False)
    assert bot.handle("search when the Eiffel Tower was built").kind == ResponseKind.ANSWER
    tall = bot.handle("how tall is it?")
    assert tall.kind == ResponseKind.ANSWER and "330 metres" in tall.text


def test_search_without_query_asks_what_for():
    bot = make_bot(auto_search=False)
    assert "what" in bot.handle("can you search").text.lower()
    assert bot.handle("black holes").kind == ResponseKind.ANSWER


def test_look_it_up_uses_offer():
    bot = make_bot(auto_search=False)
    bot.handle("black holes")
    assert bot.handle("look it up").kind == ResponseKind.ANSWER


def test_pronoun_with_nothing_to_refer_to():
    r = make_bot(auto_search=False).handle("do you know who they are")
    assert r.kind != ResponseKind.ANSWER and not r.sources


def test_statements_get_conversation_not_search():
    bot = make_bot(auto_search=False)
    for line in ["I think robots are cool", "my exams are next week", "I love football", "I'm going to sleep"]:
        r = bot.handle(line)
        assert r.kind == ResponseKind.CHAT and not r.sources, line


def test_reflection_swaps_pronouns():
    assert reflect("my exams are hard") == "your exams are hard"
    text = react("I think my code is broken", Session(), Persona())
    assert "your code is broken" in text
