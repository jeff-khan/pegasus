"""Turn a web page's HTML into clean paragraphs of readable text.

Web pages contain menus, adverts, cookie banners and footers. The extractor
removes those with simple rules (tag names and class/id keywords), then keeps
paragraph-like blocks of text. This is a *heuristic*: no machine learning.
"""

from __future__ import annotations

import re

from bs4 import BeautifulSoup

from pegasus.nlp.text import normalize
from pegasus.search.base import Document

REMOVE_TAGS = ["script", "style", "noscript", "iframe", "svg", "form", "nav", "header",
               "footer", "aside", "button", "input", "select", "figure", "template"]
NOISE = re.compile(
    r"(?:^|[\s_-])(?:nav|navbar|menu|footer|header|sidebar|side-bar|cookie|consent|banner|advert|"
    r"ads?|sponsor|promo|comment|comments|share|social|related|recommend|subscribe|newsletter|"
    r"popup|modal|breadcrumb|toolbar|pagination|signup|login|widget|outbrain|taboola)(?:$|[\s_-])",
    re.IGNORECASE,
)
BLOCK_TAGS = ["p", "li", "blockquote", "dd", "td", "h1", "h2", "h3"]
_CITATION = re.compile(r"\[(?:\d+|citation needed|note \d+|[a-z])\]", re.IGNORECASE)


def _is_noise(tag) -> bool:
    if tag.attrs is None:
        return False
    if tag.name in ("body", "html", "main", "article"):
        return False
    attrs = " ".join(tag.get("class", []) or []) + " " + (tag.get("id") or "") + " " + (tag.get("role") or "")
    return bool(NOISE.search(attrs)) or tag.get("aria-hidden") == "true"


def extract_document(html: str, url: str, provider: str = "web", rank: int = 0,
                     min_chars: int = 40) -> Document:
    """Parse ``html`` and return a :class:`Document` with its main paragraphs."""
    soup = BeautifulSoup(html, "lxml")
    title = ""
    if soup.title and soup.title.string:
        title = normalize(soup.title.string)
    og_title = soup.find("meta", attrs={"property": "og:title"})
    if og_title and og_title.get("content"):
        title = normalize(og_title["content"])

    for tag in soup(REMOVE_TAGS):
        tag.decompose()
    # Keep powers of ten readable: 10<sup>30</sup> -> 10^30 (citation marks like [1] are removed later).
    for sup in soup.find_all("sup"):
        text = sup.get_text().strip()
        if re.fullmatch(r"[-−]?\d{1,3}", text):
            sup.replace_with("^" + text)
    for tag in soup.find_all(_is_noise):
        tag.decompose()

    root = soup.find("article") or soup.find("main") or soup.find(attrs={"role": "main"}) or soup.body or soup
    paragraphs: list[str] = []
    seen: set[str] = set()
    for block in root.find_all(BLOCK_TAGS):
        # Skip containers whose text will be collected from their children.
        if block.find(BLOCK_TAGS):
            continue
        text = normalize(_CITATION.sub("", block.get_text(" ")))
        text = re.sub(r"\s+([,.;:!?])", r"\1", text)
        text = re.sub(r"\s+\^", "^", text)
        if len(text) < min_chars or text in seen:
            continue
        # Link-heavy blocks are usually menus or lists of related articles.
        link_chars = sum(len(a.get_text()) for a in block.find_all("a"))
        if link_chars > 0.6 * len(text):
            continue
        seen.add(text)
        paragraphs.append(text)
    return Document(url=url, title=title or url, paragraphs=paragraphs, provider=provider, rank=rank)
