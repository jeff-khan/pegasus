# Development log

## 2026-12-18: Stage 1 first complete version

* Planned the architecture with Jim (plan document in the project), then built Stage 1.
* Created the package layout, configuration, error types and terminal interface.
* Wrote the rule-based NLP: normaliser, tokenizer, stopwords, stemmer, sentence splitter,
  intent rules, question parser.
* Added session state and reference resolution (pronouns, possessives, "there", "what about X").
* Added search: Wikipedia API client, ddgs web search, polite fetcher, HTML extractor and the
  evidence manager with parallel page reading and network-failure handling.
* Added ranking (BM25 + features + agreement), answer composition with sources, the "don't know"
  threshold, conflict notes, and ambiguity clarification.
* Added the personality templates.
* Tests: 117 offline tests pass; live tests written but blocked by the workspace network.
* Fixes found by tests and trial conversations:
  * "you're awesome" was read as the greeting "yo" + "u're awesome": greeting words must now
    end at a word boundary.
  * "and dogs?" lost its "and" before follow-up detection: detection now runs on the raw text.
  * "region" made "black hole" a PLACE: removed from the place word list.
  * A false "sources disagree" note for "built from 1887 to 1889" vs "the 1889 World's Fair":
    a conflict now requires that neither sentence mentions the other's value.
  * "How many moons does Mars have?" missed "two natural satellites": added related-word query
    expansion and a heavier answer-type weight for value questions.
  * "When was he born?" picked a sentence with the wrong year: predicate weight increased.
