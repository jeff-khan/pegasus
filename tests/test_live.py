"""Real-internet checks. Skipped unless you run: pytest -m live --live"""

import pytest

from pegasus.answer.composer import ResponseKind
from pegasus.config import Config
from pegasus.engine import Pegasus
from pegasus.search.web import WebSearchProvider
from pegasus.search.wikipedia import LookupKind, WikipediaProvider

pytestmark = pytest.mark.live


def test_live_wikipedia_lookup():
    lookup = WikipediaProvider(Config()).lookup("Eiffel Tower")
    assert lookup.kind == LookupKind.ARTICLE
    assert "Paris" in " ".join(lookup.document.paragraphs[:3])


def test_live_wikipedia_disambiguation():
    assert WikipediaProvider(Config()).lookup("Mercury").kind == LookupKind.DISAMBIGUATION


def test_live_web_search():
    web = WebSearchProvider(Config())
    results = web.search("Eiffel Tower height", 5)
    assert results, f"no results; per-engine errors: {web.last_errors}"
    assert all(r.url.startswith("http") for r in results)


@pytest.mark.parametrize("question,expected", [
    ("When was the Eiffel Tower built?", "1889"),
    ("What is the capital of Australia?", "Canberra"),
    ("Who wrote Pride and Prejudice?", "Austen"),
])
def test_live_answers(question, expected):
    response = Pegasus().handle(question)
    assert response.kind == ResponseKind.ANSWER, response.text
    assert expected in response.text


def test_live_sun_mass_is_short_and_right():
    response = Pegasus().handle("whats the mass of the sun")
    assert response.kind == ResponseKind.ANSWER, response.text
    assert "10^30" in response.text and "kg" in response.text, response.text
    assert "\n" not in response.text and len(response.text.split()) < 25, response.text
