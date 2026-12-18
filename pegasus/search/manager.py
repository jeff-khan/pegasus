"""Gathers evidence for a question from all sources.

Flow for one question:

1. Ask Wikipedia for the topic's article (reliable, free, official API).
   If the topic is ambiguous ("Mercury"), report the options.
2. Ask the web search engines (through ddgs) for the full question.
3. Download and read the top few web pages in parallel.
4. Return everything as :class:`Evidence`. Search snippets are kept too,
   so there is still something to work with if pages cannot be opened.

If *every* source fails because of the network, raise ``NetworkError`` so
the chat layer can tell the user they appear to be offline.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from pegasus.config import Config
from pegasus.errors import FetchError, NetworkError, PegasusError, SearchError
from pegasus.nlp.question import ParsedQuestion
from pegasus.search.base import Document, SearchResult, canonical_url, domain_of
from pegasus.search.extractor import extract_document
from pegasus.search.fetcher import PageFetcher
from pegasus.search.web import WebSearchProvider
from pegasus.search.wikipedia import LookupKind, WikiLookup, WikipediaProvider


@dataclass
class Evidence:
    """Everything found for one question."""

    documents: list[Document] = field(default_factory=list)
    results: list[SearchResult] = field(default_factory=list)
    wiki: WikiLookup | None = None
    errors: list[str] = field(default_factory=list)

    @property
    def ambiguous(self) -> bool:
        return self.wiki is not None and self.wiki.kind == LookupKind.DISAMBIGUATION


class SearchManager:
    """Coordinates the providers. Providers can be replaced (e.g. fakes in tests)."""

    def __init__(self, config: Config, wikipedia: WikipediaProvider | None = None,
                 web: WebSearchProvider | None = None, fetcher: PageFetcher | None = None) -> None:
        self.config = config
        self.wikipedia = wikipedia or WikipediaProvider(config)
        self.web = web or WebSearchProvider(config)
        self.fetcher = fetcher or PageFetcher(config)

    # -------------------------------------------------------------------
    def gather(self, question: ParsedQuestion, topic: str | None = None,
               allow_ambiguity: bool = True) -> Evidence:
        """Collect evidence for ``question``.

        ``topic`` overrides the Wikipedia topic (used after the user picks
        one meaning of an ambiguous word). ``allow_ambiguity`` False means
        "do not stop to ask, just answer".
        """
        evidence = Evidence()
        network_failures = 0
        attempts = 0

        # 1. Wikipedia --------------------------------------------------
        if self.config.use_wikipedia:
            attempts += 1
            try:
                lookup = self.wikipedia.lookup(topic or question.topic_query)
                evidence.wiki = lookup
                if lookup.kind == LookupKind.DISAMBIGUATION and allow_ambiguity and lookup.options:
                    return evidence           # ask the user before searching further
                if lookup.kind == LookupKind.ARTICLE and lookup.document:
                    evidence.documents.append(lookup.document)
            except NetworkError as exc:
                network_failures += 1
                evidence.errors.append(f"Wikipedia: {exc}")
            except PegasusError as exc:
                evidence.errors.append(f"Wikipedia: {exc}")

        # 2. Web search ---------------------------------------------------
        if self.config.use_web:
            attempts += 1
            query = question.search_query
            if topic and topic.lower() not in query.lower():
                query = f"{query} {topic}"
            try:
                evidence.results = self.web.search(query, self.config.max_web_results)
            except NetworkError as exc:
                network_failures += 1
                evidence.errors.append(f"Web search: {exc}")
            except SearchError as exc:
                evidence.errors.append(f"Web search: {exc}")

        if attempts and network_failures == attempts:
            raise NetworkError("; ".join(evidence.errors))

        # 3. Read the top pages -------------------------------------------
        seen = {canonical_url(d.url) for d in evidence.documents}
        to_fetch: list[SearchResult] = []
        for result in evidence.results:
            key = canonical_url(result.url)
            if key in seen or PageFetcher.should_skip(result.url):
                continue
            # The Wikipedia article was already read through the API.
            if domain_of(result.url).endswith("wikipedia.org") and evidence.documents:
                continue
            seen.add(key)
            to_fetch.append(result)
            if len(to_fetch) >= self.config.pages_to_read:
                break

        evidence.documents.extend(self._fetch_all(to_fetch, evidence))

        # 4. Snippets as a fallback source of sentences ----------------------
        for result in evidence.results:
            if result.snippet:
                evidence.documents.append(Document(
                    url=result.url, title=result.title, paragraphs=[result.snippet],
                    provider=result.provider, rank=result.rank, is_snippet=True))
        return evidence

    def _fetch_one(self, result: SearchResult) -> Document:
        html = self.fetcher.fetch(result.url)
        doc = extract_document(html, result.url, provider=result.provider, rank=result.rank)
        if result.title and (not doc.title or doc.title == result.url):
            doc.title = result.title
        return doc

    def _fetch_all(self, results: list[SearchResult], evidence: Evidence) -> list[Document]:
        if not results:
            return []
        documents: list[Document] = []
        with ThreadPoolExecutor(max_workers=min(4, len(results))) as pool:
            futures = [(r, pool.submit(self._fetch_one, r)) for r in results]
            for result, future in futures:
                try:
                    doc = future.result()
                except (FetchError, NetworkError) as exc:
                    evidence.errors.append(f"Page {result.url}: {exc}")
                    continue
                except Exception as exc:  # a broken page must never crash the chat
                    evidence.errors.append(f"Page {result.url}: unexpected {type(exc).__name__}: {exc}")
                    continue
                if doc.paragraphs:
                    documents.append(doc)
        return documents
