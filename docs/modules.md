# Module reference

Every module, what it is for, and its important classes and functions. Read alongside the code:
each file also starts with a docstring explaining its purpose.

## `pegasus/config.py`
`Config` (dataclass) holds every tunable setting: which search engines to use, timeouts, how many
pages to read, the answer threshold (`min_answer_score`), sentence length limits, history size, and
the trusted-site bonuses. Create `Config()` for defaults or change fields, e.g. `config.use_web = False`.

## `pegasus/errors.py`
`PegasusError` and its subclasses `NetworkError` (offline/timeouts), `SearchError` (a provider
failed), `RateLimitError` (asked to slow down), `FetchError` (one page could not be read).

## `pegasus/engine.py`
`Pegasus` is the chatbot.
* `handle(message) -> Response`: the main entry point; runs the full pipeline and records the turn.
* `_handle_intent`: explicit search requests and answers to offers first, then small talk, then
  questions (search if `auto_search` or a follow-up, otherwise `_offer`), then statements.
* `_search_request`, `_is_search_followup`, `_offer`: the "search only when asked" behaviour.
* `_answer_question`: resolution → parsing → evidence → ranking → composition; maps network and
  search errors to friendly replies; asks for clarification when ambiguous.
* `_handle_clarification_reply`: understands "2", "the second one" or "the planet" after an
  ambiguity question; otherwise lets the message be handled normally.
* `_update_context`: stores the question's entity (with its guessed kind) and, for "who"
  questions, the person named in the answer.

## `pegasus/cli/app.py`
* `ChatApp`: the input loop (`run`), reply display (`show`), and `/commands` (`command`). Input and
  output are passed in, so tests can drive it with scripted lines.
* `Colors`: ANSI colour helpers; `enable_windows_ansi()` switches colours on in Windows consoles.
* `main(argv)`: parses command-line options and starts the app.

## `pegasus/nlp/text.py`
`normalize`, `tokenize`, `words`, `STOPWORDS`, `stem`, `content_terms`, `split_sentences`,
`capitalize_first`. See algorithms.md sections 1 to 4.

## `pegasus/nlp/intent.py`
`Intent` (enum of message kinds), `IntentResult` (intent, remainder, greeted), and
`detect_intent(message)`.

## `pegasus/nlp/question.py`
* `QType`: who/what/when/where/why/how/how_many/which/yes_no/definition/topic.
* `AnswerType`: person/date/place/number/definition/reason/method/boolean/text.
* `ParsedQuestion`: text, qtype, answer_type, subject, entity, predicate, attribute, keywords;
  properties `search_query` (for web search) and `topic_query` (for Wikipedia).
* `parse_question(text)`, `clean_question`, `proper_noun_spans`, `strip_determiners`.

## `pegasus/nlp/units.py`
`UNIT_PATTERNS` (unit words by family), `ATTRIBUTE_FAMILIES` (mass → mass, tall → length...),
`unit_family(word)`, `split_unit(question)` (removes "in kilograms"), `number_with_unit(sentence,
family)`. `ParsedQuestion` gains `unit_family` and `unit`.
`number_near_word(sentence, family, anchors)` returns a figure only if it sits next to an anchor word.

## `pegasus/context/session.py`
* `EntityKind`, `Mention` (text, kind, turn), `Turn` (one exchange), `Clarification` (a pending
  "which one did you mean?").
* `guess_kind(sentence)`: PERSON/PLACE/GROUP/THING from a definition sentence.
* `Session`: `turns` (bounded history), `mentions`, `last_question`, `pending`, `memory`
  (a `SessionMemory`); methods `add_mention`, `recent_mentions`, `add_turn`, `last_sources`, `reset`.

## `pegasus/context/resolver.py`
`resolve(message, session) -> Resolution` (resolved text, replacements made, unresolved pronouns,
whether it was a "what about" follow-up). Helpers: `_pick` (choose a mention),
`_is_pronoun_use` (filters "is there", "it takes"), `_noun_phrase_after` (for possessives).

## `pegasus/memory/`
`MemoryStore` (abstract interface: remember, recall, forget, items, clear) and `SessionMemory`
(a dict-based implementation that is lost on exit). Stage 2 adds a Google Drive store.

## `pegasus/search/base.py`
`SearchResult` (title, url, snippet), `Document` (url, title, paragraphs, is_snippet),
`SearchProvider` (abstract `search(query, max_results)`), `domain_of`, `canonical_url`.

