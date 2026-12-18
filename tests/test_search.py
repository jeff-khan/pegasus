import pytest
import requests

from pegasus.config import Config
from pegasus.errors import FetchError, NetworkError, RateLimitError, SearchError
from pegasus.search.base import canonical_url, domain_of
from pegasus.search.extractor import extract_document
from pegasus.search.fetcher import PageFetcher
from pegasus.search.http import HttpClient
from pegasus.search.web import WebSearchProvider
from pegasus.search.wikipedia import LookupKind, WikipediaProvider, paragraphs_from_extract


# ---------------------------------------------------------------- helpers --
class FakeResponse:
    def __init__(self, status=200, json_data=None, text="", headers=None, body=b""):
        self.status_code = status
        self._json = json_data
        self.text = text
        self.headers = headers or {}
        self._body = body
        self.encoding = "utf-8"
        self.apparent_encoding = "utf-8"

    def json(self):
        if self._json is None:
            raise ValueError("no json")
        return self._json

    def iter_content(self, chunk_size=1):
        yield self._body

    def close(self):
        pass


class FakeSession:
    """Stands in for requests.Session: returns queued responses or raises errors."""

    def __init__(self, handler):
        self.handler = handler
        self.headers = {}
        self.calls = []

    def get(self, url, params=None, timeout=None, stream=False):
        self.calls.append((url, params))
        return self.handler(url, params)


def client(handler, **config_overrides):
    config = Config(**config_overrides)
    return HttpClient(config, session=FakeSession(handler)), config


# ------------------------------------------------------------------ http --
def test_http_connection_error_becomes_network_error_after_retry():
    def handler(url, params):
        raise requests.ConnectionError("down")
    http, _ = client(handler)
    with pytest.raises(NetworkError):
        http.get("https://example.com")
    assert len(http.session.calls) == 2          # one retry


def test_http_status_errors_become_fetch_error():
    http, _ = client(lambda u, p: FakeResponse(status=404))
    with pytest.raises(FetchError):
        http.get("https://example.com")


# ------------------------------------------------------------- base utils --
def test_canonical_url_and_domain():
    assert canonical_url("http://www.Example.com/a/#top") == "https://example.com/a"
    assert canonical_url("https://en.m.wikipedia.org/wiki/X") != ""
    assert domain_of("https://www.bbc.co.uk/news") == "bbc.co.uk"


# -------------------------------------------------------------- wikipedia --
def wiki_handler(pages):
    def handler(url, params):
        if params.get("list") == "search":
            q = params["srsearch"].lower()
            hits = [{"title": t, "snippet": f"<span class=\"searchmatch\">{t}</span> text"}
                    for t in pages if q.split()[0] in t.lower()]
            return FakeResponse(json_data={"query": {"search": hits}})
        title = params["titles"]
        page = pages.get(title)
        if page is None:
            return FakeResponse(json_data={"query": {"pages": [{"title": title, "missing": True}]}})
        extract, disamb = page
        data = {"title": title, "extract": extract, "fullurl": "https://en.wikipedia.org/wiki/" + title}
        if disamb:
            data["pageprops"] = {"disambiguation": ""}
        return FakeResponse(json_data={"query": {"pages": [data]}})
    return handler


def test_wikipedia_search_cleans_snippets():
    http, config = client(wiki_handler({"Paris": ("Paris is a city.", False)}))
    results = WikipediaProvider(config, http).search("paris", 3)
    assert results[0].title == "Paris"
    assert results[0].snippet == "Paris text"
    assert results[0].url == "https://en.wikipedia.org/wiki/Paris"


def test_wikipedia_lookup_article_and_disambiguation():
    pages = {
        "Mercury": ("Mercury may refer to many things, as listed in this disambiguation page.", True),
        "Mercury (planet)": ("Mercury is the first planet from the Sun and the smallest planet.", False),
        "Mercury (element)": ("Mercury is a chemical element with the symbol Hg and number 80.", False),
    }
    http, config = client(wiki_handler(pages))
    wiki = WikipediaProvider(config, http)
    ambiguous = wiki.lookup("Mercury")
    assert ambiguous.kind == LookupKind.DISAMBIGUATION
    assert ambiguous.options == ["Mercury (planet)", "Mercury (element)"]
    article = wiki.lookup("Mercury (planet)")
    assert article.kind == LookupKind.ARTICLE
    assert article.document.paragraphs[0].startswith("Mercury is the first planet")


def test_wikipedia_not_found_and_errors():
    http, config = client(wiki_handler({}))
    assert WikipediaProvider(config, http).lookup("zzzz").kind == LookupKind.NOT_FOUND
    http, config = client(lambda u, p: FakeResponse(status=500))
    with pytest.raises(SearchError):
        WikipediaProvider(config, http).search("x", 3)


def test_paragraphs_from_extract_drops_headings_and_back_matter():
    extract = ("Paris is the capital of France and its largest city by population.\n\nHistory\n"
               "The city was founded in the 3rd century BC by a Celtic people called the Parisii.\n"
               "See also\nList of cities in France, which is a long list of related article links.")
    assert paragraphs_from_extract(extract) == [
        "Paris is the capital of France and its largest city by population.",
        "The city was founded in the 3rd century BC by a Celtic people called the Parisii."]


