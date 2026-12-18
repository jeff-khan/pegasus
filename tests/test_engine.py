from pegasus.answer.composer import ResponseKind
from tests.fakes import make_bot


def ask(bot, *messages):
    return [bot.handle(m) for m in messages]


def test_small_talk_and_farewell():
    bot = make_bot()
    hello, thanks, bye = ask(bot, "hello", "thanks!", "bye")
    assert hello.kind == ResponseKind.CHAT
    assert thanks.kind == ResponseKind.CHAT
    assert bye.end_conversation


def test_factual_answer_with_source():
    r = make_bot().handle("When was the Eiffel Tower built?")
    assert r.kind == ResponseKind.ANSWER
    assert "1887" in r.text and "1889" in r.text
    assert r.sources[0].url == "https://en.wikipedia.org/wiki/Eiffel_Tower"
    assert "[1]" in r.text


def test_pronoun_follow_up_and_what_about():
    bot = make_bot()
    _, tall, big_ben = ask(bot, "When was the Eiffel Tower built?", "How tall is it?", "What about Big Ben?")
    assert "330 metres" in tall.text
    assert any("Eiffel Tower" in a for a in tall.assumptions)
    assert "96 metres" in big_ben.text


def test_he_refers_to_the_person_in_the_previous_answer():
    bot = make_bot()
    founded, born = ask(bot, "Who founded Tesla?", "When was he born?")
    assert "Martin Eberhard" in founded.text
    assert "1960" in born.text


def test_possessive_follow_up_and_swap():
    bot = make_bot()
    capital, population, germany = ask(bot, "What is the capital of France?", "What is its population?",
                                       "what about Germany?")
    assert "Paris" in capital.text
    assert "68.4 million" in population.text
    assert "84.5 million" in germany.text


def test_ambiguous_topic_asks_then_uses_choice_and_remembers_it():
    bot = make_bot()
    clarify = bot.handle("tell me about Mercury")
    assert clarify.kind == ResponseKind.CLARIFY
    assert clarify.options == ["Mercury (planet)", "Mercury (element)"]
    answer = bot.handle("the planet")
    assert answer.kind == ResponseKind.ANSWER and "planet" in answer.text
    distance = bot.handle("how far is it from the sun?")
    assert "58 million" in distance.text


def test_clarification_by_number_and_new_question_instead():
    bot = make_bot()
    bot.handle("Mercury")
    assert "chemical element" in bot.handle("2").text
    bot.handle("tell me about Mercury")
    r = bot.handle("Who founded Tesla?")              # ignores the pending choice
    assert "Martin Eberhard" in r.text


def test_unknown_answer_is_honest():
    r = make_bot().handle("Who won the intergalactic snail race of 3021?")
    assert r.kind == ResponseKind.UNKNOWN


def test_pronoun_with_no_context_asks_what_it_means():
    r = make_bot().handle("How tall is it?")
    assert r.kind == ResponseKind.UNKNOWN
    assert "referring" in r.text or "Which thing" in r.text


def test_offline_message():
    r = make_bot(offline=True).handle("When was the Eiffel Tower built?")
    assert r.kind == ResponseKind.ERROR
    assert "internet" in r.text


def test_broken_web_search_falls_back_to_wikipedia():
    r = make_bot(web_broken=True).handle("When was the Eiffel Tower built?")
    assert r.kind == ResponseKind.ANSWER
    assert any(line.startswith("error: Web search") for line in r.debug)


def test_greeting_plus_question_and_session_name():
    bot = make_bot()
    r = bot.handle("hi, what is a black hole?")
    assert r.text.startswith(("Hi", "Hello", "Hey")) and "gravity" in r.text
    assert "Jim" in bot.handle("my name is jim").text
    assert "Jim" in bot.handle("what is my name?").text


def test_bare_topic_is_looked_up():
    r = make_bot().handle("photosynthesis")
    assert r.kind == ResponseKind.ANSWER and "light energy" in r.text


def test_history_is_recorded():
    bot = make_bot()
    ask(bot, "hello", "When was the Eiffel Tower built?", "How tall is it?")
    turns = list(bot.session.turns)
    assert len(turns) == 3
    assert turns[2].resolved_text == "How tall is Eiffel Tower?"
    assert bot.session.last_sources
