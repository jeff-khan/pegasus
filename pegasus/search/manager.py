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
from urllib.parse import unquote, urlparse

from pegasus.nlp.question import AnswerType, ParsedQuestion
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
            else:
                self._attribute_article(question, evidence)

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
            seen.add(key)
            # Other Wikipedia articles are read through the API (cleaner text, and polite).
            if domain_of(result.url).endswith("wikipedia.org") and self.config.use_wikipedia:
                self._add_wiki_article(_wiki_title(result.url), evidence)
                continue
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

    def _attribute_article(self, question: ParsedQuestion, evidence: Evidence) -> None:
        """For "the mass of the Sun", also read Wikipedia's best article for that whole phrase.

        The topic article ("Sun") often gives the figure only in its info box, which the API's
        plain text leaves out, while a dedicated article ("Solar mass") states it in its first
        sentence.
        """
        if not question.attribute or question.answer_type not in (
                AnswerType.NUMBER, AnswerType.DATE, AnswerType.PERSON, AnswerType.PLACE):
            return
        phrase = question.subject.strip()
        if phrase.lower().startswith("the "):
            phrase = phrase[4:]
        if " " not in phrase:
            return
        try:
            hits = self.wikipedia.search(phrase, 3)
        except PegasusError as exc:
            evidence.errors.append(f"Wikipedia ({phrase}): {exc}")
            return
        if hits:
            self._add_wiki_article(hits[0].title, evidence)

    def _add_wiki_article(self, title: str, evidence: Evidence) -> None:
        if not title or any(d.title.lower() == title.lower() for d in evidence.documents):
            return
        try:
            doc, is_disambiguation = self.wikipedia.fetch_article(title)
        except PegasusError as exc:
            evidence.errors.append(f"Wikipedia ({title}): {exc}")
            return
        if doc is not None and not is_disambiguation and doc.paragraphs and \
                not any(canonical_url(d.url) == canonical_url(doc.url) for d in evidence.documents):
            evidence.documents.append(doc)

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


def _wiki_title(url: str) -> str:
    """"https://en.wikipedia.org/wiki/Solar_mass" -> "Solar mass"."""
    path = urlparse(url).path
    if not path.startswith("/wiki/"):
        return ""
    return unquote(path[len("/wiki/"):]).replace("_", " ")

