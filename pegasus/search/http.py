"""A small HTTP helper shared by the Wikipedia client and the page fetcher.

It turns the many low-level exceptions of the ``requests`` library into our
own clear :mod:`pegasus.errors` types, and applies timeouts and a polite
User-Agent to every request.
"""

from __future__ import annotations

import requests

from pegasus.config import Config
from pegasus.errors import FetchError, NetworkError


class HttpClient:
    """Wraps a ``requests.Session`` with PEGASUS's settings."""

    def __init__(self, config: Config, session: requests.Session | None = None) -> None:
        self.config = config
        self.session = session or requests.Session()
        self.session.headers.update({
            "User-Agent": config.user_agent,
            "Accept-Language": "en;q=1.0",
        })

    @property
    def timeout(self) -> tuple[float, float]:
        return (self.config.connect_timeout, self.config.read_timeout)

    def get(self, url: str, *, params: dict | None = None, stream: bool = False) -> requests.Response:
        """GET a URL, retrying once on connection problems.

        Raises ``NetworkError`` if the network itself fails, ``FetchError``
        for HTTP errors such as 404 or 500.
        """
        last_error: Exception | None = None
        for _attempt in range(self.config.retries + 1):
            try:
                response = self.session.get(url, params=params, timeout=self.timeout, stream=stream)
            except (requests.ConnectionError, requests.Timeout) as exc:
                last_error = exc
                continue
            except requests.RequestException as exc:
                raise FetchError(f"Request failed for {url}: {exc}") from exc
            if response.status_code == 429:
                raise FetchError(f"Rate limited by {url}")
            if response.status_code >= 400:
                raise FetchError(f"HTTP {response.status_code} for {url}")
            return response
        raise NetworkError(f"Could not reach {url}: {last_error}")

    def get_json(self, url: str, params: dict) -> dict:
        response = self.get(url, params=params)
        try:
            return response.json()
        except ValueError as exc:
            raise FetchError(f"Invalid JSON from {url}") from exc
