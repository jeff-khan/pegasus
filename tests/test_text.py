from pegasus.nlp.text import content_terms, normalize, split_sentences, stem, tokenize


def test_normalize_quotes_dashes_and_spaces():
    assert normalize("  \u201cHello\u201d \u2014  it\u2019s   me ") == "\"Hello\" - it's me"


def test_tokenize_keeps_contractions_decimals_and_hyphens():
    assert tokenize("Don't panic: pi is 3.14 and well-known!") == [
        "don't", "panic", "pi", "is", "3.14", "and", "well-known"]


def test_stem_common_suffixes():
    assert stem("planets") == "planet"
    assert stem("founded") == stem("founding") == "found"
    assert stem("studies") == "study"
    assert stem("stopped") == "stop"
    # words that only look plural are left alone
    assert stem("glass") == "glass" and stem("bus") == "bus" and stem("analysis") == "analysis"


def test_content_terms_drop_stopwords():
    assert content_terms("What is the capital of France?") == ["capital", "france"]


def test_split_sentences_handles_abbreviations_initials_and_decimals():
    text = "Dr. J. Smith moved to the U.S. in 1999. He was 1.8 m tall! Was he happy? Yes."
    assert split_sentences(text) == [
        "Dr. J. Smith moved to the U.S. in 1999.", "He was 1.8 m tall!", "Was he happy?", "Yes."]


def test_split_sentences_empty():
    assert split_sentences("   ") == []
