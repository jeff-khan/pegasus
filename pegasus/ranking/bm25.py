"""BM25: a classic formula for scoring how well a text matches a query.

BM25 ("Best Matching 25") has been used by search engines since the 1990s.
For each query term it rewards:

* **term frequency**: the term appears in the text (with diminishing
  returns: the 5th repetition counts much less than the 1st);
* **rarity** (inverse document frequency, IDF): rare terms such as "Eiffel"
  matter more than common ones such as "built";

and it slightly penalises long texts, which match many words by chance.

Formula for one term t in document d::

    IDF(t) * tf * (k1 + 1) / (tf + k1 * (1 - b + b * len(d) / avg_len))

with the usual constants k1 = 1.5 and b = 0.75.
"""

from __future__ import annotations

import math
from collections import Counter


class BM25:
    """Scores a fixed collection of tokenised documents against queries."""

    def __init__(self, documents: list[list[str]], k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self.docs = [Counter(doc) for doc in documents]
        self.lengths = [len(doc) for doc in documents]
        self.avg_len = (sum(self.lengths) / len(self.lengths)) if self.lengths else 0.0
        doc_freq: Counter[str] = Counter()
        for doc in self.docs:
            doc_freq.update(doc.keys())
        n = len(self.docs)
        # "+1" inside the log keeps IDF positive even for very common terms.
        self.idf = {term: math.log(1 + (n - df + 0.5) / (df + 0.5)) for term, df in doc_freq.items()}

    def score(self, query: dict[str, float], index: int) -> float:
        """Score document ``index``. ``query`` maps term -> weight."""
        doc = self.docs[index]
        length = self.lengths[index] or 1
        total = 0.0
        for term, weight in query.items():
            tf = doc.get(term, 0)
            if not tf:
                continue
            idf = self.idf.get(term, 0.0)
            denom = tf + self.k1 * (1 - self.b + self.b * length / (self.avg_len or 1))
            total += weight * idf * tf * (self.k1 + 1) / denom
        return total

    def scores(self, query: dict[str, float]) -> list[float]:
        return [self.score(query, i) for i in range(len(self.docs))]
