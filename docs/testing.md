# Testing

## How to run

```bash
pytest                    # offline suite: no internet needed, under a second
pytest -v                 # same, listing every test
pytest -m live --live     # real-internet checks (Wikipedia, web search, three real questions)
```

## Approach

* **Unit tests** for each module: text tools, intents (40 cases), question parsing (18 question
  shapes), reference resolution, BM25 and ranking, answer composition, HTTP error mapping,
  Wikipedia parsing, web-search error mapping, HTML extraction, the page fetcher.
* **Conversation tests** (`tests/test_engine.py`) drive the whole engine through multi-turn
  chats: pronoun follow-ups, "what about X?", possessives, "he" after a "who" question,
  ambiguity clarification by words and by number, honest unknowns, offline behaviour, fall-back
  when web search breaks, greetings combined with questions, session name memory.
* **Small-talk tests** (`tests/test_smalltalk.py`) replay Jim's first live conversation and check
  questions about PEGASUS, statements about the user, short replies and chat mode.
* **Interface tests** (`tests/test_cli.py`) run the real terminal loop with scripted input and
  check every `/command`.
* **Fakes instead of the internet** (`tests/fakes.py`): `FakeWikipedia` reuses the real lookup
  logic with fixture articles; `FakeWeb` and `FakeFetcher` return fixture results and HTML pages
  (`tests/fixtures/data.py`), including menus, cookie banners and footers to strip.
* **Live tests** (`tests/test_live.py`) are marked `live` and skipped unless `--live` is given.

## Latest results

| Date | Environment | Offline suite | Live tests |
|---|---|---|---|
| 2026-12-18 | Linux, Python 3.13.18 (development workspace) | **117 passed** | 6 skipped: not runnable, see below |
| 2026-12-18 | Jim's PC: Windows, Python 3.13.14 | not run | **5 passed, 1 failed**: Wikipedia lookup, disambiguation and all three real questions passed; `test_live_web_search` got no web results |
| 2026-12-18 | Linux, Python 3.13.18 (after web-search fixes) | **122 passed** | not runnable here |
| 2026-12-18 | Jim's PC, `--diagnose` | | Wikipedia OK; Yahoo OK; DuckDuckGo, Brave, Mojeek empty |
| 2026-12-18 | Linux, Python 3.13.18 (after small-talk fixes) | **154 passed** | not runnable here |
| 2026-12-18 | Linux, Python 3.13.18 (search only when asked) | **175 passed** | not runnable here |
| 2026-12-18 | Linux, Python 3.13.18 (talk vs. search, Jim's second chat) | **183 passed** | not runnable here |
| 2026-12-18 | Linux, Python 3.13.18 (chat slang) | **190 passed** | not runnable here |
| 2026-12-18 | Linux, Python 3.13.18 (units for quantity questions) | **194 passed** | not runnable here |
| 2026-12-18 | Jim's PC, manual chat | | "whats the mass of the sun" answered correctly with sources (Wikipedia Solar mass, CK-12) |
| 2026-12-18 | Linux, Python 3.13.18 (exponents and number agreement) | **197 passed** | not runnable here |
| 2026-12-18 | Jim's PC, manual chat | | "whats the mass of the sun" picked a fusion sentence ("600 billion kg of hydrogen"), and answers were too long |
| 2026-12-18 | Linux, Python 3.13.18 (figure near the attribute word, short answers, "more") | **209 passed** | not runnable here |
| 2026-12-18 | Jim's PC, manual chat | | Too strict: "whats the mass of the sun" said no exact figure; only Wikipedia "Sun" was read |
| 2026-12-18 | Linux, Python 3.13.18 (Wikipedia lookup for "mass of the sun", solar ↔ Sun) | **213 passed** | not runnable here; new live test `test_live_sun_mass_is_short_and_right` |

**Live status.** The first live run on Jim's Windows PC showed Wikipedia and the full question
pipeline working, but general web search returned nothing (ddgs also warned that its Bing engine
is disabled in version 9.16.1). Fixes: unavailable engines are now skipped, each engine is retried
on its own when the combined search is empty, "every engine returned nothing" is reported as an
error instead of silence, and `python -m pegasus --diagnose` shows each engine's result and error.

Earlier note: the development workspace's network The development workspace's network blocks
Wikipedia and the search engines, so the live tests could not run there. The real CLI was
started and correctly reported "I can't reach the internet right now". The Wikipedia and ddgs
code follows their documented formats (and the installed ddgs 9.16.1 source), and the offline
fixtures imitate real pages, but the first live run on a normal internet connection is still to
be done: `pytest -m live --live`, then a manual session with `python -m pegasus --debug`.
Results will be recorded here.
