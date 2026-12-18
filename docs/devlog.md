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

## 2026-12-18: fixes from Jim's first live conversation

Problems seen: questions about PEGASUS got generic deflections or searches; "not yet" produced a
"which one do you mean?" list of songs; "I want to talk to you first" was ignored; "how do you feel
being born" returned a sentence about the song "Make You Feel My Love".

* New `personality/smalltalk.py`: questions about PEGASUS, statements about the user, short
  replies, and chat mode (see algorithms.md 5b). "who made you" now answers "You did, Jim!" once
  Jim has said he is the creator.
* `engine.py`: small talk is checked before searching; bare-topic lookups skip conversational
  words and are paused in chat mode.
* `ranking/scorer.py`: relevance gate and predicate check; `config.py`: `min_answer_score` 0.5.
* `search/wikipedia.py`: only ask "which one?" when the disambiguation page's title is the topic.
* `nlp/intent.py`: creator questions moved from the fixed "about me" reply to small talk.
* Tests: new `tests/test_smalltalk.py` replays Jim's conversation; 154 offline tests pass.
* Not yet explained: Yahoo returned results in `--diagnose` but none for "how do you feel being
  born" in the chat. That question no longer reaches search; watch for it on other questions.

## 2026-12-18: PEGASUS becomes a character

* Default is now conversation: questions get an offer to search, and searches run only on
  request ("search ...", "look up ...", `/search`, or "yes" to an offer). `Config.auto_search`,
  `/auto` and `--auto-search` switch to searching every question.
* Personality rewritten: greetings, self-description (named after the winged horse), reactions,
  ELIZA-style reflections with pronoun swapping, topic reactions.
* "I'm good, how about you" now answers both parts.
* New tests: `tests/test_search_on_request.py`; 175 offline tests pass.

## 2026-12-18: talking to him vs. searching (Jim's second live chat)

Problems: "do you know who your creator is", "do you know who they are", "why were you created"
got search offers; "they" (his developers) wasn't understood; "you are a project" and "for marks"
got filler or offers; "what is the..." questions needed a "yes" before searching.

* `smalltalk.py`: second-person detection (ignoring the "you" in "do you know..."), keyword groups
  for questions about himself, a topic kept across turns with `_more` follow-up replies, replies to
  "you are ..." and "you never ..." statements, "I'm talking to you" handling, "pegasus ai" and
  brackets removed when standardising.
* `config.py`: `creator_name = "Jim"`.
* `engine.py`: questions about the world are searched directly; bare topics get an offer;
  "no, ..." declines an offer and handles the rest; no offers for fragments ("for marks") or
  anything addressed to "you"; offers with an unresolvable pronoun ask what it refers to.
* `intent.py`: "no no" counts as "no".
* Tests: Jim's transcript replayed in `test_smalltalk.py`; 183 offline tests pass.
* Chat slang: `nlp/text.py: expand_slang` turns lower-case abbreviations into standard English
  before anything else ("u r gd boi" → "you are good boy", "hru", "wdym", "thx", "abt", "plz"...).
  Capitalised words are never changed. "ur cool" is read as "you're cool"; "good boy/bot" counts as
  praise; "what do you mean" asks which part to explain. 190 offline tests pass.

## 2026-12-18: quantity questions need the right unit

Jim asked "mass of the sun in kilograms?" and got "The Sun ... makes up about 99.86% of the mass of
the Solar System": related, but not an answer.

* New `nlp/units.py` (unit families, requested unit, number-with-unit matching).
* Question parser removes "in <unit>" and records the unit family; ranking demands a number with a
  matching unit; a new reply says the exact figure wasn't found.
* The first capitalised name is now the subject ("how far is the Moon from Earth" → Moon).
* Relevance gate raised from 60% to 75% of key words ("how far is the moon from Mars" no longer
  accepts a sentence about the Moon and Earth).
* 194 offline tests pass.

## 2026-12-18: tidy-ups from Jim's "mass of the sun" answer

Jim was happy with the answer (1.988 × 10^30 kg from Wikipedia's "Solar mass"), but it showed:
* Powers of ten lost in plain text ("× 1030"): `units.restore_exponents` turns them back into
  "× 10^30"; the HTML extractor keeps `<sup>30</sup>` as "^30".
* "1.988 416" (digits grouped with a space) was split, giving the value "416 × 1030 kg" and a false
  "sources don't agree" note. Numbers may now contain spaced digit groups after the decimal point.
* Values are compared as numbers (`scorer.same_value`): measurements within 2% agree (1.988 416 and
  1.99 × 10^30 kg), while whole numbers such as years must match exactly.
* 197 offline tests pass.

## 2026-12-18: short answers, and the right mass

Jim asked "whats the mass of the sun" again and got a long sentence about fusion ("...4.26 billion
kg/s (which requires 600 billion kg of hydrogen)..."), plus "i didnt ask for THIS MUCH ANSWERS".

* `units.number_near_word`: for quantity questions the figure must be within a few words of the
  word asked about (mass, height, distance...). "mass–energy" doesn't count as "mass". The fusion
  sentence now scores below the threshold.
* `composer.lead_line`: quantity answers are one line, e.g. "The mass of the Sun is about
  1.99 x 10^30 kg. [1]". Other facts show one sentence (trimmed if very long, no "Here's what I
  found"), definitions two.
* "more" / "tell me more" / `/more` shows held-back details after an answer.
* "how much does the Moon weigh" is now understood as a mass question.
* 209 offline tests pass (new `tests/test_short_answers.py`).

## 2026-12-18: the Sun's mass, found again

Jim's live run of the previous change: "My sources mention it, but none of them gives the exact
number for the mass", with only Wikipedia's "Sun" listed. Causes:
* Wikipedia's "Sun" text has no kg figure (it's in the info box), and Wikipedia links in the web
  results were skipped whenever a Wikipedia article had already been read, so "Solar mass" never
  got read.
* "The solar mass ... equal to approximately 2×10^30 kg" doesn't contain the word "Sun", so it
  failed the on-topic checks.

Fixes: Wikipedia is also searched for the whole phrase ("mass of the sun" → "Solar mass");
Wikipedia links from web results are read through the API; "solar" counts as "Sun" (and "lunar"
as "Moon"); figures may sit up to 10 words after "mass"; "per second" figures are rates; the
"no exact figure" reply no longer says "Here's where I looked:" twice, and lists search results
when no full page was read. 213 offline tests pass; new live test for this question.

