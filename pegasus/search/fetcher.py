"""Download web pages politely: timeouts, size limits, robots.txt, caching."""

from __future__ import annotations

import urllib.robotparser
from urllib.parse import urlsplit

from pegasus.config import Config
from pegasus.errors import FetchError, NetworkError
from pegasus.search.http import HttpClient

SKIP_EXTENSIONS = (".pdf", ".doc", ".docx", ".ppt", ".pptx", ".xls", ".xlsx", ".zip", ".mp4",
                   ".mp3", ".jpg", ".jpeg", ".png", ".gif")
SKIP_DOMAINS = ("youtube.com", "youtu.be", "facebook.com", "instagram.com", "tiktok.com",
                "twitter.com", "x.com", "pinterest.com", "linkedin.com")


class PageFetcher:
    """Fetches HTML pages and remembers them for the rest of the session."""

    def __init__(self, config: Config, http: HttpClient | None = None) -> None:
        self.config = config
        self.http = http or HttpClient(config)
        self._cache: dict[str, str] = {}
        self._robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}

    @staticmethod
    def should_skip(url: str) -> bool:
        """True for files and sites that do not contain readable articles."""
        parts = urlsplit(url)
        host = parts.netloc.lower()
        if parts.path.lower().endswith(SKIP_EXTENSIONS):
            return True
        return any(host == d or host.endswith("." + d) for d in SKIP_DOMAINS)

    def allowed_by_robots(self, url: str) -> bool:
        """Check the site's robots.txt rules (if it cannot be read, assume allowed)."""
        if not self.config.respect_robots_txt:
            return True
        parts = urlsplit(url)
        base = f"{parts.scheme}://{parts.netloc}"
        if base not in self._robots:
            parser: urllib.robotparser.RobotFileParser | None = urllib.robotparser.RobotFileParser()
            try:
                response = self.http.get(base + "/robots.txt")
                parser.parse(response.text.splitlines())
            except (FetchError, NetworkError):
                parser = None
            self._robots[base] = parser
        parser = self._robots[base]
        return True if parser is None else parser.can_fetch(self.config.user_agent, url)

    def fetch(self, url: str) -> str:
        """Return the HTML of ``url``. Raises FetchError or NetworkError."""
        if url in self._cache:
            return self._cache[url]
        if self.should_skip(url):
            raise FetchError(f"Skipped non-article URL: {url}")
        if not self.allowed_by_robots(url):
            raise FetchError(f"robots.txt disallows {url}")
        response = self.http.get(url, stream=True)
        content_type = response.headers.get("Content-Type", "")
        if "html" not in content_type.lower():
            response.close()
            raise FetchError(f"Not an HTML page ({content_type}): {url}")
        chunks: list[bytes] = []
        size = 0
        for chunk in response.iter_content(chunk_size=65536):
            chunks.append(chunk)
            size += len(chunk)
            if size > self.config.max_page_bytes:
                break
        response.close()
        raw = b"".join(chunks)
        encoding = response.encoding if response.encoding and response.encoding.lower() != "iso-8859-1" \
            else (response.apparent_encoding or "utf-8")
        html = raw.decode(encoding or "utf-8", errors="replace")
        self._cache[url] = html
        return html
