# Python concepts used in PEGASUS

Each concept is explained briefly with an example taken from the project, so you can find it
in the real code.

## Modules and packages

A **module** is one `.py` file. A **package** is a folder of modules with an `__init__.py`
file. `from pegasus.nlp.text import tokenize` means: in package `pegasus`, sub-package `nlp`,
module `text`, take the name `tokenize`.

`pegasus/__main__.py` is what runs when you type `python -m pegasus`.

## `if __name__ == "__main__":`

Every module has a variable `__name__`. It equals `"__main__"` only when that file is the one
being run, not when it is imported. `cli/app.py` uses it so the file can be run directly but
also imported by tests without starting the chat.

## Type hints

`def tokenize(text: str) -> list[str]:` says the function takes a string and returns a list of
strings. Python does not enforce hints at runtime; they document the code and let editors catch
mistakes. `str | None` means "a string or None". `from __future__ import annotations` (top of
most files) lets these newer hint styles work on Python 3.10 and avoids evaluating hints at
import time.

`TYPE_CHECKING` (in `context/session.py`) is `False` when the program runs and `True` only for
type-checking tools, so imports inside `if TYPE_CHECKING:` are used for hints without creating
circular imports.

## Dataclasses

`@dataclass` writes `__init__`, `__repr__` and `__eq__` for you from the field list:

```python
@dataclass
class Source:
    number: int
    title: str
    url: str
```

`Source(1, "Eiffel Tower", "https://...")` now just works. For mutable defaults (lists, dicts)
you must use `field(default_factory=list)`, because a plain `[]` default would be *shared* by
every object (see `Response.sources`). `@property` turns a method into a computed attribute
(`Document.domain`, `ParsedQuestion.search_query`).

## Enums

`class Intent(Enum): GREETING = "greeting" ...` defines a fixed set of named values.
Comparing `intent == Intent.GREETING` is safer than comparing strings, because a typo in the
name raises an error instead of silently never matching.

## Classes, inheritance and abstract base classes

`class SessionMemory(MemoryStore)` means SessionMemory *inherits from* MemoryStore.
`MemoryStore` is an **abstract base class** (`ABC`): its methods are marked
`@abstractmethod`, so you cannot create a MemoryStore directly, and any subclass must implement
every method. This is how PEGASUS defines *interfaces*: `SearchProvider` and `MemoryStore` say
what a provider/store must be able to do, without saying how. Tests use the same idea with
`FakeWikipedia(WikipediaProvider)`, which inherits the real `lookup` logic but overrides the
parts that would use the network.

`super().__init__(config)` calls the parent class's constructor.

## Regular expressions (`re`)

A small language for text patterns, used everywhere in `nlp/`.

| Pattern | Meaning |
|---|---|
| `^` / `$` | start / end of the text |
| `\b` | a word boundary |
| `\s+` | one or more whitespace characters |
| `[A-Za-z0-9]+` | one or more letters or digits |
| `(?:...)` | a group that is not captured |
| `(?P<rest>.+)` | a captured group named "rest" |
| `a|b` | a or b |
| `?` after a group | optional |
| `(?![\w'])` | "not followed by a letter or apostrophe" (lookahead) |

`re.compile` prepares a pattern once for reuse; `re.IGNORECASE` ignores case;
`pattern.match(text)` only matches at the start; `search` anywhere; `findall` returns every
match; `sub` replaces.

## Comprehensions

`[t.lower() for t in tokens]` builds a list in one expression. With a condition:
`[stem(t) for t in tokens if t not in STOPWORDS]`. Set comprehensions use `{...}` and dict
comprehensions `{key: value for ...}` (see the IDF table in `bm25.py`).

## Sets and frozensets

A set holds unique items and answers `x in s` very quickly. `a & b` is the intersection
(items in both), `a | b` the union, `a - b` the difference, `a <= b` "a is a subset of b".
These are used for term overlap and Jaccard similarity: `len(a & b) / len(a | b)`. A
`frozenset` cannot be changed after creation, which suits constant word lists.

## `collections.Counter` and `deque`

`Counter(["a", "b", "a"])` counts items: `{"a": 2, "b": 1}`. BM25 uses it for term frequencies.
`deque(maxlen=50)` is a list-like queue that automatically drops the oldest item when full;
the session history uses it so memory never grows without limit.

## Exceptions

`raise NetworkError("...")` signals a problem; `try: ... except NetworkError: ...` handles it.
PEGASUS defines its own hierarchy in `errors.py` (`NetworkError`, `SearchError`,
`RateLimitError`, `FetchError`, all subclasses of `PegasusError`), so each layer can catch
exactly what it can deal with. `raise X from exc` keeps the original error attached for
debugging.

## Context managers (`with`)

`with ThreadPoolExecutor(...) as pool:` guarantees clean-up (here, waiting for and closing
worker threads) even if an error happens inside the block.

## Threads (`concurrent.futures.ThreadPoolExecutor`)

Downloading a page mostly means *waiting* for the network. `search/manager.py` submits up to
four downloads to a thread pool so they wait at the same time; `pool.submit(fn, arg)` returns
a *future*, and `future.result()` gives the value or raises the error from that thread.

## Closures and inner functions

In `compose_answer`, the inner function `number_for(c)` uses the `numbers` dict and `sources`
list from the outer function. It can change them because they are mutable objects.

## `random.Random(seed)`

A random-number generator with its own state. The personality picks phrasings randomly, but
tests create `Random(1)` so the same phrasings come out every time.

## The `requests` library

`session.get(url, params=..., timeout=(5, 10))` downloads a URL; `params` are added as
`?key=value`. `timeout` is (connect seconds, read seconds), so a dead site can't freeze
PEGASUS. `stream=True` plus `iter_content` reads a page in chunks so a huge page can be cut off.

## BeautifulSoup

`BeautifulSoup(html, "lxml")` turns HTML into a tree you can search: `soup.find("article")`,
`soup.find_all(["p", "li"])`, `tag.get_text(" ")`, `tag.decompose()` (delete).

## argparse

`cli/app.py: build_parser` defines command-line options (`--debug`, `--no-color` ...);
`parse_args` reads them into an object with attributes (`args.debug`).

## pytest

Test files are named `test_*.py`, and test functions `test_*`. `assert` checks a condition.
`@pytest.mark.parametrize` runs one test with many inputs (see `tests/test_intent.py`).
`pytest.raises(NetworkError)` checks that an error is raised. `conftest.py` adds the `--live`
option. Fakes (`tests/fakes.py`) replace network parts so tests are fast and repeatable.
