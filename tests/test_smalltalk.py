"""Small talk: questions about PEGASUS, things the user says about themselves, chat mode.

Many cases come straight from Jim's first live conversation (2026-12-18).
"""

import random

import pytest

from pegasus.answer.composer import ResponseKind
from pegasus.context.session import Session
from pegasus.personality.persona import Persona
from pegasus.personality.smalltalk import reply, standardise
from tests.fakes import make_bot


def talk(text, session=None):
    return reply(text, session or Session(), Persona(random.Random(0)))


def test_standardise_informal_spelling():
    assert standardise("Bro, whats ur purpose?") == "what's your purpose"
    assert standardise("im your creator") == "i'm your creator"


@pytest.mark.parametrize("text,phrase", [
    ("whats your purpose", "purpose"),
    ("how do you feel being born", "born"),
    ("i am talking to you specifically, pegasus, how do you feel like being born", "born"),
    ("how do you feel?", "don't"),
    ("are you happy", "don't"),
    ("how old are you", "born"),
    ("are you an AI?", "program"),
    ("where do you live", "terminal"),
    ("do you dream", "dreaming"),
    ("will you remember me", "remember"),
    ("what is your favorite color", "color"),
    ("do you like pizza", "pizza"),
    ("what do you think about cats", "cats"),
    ("do you ever wonder about the stars", "question about me"),
])
def test_questions_about_pegasus_get_a_personal_answer(text, phrase):
    result = talk(text)
    assert result is not None, text
    assert phrase.lower() in result.text.lower()


@pytest.mark.parametrize("text", [
    "can you tell me who wrote Hamlet", "do you know when the war ended",
    "what do you know about Paris", "who wrote Hamlet", "photosynthesis",
])
def test_information_requests_are_not_small_talk(text):
    assert talk(text) is None


def test_user_statements():
    s = Session()
    s.memory.remember("name", "Jim")
    assert "built me" in talk("im your creator", s).text or "creator" in talk("im your creator", s).text
    assert s.memory.recall("creator") == "Jim"
    assert "You" in talk("who made you", s).text
    assert "tired" in talk("I'm so tired", s).text or "hard" in talk("I'm so tired", s).text
    assert "football" in talk("i love football", s).text
    assert "electrical engineering" in talk("I study electrical engineering", s).text
    assert s.memory.recall("study") == "electrical engineering"
    assert "Bangladesh" in talk("im from bangladesh", s).text


@pytest.mark.parametrize("text", ["not yet", "maybe later", "hmm", "lol", "idk", "never mind", "cool"])
def test_short_replies_are_acknowledged(text):
    assert talk(text) is not None


def test_chat_mode_on_and_off():
    on = talk("bro i said i dont want you to find a thing for me yet, i wanna talk to you first")
    assert on.chat_mode is True
    assert talk("let's just chat").chat_mode is True
    assert talk("ok you can search now").chat_mode is False


# ---------------------------------------------------------------- engine --
def test_jims_first_conversation_no_longer_searches_for_chat():
    bot = make_bot()
    script = ["hello", "how are you", "whats your purpose", "my name is Jim", "im your creator", "not yet",
              "bro i said i dont want you to find a thing for me yet, i wanna talk to you first",
              "how do you feel being born",
              "i am talking to you specifically, pegasus, how do you feel like being born"]
    responses = [bot.handle(line) for line in script]
    assert all(r.kind == ResponseKind.CHAT for r in responses), [r.text for r in responses]
    assert not any(r.sources for r in responses)
    assert bot.session.chat_mode is True


def test_chat_mode_switches():
    bot = make_bot()
    bot.handle("let's just talk")
    assert bot.session.auto_search is False
    assert bot.handle("photosynthesis").kind == ResponseKind.CHAT        # offered, not searched
    bot.handle("you can search automatically")
    assert bot.session.auto_search is True
    assert bot.handle("photosynthesis").kind == ResponseKind.ANSWER


def test_off_topic_sentence_is_not_shown_as_an_answer():
    # Mars has moons, but nothing here says how far the Moon is from Mars.
    assert make_bot().handle("how far is the moon from mars").kind == ResponseKind.UNKNOWN


def test_jims_second_conversation_about_himself():
    """Jim's transcript from 2026-12-18 20:14: none of these should be searches or empty filler."""
    bot = make_bot(auto_search=False)
    expect = [
        ("do you know who your creator is", "Jim"),
        ("no no", ""),
        ("i was saying to you pegasus ai, do you(pegasus ai) know who is your creator", "Jim"),
        ("do you know who they are", "Jim"),
        ("heres \"they\" is your developers", "Jim"),
        ("do you know why you pegasus ai was created", "purpose"),
        ("youre a project", "project"),
        ("for marks", "marks"),
        ("no, im talking to you", ""),
        ("you are a project", "project"),
    ]
    for line, phrase in expect:
        r = bot.handle(line)
        assert r.kind == ResponseKind.CHAT and not r.sources, line
        assert "look up" not in r.text and "search for" not in r.text, (line, r.text)
        assert phrase.lower() in r.text.lower(), (line, r.text)


def test_you_statements():
    bot = make_bot(auto_search=False)
    assert "never listen" in bot.handle("you never listen").text
    assert "?" in bot.handle("you are a mystery").text


@pytest.mark.parametrize("line", ["u r gd boi", "ur cool", "ur so smart", "good bot", "hru", "wdym"])
def test_chat_slang_is_talk_not_search(line):
    r = make_bot(auto_search=False).handle(line)
    assert r.kind == ResponseKind.CHAT and not r.sources
    assert "look up" not in r.text and "search for" not in r.text, r.text


def test_slang_expansion_keeps_capitals():
    from pegasus.nlp.text import expand_slang
    assert expand_slang("u r gd boi") == "you are good boy"
    assert expand_slang("what is R used for") == "what is R used for"