## `pegasus/search/http.py`
`HttpClient.get` / `get_json`: one place for User-Agent, timeouts, a retry on connection
problems, and turning `requests` exceptions into `NetworkError` / `FetchError`.

## `pegasus/search/wikipedia.py`
`WikipediaProvider` with `search` (list=search), `fetch_article` (plain-text extract plus the
disambiguation flag, following redirects) and `lookup(topic) -> WikiLookup`
(ARTICLE / DISAMBIGUATION with options / NOT_FOUND). `paragraphs_from_extract` drops headings and
everything after "See also"/"References".

## `pegasus/search/web.py`
`WebSearchProvider.search`: calls `ddgs.DDGS().text(...)`, first with all usable engines together,
then one engine at a time if that returned nothing. `backends` lists the configured engines that
the installed ddgs offers (never Google, Startpage or Grokipedia). `_run` makes one call and maps
ddgs errors (rate limit, timeout, connection problems) to PEGASUS errors. `last_errors` records why
each engine failed. `installed_backends()` reads ddgs's engine registry. The client factory can be
replaced in tests.

## `pegasus/cli/diagnose.py`
`run_diagnostics()`: behind `python -m pegasus --diagnose`. Prints Python and ddgs versions, then
tests Wikipedia and each web engine separately, with timings and the errors ddgs logs internally.

## `pegasus/search/fetcher.py`
`PageFetcher.fetch(url)`: skip rules (`should_skip`), robots.txt check (`allowed_by_robots`),
HTML-only, size-capped streaming download, encoding detection, per-session cache.

## `pegasus/search/extractor.py`
`extract_document(html, url)`: HTML → `Document` with clean paragraphs (algorithms.md section 12).

## `pegasus/search/manager.py`
`SearchManager.gather(question, topic=None, allow_ambiguity=True) -> Evidence`: Wikipedia lookup,
web search, parallel page reading, snippets as fall-back; raises `NetworkError` only if *every*
source failed because of the network. `Evidence` holds documents, results, the Wikipedia lookup
and non-fatal errors.

## `pegasus/ranking/bm25.py`
`BM25(documents)` and `.score(query, index)` / `.scores(query)` (algorithms.md section 8).

## `pegasus/ranking/scorer.py`
`Candidate` (sentence + document + score parts + extracted value), `build_candidates`,
`rank(question, documents, config)`, `extract_value` (year / number / name / place), the
`WEIGHTS`, `VALUE_WEIGHTS` and `RELATED_TERMS` tables, `ANCHOR_WORDS` / `value_anchors` (words a
figure must sit near), and the agreement bonus.

## `pegasus/answer/composer.py`
`Response` (text, kind, sources, assumptions, options, confidence, debug, end_conversation,
more), `ResponseKind`, `Source`, `Extra` (a held-back sentence), `compose_answer`,
`sentence_limit`, `select_sentences`, `lead_line` (short "The mass of X is about ..." line),
`trim_sentence`, `find_conflict`, `collect_more`, `compose_more` (the reply to "more"),
`compose_clarification`.

## `pegasus/personality/smalltalk.py`
Conversation that is not a search. `reply(text, session, persona)` returns a `SmallTalk` (reply text,
and an optional chat-mode change) or `None`. `standardise` fixes informal spelling ("im", "whats",
"ur", "wanna") and drops "bro"/"pegasus". Pattern groups: `CHAT_ON` / `CHAT_OFF` (stop / resume
searching), `SELF_RULES` (purpose, age/"being born", feelings, creator, nature, where, body, memory,
friendship), `FAVORITE`, `LIKES`, `OPINION`, a generic "question about you" fallback, and the user's
own statements (`CREATOR`, `FEELING`, `I_DO`, `I_FROM`, `I_LIKE`, `I_AM`, short replies in `ACK`).
`INFO_REQUEST` lets "can you tell me...", "do you know..." through to search.
`search_request(text)` detects "search/look up/google ..." and returns the query (with its
original capitals). `react(text, ...)` gives ELIZA-style reflections (`REFLECTIONS`, `reflect`) and
topic reactions (`TOPIC_REACTIONS`).

## `pegasus/personality/persona.py`
`TEMPLATES` (all of PEGASUS's phrasings by situation), `JOKES`, `time_of_day`, and `Persona.say(key,
**values)`, which picks a phrasing at random but never the same one twice in a row.
