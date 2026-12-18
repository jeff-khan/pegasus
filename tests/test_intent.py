import pytest

from pegasus.nlp.intent import Intent, detect_intent

CASES = [
    ("", Intent.EMPTY), ("   ", Intent.EMPTY),
    ("hi", Intent.GREETING), ("Hello!", Intent.GREETING), ("hey there", Intent.GREETING),
    ("good morning", Intent.GREETING), ("Hello Pegasus", Intent.GREETING),
    ("bye", Intent.FAREWELL), ("Goodbye!", Intent.FAREWELL), ("see you later", Intent.FAREWELL),
    ("good night", Intent.FAREWELL),
    ("thanks", Intent.THANKS), ("Thank you so much!", Intent.THANKS), ("thx", Intent.THANKS),
    ("how are you?", Intent.HOW_ARE_YOU), ("what's up", Intent.HOW_ARE_YOU),
    ("who are you?", Intent.ABOUT_BOT), ("what is your name", Intent.ABOUT_BOT),
    ("are you a robot?", Intent.ABOUT_BOT),
    ("what can you do?", Intent.CAPABILITIES), ("help", Intent.CAPABILITIES),
    ("tell me a joke", Intent.JOKE), ("make me laugh", Intent.JOKE),
    ("yes", Intent.AFFIRM), ("okay", Intent.AFFIRM), ("no", Intent.DENY), ("nope", Intent.DENY),
    ("great job", Intent.PRAISE), ("you're awesome", Intent.PRAISE),
    ("that's useless", Intent.COMPLAINT),
    ("who wrote Hamlet?", Intent.QUESTION), ("when was the Eiffel Tower built", Intent.QUESTION),
    ("is Pluto a planet", Intent.QUESTION), ("tell me about black holes", Intent.QUESTION),
    ("define entropy", Intent.QUESTION), ("what about Germany?", Intent.QUESTION),
    ("Paris?", Intent.QUESTION), ("explain photosynthesis", Intent.QUESTION),
    ("I like pizza", Intent.STATEMENT), ("black holes", Intent.STATEMENT),
]


@pytest.mark.parametrize("message,expected", CASES)
def test_detect_intent(message, expected):
    assert detect_intent(message).intent == expected


def test_greeting_before_question_is_a_question():
    result = detect_intent("Hi, who painted the Mona Lisa?")
    assert result.intent == Intent.QUESTION
    assert result.greeted is True
    assert result.remainder == "who painted the Mona Lisa?"
