"""Shared data types and the interface every search provider follows."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from urllib.parse import urlsplit, urlunsplit


@dataclass
class SearchResult:
    """One hit from a search engine: a title, a link and a short snippet."""

    title: str
    url: str
    snippet: str = ""
    provider: str = ""
    rank: int = 0


@dataclass
class Document:
    """Readable text taken from one source (a web page or an encyclopedia article).

    ``paragraphs`` keeps the order of the original page, which matters for
    ranking: facts near the top of an article are usually the most central.
    """

    url: str
    title: str
    paragraphs: list[str] = field(default_factory=list)
    provider: str = ""
    rank: int = 0
    is_snippet: bool = False        # True if the text is only a search snippet

    @property
    def domain(self) -> str:
        return domain_of(self.url)


def domain_of(url: str) -> str:
    """"https://www.Example.com/a" -> "example.com"."""
    host = urlsplit(url).netloc.lower().split("@")[-1].split(":")[0]
    return host[4:] if host.startswith("www.") else host


def canonical_url(url: str) -> str:
    """A normalised form of a URL, used to spot duplicates.

    Drops the fragment ("#section"), a trailing slash and "www.", and
    treats http and https as the same.
    """
    parts = urlsplit(url.strip())
    host = parts.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    if host.startswith("m.") and host.endswith("wikipedia.org"):
        host = host[2:]
    path = parts.path.rstrip("/") or "/"
    return urlunsplit(("https", host, path, parts.query, ""))


class SearchProvider(ABC):
    """Anything that can turn a query into a list of :class:`SearchResult`."""

    name: str = "provider"

    @abstractmethod
    def search(self, query: str, max_results: int) -> list[SearchResult]:
        """Return up to ``max_results`` results, best first.

        Must raise :class:`pegasus.errors.NetworkError` when offline, and
        :class:`pegasus.errors.SearchError` for other failures.
        """
