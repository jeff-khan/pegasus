"""General web search through the ``ddgs`` library.

``ddgs`` is a free, open-source (MIT) Python library that queries several
public search engines (DuckDuckGo, Brave, Mojeek, Yahoo...) and merges their
results. It needs no API key. It is not an official API, so engines may
occasionally block, rate-limit or change their pages.

To cope with that, PEGASUS:

1. only asks for engines that the installed ddgs version actually offers
   (engines come and go between versions);
2. first asks all chosen engines together (fastest);
3. if that returns nothing, asks each engine on its own, one after another,
   and keeps the first results it gets. The reason each engine failed is
   stored in ``last_errors`` so ``python -m pegasus --diagnose`` and the
   ``/debug`` output can show it.
"""

from __future__ import annotations

from typing import Any, Callable

from pegasus.config import Config
from pegasus.errors import NetworkError, RateLimitError, SearchError
from pegasus.search.base import SearchProvider, SearchResult

_NETWORK_HINTS = ("timed out", "timeout", "connection", "connect", "dns", "resolve", "network",
                  "unreachable", "proxy", "ssl", "tls")
# Engines PEGASUS must never use, even if they are configured by mistake.
BLOCKED_BACKENDS = {"google", "startpage", "grokipedia", "auto", "all"}


def _default_client_factory(config: Config) -> Any:
    from ddgs import DDGS  # imported lazily so tests run even without ddgs installed

    return DDGS(timeout=int(config.search_timeout))


def installed_backends() -> set[str] | None:
    """Names of the text-search engines the installed ddgs offers (None if unknown)."""
    try:
        from ddgs.engines import ENGINES
    except Exception:
        return None
    return set(ENGINES.get("text", {}))


class WebSearchProvider(SearchProvider):
    """Search provider backed by ddgs."""

    name = "web"

    def __init__(self, config: Config, client_factory: Callable[[Config], Any] | None = None,
                 available: set[str] | None = None) -> None:
        self.config = config
        self._factory = client_factory or _default_client_factory
        self._available = available if available is not None else installed_backends()
        self.last_errors: dict[str, str] = {}

    @property
    def backends(self) -> list[str]:
        """Configured engines that are allowed and installed, in preference order."""
        wanted = [b.strip().lower() for b in self.config.ddgs_backends.split(",") if b.strip()]
        allowed = [b for b in wanted if b not in BLOCKED_BACKENDS]
        if self._available is not None:
            allowed = [b for b in allowed if b in self._available]
        return allowed

    # ------------------------------------------------------------------
    def _run(self, client: Any, query: str, max_results: int, backend: str) -> list[SearchResult]:
        """One ddgs call, with its errors turned into PEGASUS errors."""
        try:
            from ddgs.exceptions import DDGSException, RatelimitException, TimeoutException
        except ImportError:  # pragma: no cover - only when ddgs is missing
            DDGSException = RatelimitException = TimeoutException = ()  # type: ignore[assignment]
        try:
            raw = client.text(query, region=self.config.ddgs_region, safesearch="moderate",
                              max_results=max_results, backend=backend)
        except RatelimitException as exc:  # type: ignore[misc]
            raise RateLimitError(f"rate limited: {exc}") from exc
        except TimeoutException as exc:  # type: ignore[misc]
            raise NetworkError(f"timed out: {exc}") from exc
        except DDGSException as exc:  # type: ignore[misc]
            message = str(exc).lower()
            if "no results" in message:
                return []
            if any(hint in message for hint in _NETWORK_HINTS):
                raise NetworkError(f"could not connect: {exc}") from exc
            raise SearchError(f"failed: {exc}") from exc
        except OSError as exc:
            raise NetworkError(f"could not connect: {exc}") from exc

        results: list[SearchResult] = []
        for item in raw or []:
            url = item.get("href") or item.get("url") or ""
            if not url.startswith(("http://", "https://")):
                continue
            results.append(SearchResult(title=item.get("title", "").strip(), url=url,
                                        snippet=item.get("body", "").strip(), provider=self.name,
                                        rank=len(results)))
        return results

    def search(self, query: str, max_results: int) -> list[SearchResult]:
        self.last_errors = {}
        backends = self.backends
        if not backends:
            raise SearchError("none of the configured search engines are available in this ddgs version")
        client = self._factory(self.config)

        # 1. All engines together.
        combined = ", ".join(backends)
        try:
            results = self._run(client, query, max_results, combined)
            if results:
                return results
            self.last_errors["all engines"] = "no results"
        except (NetworkError, RateLimitError, SearchError) as exc:
            self.last_errors["all engines"] = str(exc)

        # 2. One engine at a time.
        for backend in backends:
            try:
                results = self._run(client, query, max_results, backend)
            except (NetworkError, RateLimitError, SearchError) as exc:
                self.last_errors[backend] = str(exc)
                continue
            if results:
                return results
            self.last_errors[backend] = "no results"

        # 3. Nothing worked: explain why.
        errors = [e for k, e in self.last_errors.items() if k != "all engines"]
        summary = "; ".join(f"{k}: {v}" for k, v in self.last_errors.items())
        if errors and all(any(h in e.lower() for h in _NETWORK_HINTS) for e in errors):
            raise NetworkError(f"Web search could not connect ({summary})")
        if errors and all(e.startswith("rate limited") for e in errors):
            raise RateLimitError(f"Search engines are rate limiting us ({summary})")
        if errors and all(e == "no results" for e in errors):
            # Every engine returning nothing usually means they are blocking us
            # (or answering too slowly), not that the web has no pages on it.
            raise SearchError(f"every search engine returned no results ({summary})")
        raise SearchError(f"Web search failed ({summary})")
