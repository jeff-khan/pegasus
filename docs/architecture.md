# Architecture

## Goals that shaped the design

* **No AI at runtime.** No language models, AI APIs or pretrained models. Every "smart"
  behaviour is a readable rule or formula.
* **Never invent facts.** PEGASUS only repeats sentences it found, always with a source.
* **Modular.** Each job lives in its own package with a small interface, so it can be tested
  alone and replaced later (Stage 2 adds Google Drive memory behind the existing memory
  interface).
* **Fails gracefully.** No internet, a broken page or a refusing search engine produces a
  friendly message, never a crash.

## Packages

```
pegasus/
├── cli/          Terminal: input loop, colours, /commands          (talks to the user)
├── engine.py     Conversation pipeline: calls everything below    (the conductor)
├── nlp/          text.py      tokens, sentences, stems, stopwords
│                 intent.py    greeting / thanks / question / ...
│                 question.py  question type, subject, expected answer
├── context/      session.py   turns, mentions, pending clarification
│                 resolver.py  "it" -> "Eiffel Tower", "what about X?"
├── memory/       base.py      MemoryStore interface
│                 session_memory.py  in-memory implementation (Stage 1)
├── search/       base.py      SearchResult, Document, SearchProvider interface
│                 http.py      requests wrapper: timeouts, retries, error mapping
│                 wikipedia.py Wikipedia Action API client
│                 web.py       ddgs web search client
│                 fetcher.py   polite page downloading (robots.txt, size limits, cache)
│                 extractor.py HTML -> clean paragraphs
│                 manager.py   gathers evidence from all of the above
├── ranking/      bm25.py      BM25 relevance formula
│                 scorer.py    scores every candidate sentence
├── answer/       composer.py  picks sentences, numbers sources, unknown/clarify replies
├── personality/  persona.py   templates for PEGASUS's tone
├── config.py     every tunable number in one place
└── errors.py     PEGASUS's own exception types
```

Dependencies only point "downwards": `cli` uses `engine`; `engine` uses everything else; the
lower packages never import `engine` or `cli`. This avoids circular imports and keeps the
lower parts reusable.

## Life of one message

Take the second message of this conversation:

```
You: When was the Eiffel Tower built?
You: How tall is it?
```

1. **CLI** (`cli/app.py`) reads the line. It is not a `/command`, so it calls
   `Pegasus.handle("How tall is it?")`.
2. **Pending clarification?** (`engine.py`) If PEGASUS had just asked "which Mercury do you
   mean?", the message would be checked as an answer to that. Not the case here.
3. **Intent** (`nlp/intent.py`) Rules check for greetings, thanks, jokes and so on. The message
   starts with "How", so the intent is `QUESTION`.
4. **Reference resolution** (`context/resolver.py`) "it" is a pronoun meaning a *thing*. The
   session's most recent compatible mention is "Eiffel Tower", so the text becomes
   "How tall is Eiffel Tower?" and the assumption is recorded for display.
5. **Question parsing** (`nlp/question.py`) "how tall" means the answer should be a NUMBER;
   subject "Eiffel Tower", predicate "tall".
6. **Evidence** (`search/manager.py`)
   * Wikipedia: look up "Eiffel Tower" and get the article as plain text.
   * Web search: send "How tall is Eiffel Tower" to the engines through ddgs.
   * Download the top pages in parallel (skipping PDFs, social sites, robots.txt-blocked
     pages), and extract their main paragraphs.
   * Keep search snippets as a back-up source of sentences.
7. **Ranking** (`ranking/scorer.py`) Split everything into sentences and score each one: keyword
   match (BM25 with related words such as tall → height), subject coverage, "contains a number",
   predicate present, position in the page, trusted site, and agreement between sites.
8. **Answer** (`answer/composer.py`) If the best score is below the threshold, say "I couldn't
   find a reliable answer". Otherwise quote the best sentence (plus up to two supporting ones),
   number the sources, and add a note if sources disagree.
9. **Context update** (`engine.py`) Remember "Eiffel Tower" (with its kind, guessed from the
   Wikipedia definition sentence) for future pronouns. For "who" questions, the person in the
   answer is remembered too, so "When was he born?" works next.
10. **CLI** prints the reply, the assumption "(I took "it" to mean Eiffel Tower.)" and the
    sources.

## Where Stage 2 will plug in

* `memory/base.py` defines `MemoryStore`. A Google Drive backed store will implement the same
  methods, so `Session` and `engine` need only small changes.
* `search/manager.py` can check stored knowledge before searching.
* `personality/persona.py` templates can be selected based on stored preferences.
