# Design decisions

Each entry: what was decided, why, and what was rejected.

### D1. No NLTK or spaCy: write our own tokenizer, sentence splitter and stemmer
*Why:* the project forbids pretrained models at runtime. spaCy's pipelines and NLTK's
default sentence tokenizer (Punkt) are trained statistical models. Writing simple rule-based
versions keeps PEGASUS fully explainable and is a good learning exercise.
*Trade-off:* less accurate on unusual text; acceptable because they only feed matching.

### D2. Search sources: Wikipedia API + ddgs, no Google
*Why:* Google's Custom Search JSON API is closed to new customers and shuts down on
1 January 2027; scraping google.com breaks its terms of service and triggers CAPTCHAs.
Wikipedia's API is official, free and reliable. `ddgs` (MIT licence) queries several public
engines with no API key.
*Rejected:* Brave Search API (no free tier any more; needs a credit card), self-hosted SearXNG
(heavy setup on Windows). Both can be added later as another `SearchProvider`.
*Risk:* ddgs is unofficial and may be rate-limited or break; PEGASUS then uses Wikipedia alone.
Its Google backend is never enabled, and Grokipedia (AI-generated articles) is excluded.

### D3. Extractive answers only
*Why:* without a language model, writing new sentences would mean inventing text. Quoting
source sentences with links makes every claim checkable and avoids fabrication.
*Trade-off:* answers read less smoothly.

### D4. Ranking = BM25 + hand-tuned features
*Why:* BM25 is a proven, explainable relevance formula. Extra features capture what keyword
matching misses (does the sentence actually contain a date for a "when" question?).
All weights live at the top of `ranking/scorer.py` so they can be tuned.

### D5. An explicit "I don't know" threshold
*Why:* the project requires avoiding fabricated answers. Below `min_answer_score` PEGASUS says
it couldn't find a reliable answer and shows pages worth checking.

### D6. Ask when a topic is ambiguous
*Why:* answering about the element when the user meant the planet would be wrong but look
confident. Wikipedia's disambiguation flag gives a reliable, free signal.

### D7. Entity kinds for pronoun matching
*Why:* "he" should never resolve to "Tesla", and "it" never to "Elon Musk". Kinds are guessed
from Wikipedia's first sentence and question shapes; PEGASUS always states what it assumed so a
wrong guess is visible.

### D8. Interfaces (abstract classes) for search providers and memory
*Why:* modularity. Tests swap in fakes; Stage 2 will add a Google Drive memory store and could
add more search providers without touching the engine.

### D9. Offline test fixtures instead of recorded live responses
*Why:* tests must be fast, repeatable and runnable anywhere. Live behaviour is covered by
separate `--live` tests. *Note:* the development workspace could not reach the search sites,
so the fixtures are hand-written in the style of real sources (see testing.md).

### D10. Be a polite web client
*Why:* identify ourselves with a descriptive User-Agent, respect robots.txt, use timeouts,
cap page size, skip social media and binary files, cache pages per session, and read at most
four pages per question.

### D11. Session-only memory (Stage 1 rule)
Everything (history, mentions, your name, chosen meanings) lives in memory and disappears on
exit. Nothing is written to disk.

### D12. Plain `input()` for the terminal
*Why:* works the same on Windows, macOS and Linux with no extra packages. Colours use ANSI codes,
enabled on Windows through the console API, and can be turned off with `--no-color`.

### D13. Rule-based small talk before search (added after the first live chat)
*Why:* in Jim's first live session, chat about PEGASUS itself ("what's your purpose?",
"how do you feel being born?") was sent to search and produced nonsense, and "not yet" triggered
a list of song titles. Small talk is now recognised first, with honest answers (PEGASUS says it is
a program without feelings rather than pretending), and a chat mode lets the user talk without
triggering searches.

### D14. Stricter "is this on topic?" checks and a higher answer threshold
*Why:* an off-topic sentence was shown as an answer because it shared one word with the question.
The relevance gate and predicate check (algorithms.md section 9) and raising `min_answer_score`
from 0.35 to 0.5 make PEGASUS say "I don't know" in those cases. In the offline tests correct
answers score 0.85 to 1.2, and the off-topic case 0.46.

### D15. PEGASUS is a character: he tells talk apart from fact requests
*Why:* Jim wants PEGASUS to be "him", with his own personality, and to "know when I'm talking to
him and when I'm searching". First version: every question got an offer to search. Jim's
feedback: "what is the...", "look for the...", "can you search" are obviously searches. Final
rule: questions about the world and search commands are searched; anything addressed to "you" or
about the user is conversation; a bare topic gets an offer. His creator's name is
`Config.creator_name` ("Jim").

### D16. Short answers first, details on request
*Why:* Jim: "i didnt ask for THIS MUCH ANSWERS". A quantity answer is now a single templated line
around the figure copied from the source ("The mass of the Sun is about 1.989 × 10^30 kg. [1]");
other facts show one (trimmed) sentence, definitions two. Everything else waits for "more".
*Trade-off:* the template words are PEGASUS's, not the source's. This is still extractive in
the sense that matters: the fact (the figure) is copied exactly and cited, never computed or
invented.

### D17. A figure must be next to the word asked about
*Why:* "whats the mass of the sun" was answered with a fusion sentence containing "600 billion kg
of hydrogen". Requiring the right unit (D14/units) was not enough, because a sentence can contain
several masses. The value now has to sit within a few words of "mass" (or "tall", "distance"...).
*Trade-off:* some correct sentences that put the figure far from the attribute word are scored
lower; PEGASUS then says he couldn't find the exact figure rather than risk a wrong one.
