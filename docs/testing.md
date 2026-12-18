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

**Not yet verified against the real internet.** The development workspace's network blocks
Wikipedia and the search engines, so the live tests could not run there. The real CLI was
started and correctly reported "I can't reach the internet right now". The Wikipedia and ddgs
code follows their documented formats (and the installed ddgs 9.16.1 source), and the offline
fixtures imitate real pages, but the first live run on a normal internet connection is still to
be done: `pytest -m live --live`, then a manual session with `python -m pegasus --debug`.
Results will be recorded here.
