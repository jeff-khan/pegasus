"""Central settings for PEGASUS.

Keeping every tunable number in one dataclass means behaviour can be changed
(or tested with different values) without editing logic in other modules.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Config:
    """All settings. Create ``Config()`` for defaults, or override fields."""

    # --- Search -----------------------------------------------------------
    # Engines used by the ddgs library, in order of preference. Engines that the
    # installed ddgs version does not offer are skipped automatically.
    # Never used: Google (scraping it breaks its terms of service), Startpage
    # (a front end to Google results) and Grokipedia (AI-generated articles).
    ddgs_backends: str = "yahoo, duckduckgo, brave, mojeek, bing"
    search_timeout: float = 12.0     # seconds to wait for the web search engines
    ddgs_region: str = "us-en"
    max_web_results: int = 8
    max_wikipedia_results: int = 3
    use_wikipedia: bool = True
    use_web: bool = True

    # --- Page fetching ----------------------------------------------------
    user_agent: str = (
        "PEGASUS/0.1 (independent terminal chatbot; educational project; "
        "+https://github.com/jeff-khan/pegasus)"
    )
    connect_timeout: float = 5.0
    read_timeout: float = 10.0
    max_page_bytes: int = 2_000_000
    pages_to_read: int = 4          # how many web pages to open per question
    respect_robots_txt: bool = True
    retries: int = 1

    # --- Ranking and answers ----------------------------------------------
    min_answer_score: float = 0.5    # below this PEGASUS says it doesn't know
    max_answer_sentences: int = 3
    min_sentence_chars: int = 25
    max_sentence_chars: int = 450

    # --- Conversation -----------------------------------------------------
    # False: PEGASUS chats, and only searches when asked ("search ...", or "yes" to his offer).
    # True: every question is searched straight away (the original Stage 1 behaviour).
    auto_search: bool = False
    # Who built PEGASUS: he uses this when asked about his creator.
    creator_name: str = "Jim"
    history_limit: int = 50          # turns kept in session memory

    # Sources that tend to be reliable get a small ranking boost.
    trusted_domains: dict[str, float] = field(default_factory=lambda: {
        "wikipedia.org": 0.15,
        "britannica.com": 0.15,
        "nasa.gov": 0.12,
        "nih.gov": 0.12,
        "who.int": 0.12,
        "nationalgeographic.com": 0.08,
        "bbc.co.uk": 0.06,
        "bbc.com": 0.06,
        "history.com": 0.05,
    })
    trusted_suffixes: dict[str, float] = field(default_factory=lambda: {
        ".gov": 0.10,
        ".edu": 0.08,
        ".int": 0.06,
    })
