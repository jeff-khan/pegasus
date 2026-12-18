import pytest

from pegasus.nlp.question import AnswerType as A
from pegasus.nlp.question import QType as Q
from pegasus.nlp.question import parse_question, proper_noun_spans

CASES = [
    # question, qtype, answer type, entity, predicate
    ("When was the Eiffel Tower built?", Q.WHEN, A.DATE, "Eiffel Tower", "built"),
    ("Who founded Tesla?", Q.WHO, A.PERSON, "Tesla", "founded"),
    ("What is the capital of France?", Q.WHAT, A.PLACE, "France", "capital"),
    ("what is France's population", Q.WHAT, A.NUMBER, "France", "population"),
    ("How many moons does Mars have?", Q.HOW_MANY, A.NUMBER, "Mars", "moons"),
    ("How old is Elon Musk?", Q.HOW_MANY, A.NUMBER, "Elon Musk", "old"),
    ("who is Ada Lovelace", Q.WHO, A.DEFINITION, "Ada Lovelace", ""),
    ("who is the president of France", Q.WHO, A.PERSON, "France", "president"),
    ("what is a black hole", Q.DEFINITION, A.DEFINITION, "black hole", ""),
    ("Tell me about quantum computing", Q.TOPIC, A.DEFINITION, "quantum computing", ""),
    ("Where is Mount Everest located?", Q.WHERE, A.PLACE, "Mount Everest", "located"),
    ("when did world war 2 end", Q.WHEN, A.DATE, "world war 2", "end"),
    ("why is the sky blue", Q.WHY, A.REASON, "sky blue", ""),
    ("how does photosynthesis work", Q.HOW, A.METHOD, "photosynthesis", "work"),
    ("Is Pluto a planet?", Q.YES_NO, A.BOOLEAN, "Pluto", ""),
    ("define entropy", Q.DEFINITION, A.DEFINITION, "entropy", ""),
    ("what does ephemeral mean", Q.DEFINITION, A.DEFINITION, "ephemeral", ""),
    ("Do you know who wrote Hamlet?", Q.WHO, A.PERSON, "Hamlet", "wrote"),
]


@pytest.mark.parametrize("text,qtype,answer,entity,predicate", CASES)
def test_parse_question(text, qtype, answer, entity, predicate):
    q = parse_question(text)
    assert q.qtype == qtype
    assert q.answer_type == answer
    assert q.entity == entity
    assert q.predicate == predicate


def test_filler_words_are_removed():
    q = parse_question("ok so what is the capital of Spain please?")
    assert q.text == "what is the capital of Spain"
    assert q.search_query == "what is the capital of Spain"


def test_proper_noun_spans():
    assert proper_noun_spans("Who was the first King of England after William the Conqueror?") == [
        "King of England", "William the Conqueror"]
    assert proper_noun_spans("what is France's population") == ["France"]
