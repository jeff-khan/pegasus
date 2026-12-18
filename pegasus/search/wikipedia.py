"""Wikipedia client using the official, free MediaWiki Action API.

Two calls are used:

* ``list=search`` finds article titles matching a query.
* ``prop=extracts`` returns an article as plain text (no HTML to parse),
  plus ``pageprops`` which tells us if the page is a disambiguation page
  (a page listing several meanings of a word, like "Mercury").

API documentation: https://www.mediawiki.org/wiki/API:Main_page
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum

from pegasus.config import Config
from pegasus.errors import FetchError, SearchError
from pegasus.search.base import Document, SearchProvider, SearchResult
from pegasus.search.http import HttpClient

API_URL = "https://en.wikipedia.org/w/api.php"
ARTICLE_URL = "https://en.wikipedia.org/wiki/"

# Sections after which an article is mostly lists and references.
_END_SECTIONS = re.compile(
    r"^(?:See also|References|External links|Notes|Further reading|Bibliography|"
    r"Sources|Citations|Footnotes)\s*$",
    re.IGNORECASE,
)
_TAGS = re.compile(r"<[^>]+>")
_MAX_ARTICLE_CHARS = 30_000


class LookupKind(Enum):
    ARTICLE = "article"
    DISAMBIGUATION = "disambiguation"
    NOT_FOUND = "not_found"


@dataclass
class WikiLookup:
    """Result of looking up a topic on Wikipedia."""

    kind: LookupKind
    document: Document | None = None
    options: list[str] = field(default_factory=list)    # for DISAMBIGUATION
    description: str = ""


def article_url(title: str) -> str:
    return ARTICLE_URL + title.replace(" ", "_")


def clean_snippet(html: str) -> str:
    """Search snippets contain <span> highlight tags: remove them."""
    text = _TAGS.sub("", html or "")
    return text.replace("&quot;", '"').replace("&amp;", "&").replace("&#039;", "'").strip()


def paragraphs_from_extract(extract: str) -> list[str]:
    """Split a plain-text extract into paragraphs, dropping headings and back matter."""
    paragraphs: list[str] = []
    for line in (extract or "")[:_MAX_ARTICLE_CHARS].split("\n"):
        line = line.strip()
        if not line:
            continue
        line = re.sub(r"^=+\s*(.*?)\s*=+$", r"\1", line)
        if _END_SECTIONS.match(line):
            break
        # Headings are short and do not end with sentence punctuation.
        if len(line) < 60 and not line.endswith((".", "!", "?", ":")):
            continue
        paragraphs.append(line)
    return paragraphs


class WikipediaProvider(SearchProvider):
    """Search and read English Wikipedia."""

    name = "wikipedia"

    def __init__(self, config: Config, http: HttpClient | None = None) -> None:
        self.config = config
        self.http = http or HttpClient(config)

    def _query(self, params: dict) -> dict:
        base = {"action": "query", "format": "json", "formatversion": "2"}
        try:
            return self.http.get_json(API_URL, {**base, **params})
        except FetchError as exc:
            raise SearchError(str(exc)) from exc

    def search(self, query: str, max_results: int) -> list[SearchResult]:
        data = self._query({"list": "search", "srsearch": query, "srlimit": str(max_results),
                            "srprop": "snippet"})
        hits = data.get("query", {}).get("search", [])
        return [
            SearchResult(title=h["title"], url=article_url(h["title"]),
                         snippet=clean_snippet(h.get("snippet", "")), provider=self.name, rank=i)
            for i, h in enumerate(hits)
        ]

    def fetch_article(self, title: str) -> tuple[Document | None, bool]:
        """Return (document, is_disambiguation) for an exact title, following redirects."""
        data = self._query({
            "prop": "extracts|pageprops|info", "titles": title, "redirects": "1",
            "explaintext": "1", "exsectionformat": "plain", "inprop": "url",
            "ppprop": "disambiguation",
        })
        pages = data.get("query", {}).get("pages", [])
        if not pages or pages[0].get("missing"):
            return None, False
        page = pages[0]
        is_disambiguation = "disambiguation" in page.get("pageprops", {})
        doc = Document(
            url=page.get("fullurl") or article_url(page["title"]),
            title=page["title"],
            paragraphs=paragraphs_from_extract(page.get("extract", "")),
            provider=self.name,
        )
        return doc, is_disambiguation

    def lookup(self, topic: str) -> WikiLookup:
        """Find the best article for ``topic``.

        If the best match is a disambiguation page, return the other search
        hits as options so PEGASUS can ask the user which one they mean.
        """
        hits = self.search(topic, max(self.config.max_wikipedia_results, 6))
        if not hits:
            return WikiLookup(LookupKind.NOT_FOUND)
        # Try the exact topic first (it may redirect to the right article).
        doc, is_disambiguation = self.fetch_article(topic)
        if doc is None:
            doc, is_disambiguation = self.fetch_article(hits[0].title)
        if doc is None:
            return WikiLookup(LookupKind.NOT_FOUND)
        if is_disambiguation:
            # Only ask "which one?" when the disambiguation page is really about this topic.
            page_topic = doc.title.lower().replace(" (disambiguation)", "")
            if page_topic != topic.lower().strip():
                return WikiLookup(LookupKind.NOT_FOUND)
            options = [h.title for h in hits
                       if h.title.lower() != doc.title.lower() and "(disambiguation)" not in h.title.lower()]
            return WikiLookup(LookupKind.DISAMBIGUATION, document=doc, options=options[:5])
        return WikiLookup(LookupKind.ARTICLE, document=doc)
