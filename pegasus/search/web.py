"""General web search through the ``ddgs`` library.

``ddgs`` is a free, open-source (MIT) Python library that queries several
public search engines (DuckDuckGo, Bing, Brave, Mojeek, Yahoo...) and merges
their results. It needs no API key. It is not an official API, so engines
may occasionally block or rate-limit it; PEGASUS treats that as a normal
failure and falls back to its other sources.
"""

from __future__ import annotations

from typing import Any, Callable

from pegasus.config import Config
from pegasus.errors import NetworkError, RateLimitError, SearchError
from pegasus.search.base import SearchProvider, SearchResult

_NETWORK_HINTS = ("timed out", "timeout", "connection", "connect", "dns", "resolve", "network",
                  "unreachable", "proxy", "ssl", "tls")


def _default_client_factory(config: Config) -> Any:
    from ddgs import DDGS  # imported lazily so tests run even without ddgs installed

    return DDGS(timeout=int(config.read_timeout))


class WebSearchProvider(SearchProvider):
    """Search provider backed by ddgs."""

    name = "web"

    def __init__(self, config: Config, client_factory: Callable[[Config], Any] | None = None) -> None:
        self.config = config
        self._factory = client_factory or _default_client_factory

    def search(self, query: str, max_results: int) -> list[SearchResult]:
        try:
            from ddgs.exceptions import DDGSException, RatelimitException, TimeoutException
        except ImportError:  # pragma: no cover - only when ddgs is missing
            DDGSException = RatelimitException = TimeoutException = ()  # type: ignore[assignment]

        try:
            client = self._factory(self.config)
            raw = client.text(query, region=self.config.ddgs_region, safesearch="moderate",
                              max_results=max_results, backend=self.config.ddgs_backends)
        except RatelimitException as exc:  # type: ignore[misc]
            raise RateLimitError(f"Search engines are rate limiting us: {exc}") from exc
        except TimeoutException as exc:  # type: ignore[misc]
            raise NetworkError(f"Web search timed out: {exc}") from exc
        except DDGSException as exc:  # type: ignore[misc]
            message = str(exc).lower()
            if "no results" in message:
                return []
            if any(hint in message for hint in _NETWORK_HINTS):
                raise NetworkError(f"Web search could not connect: {exc}") from exc
            raise SearchError(f"Web search failed: {exc}") from exc
        except OSError as exc:
            raise NetworkError(f"Web search could not connect: {exc}") from exc

        results: list[SearchResult] = []
        for i, item in enumerate(raw or []):
            url = item.get("href") or item.get("url") or ""
            if not url.startswith(("http://", "https://")):
                continue
            results.append(SearchResult(title=item.get("title", "").strip(), url=url,
                                        snippet=item.get("body", "").strip(), provider=self.name, rank=i))
        return results
