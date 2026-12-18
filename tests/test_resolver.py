from pegasus.context.resolver import resolve
from pegasus.context.session import EntityKind, Session, guess_kind
from pegasus.nlp.question import parse_question


def _session_with(*mentions):
    s = Session()
    for text, kind in mentions:
        s.add_mention(text, kind)
    return s


def test_it_refers_to_last_thing():
    s = _session_with(("Eiffel Tower", EntityKind.THING))
    r = resolve("How tall is it?", s)
    assert r.text == "How tall is Eiffel Tower?"
    assert r.replacements == [("it", "Eiffel Tower")]


def test_possessive_becomes_of_phrase():
    s = _session_with(("France", EntityKind.PLACE))
    assert resolve("What is its population?", s).text == "What is the population of France?"
    assert resolve("what is its average annual rainfall", s).text == \
        "what is the average annual rainfall of France"


def test_he_skips_non_person_and_finds_person():
    s = _session_with(("Elon Musk", EntityKind.PERSON), ("Tesla", EntityKind.GROUP))
    assert resolve("How old is he?", s).text == "How old is Elon Musk?"
    assert resolve("When was it founded?", s).text == "When was Tesla founded?"


def test_there_becomes_in_place():
    s = _session_with(("Japan", EntityKind.PLACE))
    assert resolve("Is there a big museum there?", s).text == "Is there a big museum in Japan?"


def test_existential_there_and_dummy_it_are_left_alone():
    s = _session_with(("Japan", EntityKind.PLACE))
    assert resolve("are there volcanoes", s).text == "are there volcanoes"
    assert resolve("how long does it take to fly to Tokyo", s).text == \
        "how long does it take to fly to Tokyo"


def test_unresolved_pronoun_without_context():
    r = resolve("what is it?", Session())
    assert r.unresolved == ["it"]
    assert not r.changed


def test_what_about_swaps_entity_in_previous_question():
    s = Session()
    s.last_question = parse_question("What is the capital of France?")
    s.add_mention("France", EntityKind.PLACE)
    r = resolve("What about Germany?", s)
    assert r.followup
    assert r.text == "What is the capital of Germany"


def test_what_about_after_topic_becomes_topic_request():
    s = Session()
    s.last_question = parse_question("tell me about cats")
    assert resolve("and dogs?", s).text == "tell me about dogs"


def test_guess_kind_from_definition_sentence():
    assert guess_kind("Ada Lovelace was an English mathematician and writer.") == EntityKind.PERSON
    assert guess_kind("Paris is the capital and largest city of France.") == EntityKind.PLACE
    assert guess_kind("The Beatles were an English rock band formed in Liverpool.") == EntityKind.GROUP
    assert guess_kind("A black hole is a region of spacetime.") == EntityKind.THING
    assert guess_kind("No definition here.") == EntityKind.UNKNOWN


def test_session_mentions_move_to_front_and_reset():
    s = _session_with(("A", EntityKind.THING), ("B", EntityKind.THING), ("A", EntityKind.UNKNOWN))
    assert [m.text for m in s.recent_mentions()] == ["A", "B"]
    assert s.recent_mentions()[0].kind == EntityKind.THING   # kept the more specific kind
    s.reset()
    assert s.mentions == [] and s.last_question is None
