"""``python -m pegasus --diagnose``: check every search source and report.

Useful when answers are missing: it shows which search engines respond from
this computer, how long they take, and the exact error from each one.
"""

from __future__ import annotations

import logging
import platform
import sys
import time
from typing import TextIO

from pegasus import __version__
from pegasus.config import Config
from pegasus.errors import PegasusError
from pegasus.search.web import WebSearchProvider, installed_backends
from pegasus.search.wikipedia import WikipediaProvider

TEST_QUERY = "Eiffel Tower height"


class _ListHandler(logging.Handler):
    def __init__(self) -> None:
        super().__init__(logging.INFO)
        self.lines: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.lines.append(record.getMessage())


def run_diagnostics(config: Config | None = None, out: TextIO | None = None) -> int:
    """Print a report. Returns 0 if web search and Wikipedia work, 1 otherwise."""
    config = config or Config()
    out = out or sys.stdout

    def say(text: str = "") -> None:
        print(text, file=out, flush=True)

    try:
        from importlib.metadata import version
        ddgs_version = version("ddgs")
    except Exception:
        ddgs_version = "not installed"

    say(f"PEGASUS {__version__} diagnostics")
    say(f"Python {platform.python_version()} on {platform.system()} {platform.release()}")
    say(f"ddgs {ddgs_version}")
    available = installed_backends()
    say(f"Engines in this ddgs version: {', '.join(sorted(available)) if available else 'unknown'}")
    web = WebSearchProvider(config)
    say(f"Engines PEGASUS will use: {', '.join(web.backends) or 'none'}")
    say()

    ok_wiki = False
    start = time.monotonic()
    try:
        hits = WikipediaProvider(config).search(TEST_QUERY, 3)
        ok_wiki = bool(hits)
        say(f"[{'OK' if hits else '!!'}] Wikipedia: {len(hits)} results in {time.monotonic() - start:.1f}s")
    except PegasusError as exc:
        say(f"[!!] Wikipedia: {exc}")

    # Capture the errors ddgs logs internally for each engine.
    handler = _ListHandler()
    ddgs_logger = logging.getLogger("ddgs")
    old_level = ddgs_logger.level
    ddgs_logger.addHandler(handler)
    ddgs_logger.setLevel(logging.INFO)
    working = 0
    try:
        for backend in web.backends:
            single = Config(**{**config.__dict__, "ddgs_backends": backend})
            provider = WebSearchProvider(single)
            handler.lines.clear()
            start = time.monotonic()
            try:
                client = provider._factory(single)
                results = provider._run(client, TEST_QUERY, 5, backend)
                elapsed = time.monotonic() - start
                if results:
                    working += 1
                    say(f"[OK] {backend}: {len(results)} results in {elapsed:.1f}s (first: {results[0].url})")
                else:
                    say(f"[!!] {backend}: no results in {elapsed:.1f}s")
            except PegasusError as exc:
                say(f"[!!] {backend}: {exc}")
            for line in handler.lines[:3]:
                say(f"       ddgs says: {line[:300]}")
    finally:
        ddgs_logger.removeHandler(handler)
        ddgs_logger.setLevel(old_level)

    say()
    say(f"Summary: Wikipedia {'works' if ok_wiki else 'FAILED'}; "
        f"{working} of {len(web.backends)} web search engines work.")
    return 0 if ok_wiki and working else 1