# -------------------------------------------------------------------- web --
ENGINES = {"duckduckgo", "brave", "mojeek", "yahoo", "google", "grokipedia"}


class FakeDDGS:
    """Answers per backend string: a list of results, or an exception to raise."""

    def __init__(self, answers):
        self.answers = answers
        self.calls = []

    def text(self, query, **kwargs):
        backend = kwargs["backend"]
        self.calls.append(backend)
        answer = self.answers.get(backend, self.answers.get("*", []))
        if isinstance(answer, Exception):
            raise answer
        return answer


def provider(answers, available=ENGINES, **config):
    fake = FakeDDGS(answers)
    return WebSearchProvider(Config(**config), client_factory=lambda c: fake, available=available), fake


def test_web_search_maps_results_and_skips_bad_urls():
    web, fake = provider({"*": [{"title": "A", "href": "https://a.com", "body": "Alpha"},
                                {"title": "B", "href": "javascript:void(0)", "body": "bad"}]})
    results = web.search("q", 5)
    assert [(r.title, r.url, r.snippet) for r in results] == [("A", "https://a.com", "Alpha")]
    assert fake.calls == ["yahoo, duckduckgo, brave, mojeek"]


def test_web_search_skips_uninstalled_and_forbidden_engines():
    web, _ = provider({}, available={"duckduckgo", "yahoo", "google"},
                      ddgs_backends="bing, duckduckgo, google, startpage, yahoo")
    assert web.backends == ["duckduckgo", "yahoo"]          # bing missing; google/startpage never used


def test_web_search_tries_engines_one_by_one_when_combined_search_is_empty():
    from ddgs.exceptions import DDGSException
    web, fake = provider({"yahoo, duckduckgo, brave, mojeek": DDGSException("No results found."),
                          "duckduckgo": [], "brave": DDGSException("Connection reset"),
                          "mojeek": [{"title": "M", "href": "https://m.com", "body": "found"}]})
    results = web.search("q", 5)
    assert results[0].url == "https://m.com"
    assert fake.calls[1:] == ["yahoo", "duckduckgo", "brave", "mojeek"]
    assert web.last_errors["duckduckgo"] == "no results"
    assert "Connection reset" in web.last_errors["brave"]


def test_web_search_all_engines_empty_is_an_error_not_silence():
    web, _ = provider({"*": []})
    with pytest.raises(SearchError, match="no results"):
        web.search("q", 5)


@pytest.mark.parametrize("error,expected", [
    ("RatelimitException", RateLimitError),
    ("TimeoutException", NetworkError),
])
def test_web_search_maps_ddgs_errors(error, expected):
    from ddgs import exceptions
    web, _ = provider({"*": getattr(exceptions, error)("boom")})
    with pytest.raises(expected):
        web.search("q", 5)


def test_web_search_generic_and_network_errors():
    from ddgs.exceptions import DDGSException
    web, _ = provider({"*": DDGSException("weird")})
    with pytest.raises(SearchError):
        web.search("q", 5)
    web, _ = provider({"*": DDGSException("Connection refused")})
    with pytest.raises(NetworkError):
        web.search("q", 5)


def test_web_search_with_no_usable_engines():
    web, _ = provider({}, available={"google"})
    with pytest.raises(SearchError):
        web.search("q", 5)


# -------------------------------------------------------------- extractor --
def test_extractor_removes_menus_cookies_and_footers():
    html = """<html><head><title>T</title></head><body>
      <nav><p>Home About Contact Products Services Blog Careers</p></nav>
      <div class="cookie-notice"><p>We use cookies to give you the best experience on this site.</p></div>
      <article><p>The real article text is here and it is long enough to keep[1].</p>
      <ul><li><a href="/x">A list item that is only a link to another page somewhere</a></li></ul></article>
      <footer><p>Copyright 2024 Example Corporation, all rights reserved worldwide.</p></footer>
    </body></html>"""
    doc = extract_document(html, "https://example.com/a")
    assert doc.title == "T"
    assert doc.paragraphs == ["The real article text is here and it is long enough to keep."]


# ---------------------------------------------------------------- fetcher --
def test_fetcher_skips_files_and_social_sites():
    assert PageFetcher.should_skip("https://x.com/report.pdf")
    assert PageFetcher.should_skip("https://www.youtube.com/watch?v=1")
    assert not PageFetcher.should_skip("https://example.com/article")


def test_fetcher_respects_robots_and_content_type_and_caches():
    def handler(url, params):
        if url.endswith("/robots.txt"):
            return FakeResponse(text="User-agent: *\nDisallow: /private\n")
        if url.endswith("/image"):
            return FakeResponse(headers={"Content-Type": "image/png"})
        return FakeResponse(headers={"Content-Type": "text/html; charset=utf-8"}, body=b"<p>hello</p>")
    http, config = client(handler)
    fetcher = PageFetcher(config, http)
    with pytest.raises(FetchError):
        fetcher.fetch("https://site.com/private/page")
    with pytest.raises(FetchError):
        fetcher.fetch("https://site.com/image")
    assert fetcher.fetch("https://site.com/ok") == "<p>hello</p>"
    calls = len(http.session.calls)
    fetcher.fetch("https://site.com/ok")
    assert len(http.session.calls) == calls             # served from cache
