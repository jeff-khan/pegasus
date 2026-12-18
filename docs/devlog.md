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

## 2026-12-18: first live run and web search fixes

* Jim's live run on Windows: 5 of 6 live tests passed. Wikipedia lookups, disambiguation and
  three real questions (Eiffel Tower date, capital of Australia, author of Pride and Prejudice)
  worked. General web search returned no results.
* Cause found so far: ddgs 9.16.1 has disabled its Bing engine (warning in the log). The other
  engines returned nothing on Jim's network; the exact reason was hidden because ddgs turns
  "every engine came back empty or too slowly" into a plain "No results found".
* Changes:
  * `search/web.py`: only request engines that the installed ddgs offers; never Google,
    Startpage or Grokipedia; retry engine by engine when the combined search is empty; keep each
    engine's error in `last_errors`; treat "all engines empty" as an error.
  * `config.py`: new `search_timeout` (12 s) for the engines; Bing moved to the end of the list.
  * New `python -m pegasus --diagnose` (`cli/diagnose.py`) that tests Wikipedia and each engine
    separately and prints timings and errors.
  * Live web-search test now prints per-engine errors when it fails.
* Diagnose on Jim's PC: Wikipedia OK; Yahoo returned 5 results; DuckDuckGo, Brave and Mojeek
  returned nothing within a second (most likely they answer automated requests with a block
  page). Yahoo is now first in `ddgs_backends` so the per-engine retry reaches it first.
