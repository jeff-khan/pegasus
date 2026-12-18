"""Fake search components so tests run offline and give the same result every time."""

from __future__ import annotations

import random

from pegasus.config import Config
from pegasus.engine import Pegasus
from pegasus.errors import FetchError, NetworkError, SearchError
from pegasus.search.base import Document, SearchProvider, SearchResult
from pegasus.search.fetcher import PageFetcher
from pegasus.search.manager import SearchManager
from pegasus.search.wikipedia import WikipediaProvider, article_url
from tests.fixtures import data


class FakeWikipedia(WikipediaProvider):
    """Real ``lookup`` logic, fake ``search``/``fetch_article`` backed by fixture data."""

    def __init__(self, config: Config, offline: bool = False) -> None:
        super().__init__(config)
        self.offline = offline
        self.lookups: list[str] = []

    def search(self, query: str, max_results: int) -> list[SearchResult]:
        if self.offline:
            raise NetworkError("offline (fake)")
        self.lookups.append(query)
        q = query.lower()
        titles = [t for t in data.ARTICLES if t.lower().split(" (")[0] in q or q in t.lower()]
        target = data.REDIRECTS.get(q)
        if target and target not in titles:
            titles.insert(0, target)
        titles.sort(key=lambda t: (t.lower() != q, "(" in t))
        return [SearchResult(t, article_url(t), "", "wikipedia", i) for i, t in enumerate(titles[:max_results])]

    def fetch_article(self, title: str):
        title = data.REDIRECTS.get(title.lower(), title)
        for known, (paragraphs, disamb) in data.ARTICLES.items():
            if known.lower() == title.lower():
                return Document(article_url(known), known, list(paragraphs), "wikipedia"), disamb
        return None, False


class FakeWeb(SearchProvider):
    name = "web"

    def __init__(self, offline: bool = False, broken: bool = False) -> None:
        self.offline = offline
        self.broken = broken
        self.queries: list[str] = []

    def search(self, query: str, max_results: int) -> list[SearchResult]:
        if self.offline:
            raise NetworkError("offline (fake)")
        if self.broken:
            raise SearchError("engine returned garbage (fake)")
        self.queries.append(query)
        q = query.lower()
        results: list[SearchResult] = []
        for key, items in data.WEB_RESULTS.items():
            if key in q:
                for title, url, snippet in items:
                    results.append(SearchResult(title, url, snippet, self.name, len(results)))
        return results[:max_results]


class FakeFetcher(PageFetcher):
    def __init__(self, config: Config) -> None:
        super().__init__(config)
        self.fetched: list[str] = []

    def fetch(self, url: str) -> str:
        self.fetched.append(url)
        if url not in data.PAGES:
            raise FetchError(f"404 (fake) {url}")
        return data.PAGES[url]


def make_bot(offline: bool = False, web_broken: bool = False, seed: int = 1,
             auto_search: bool = True) -> Pegasus:
    """A bot wired to fake search. ``auto_search=True`` searches every question straight away
    (most tests check search behaviour); ``False`` is PEGASUS's real default."""
    config = Config(auto_search=auto_search)
    manager = SearchManager(config, wikipedia=FakeWikipedia(config, offline=offline),
                            web=FakeWeb(offline=offline, broken=web_broken), fetcher=FakeFetcher(config))
    return Pegasus(config, search=manager, rng=random.Random(seed))
