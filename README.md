# PEGASUS

PEGASUS is an independent chatbot character who lives in your terminal. He chats with you
(including about himself), and when you ask for facts he searches the web, reads the pages, and
answers by quoting the most relevant sentences, with links to where each one came from.

PEGASUS uses **no AI models, no AI APIs and no paid services**. All of its language handling
(understanding questions, working out what "it" means, ranking sentences, choosing replies) is
ordinary Python code written for this project, so every decision can be read and changed.

> **Status: Stage 1.** Memory lasts only while the program runs. Stage 2 (Google Drive memory
> and learning) has not started yet.

---

## What it can do

```
You: hey
PEGASUS:
  Hey! Good to see you. How's it going?

You: who made you?
PEGASUS:
  Of course! My creator is Jim. I was built from scratch in Python, with no AI models.

You: When was the Eiffel Tower built?
PEGASUS:
  Here's what I found:
  It is named after the engineer Gustave Eiffel, whose company designed and built the
  tower from 1887 to 1889. [1]
  Sources:
  [1] Eiffel Tower
      https://en.wikipedia.org/wiki/Eiffel_Tower

You: How tall is it?
PEGASUS:
  According to my sources:
  The tower is 330 metres (1,083 ft) tall ... [1]
  (I took "it" to mean Eiffel Tower.)

You: What about Big Ben?
  ...
  (I read that as: How tall is Big Ben?)
```

*(This example comes from the offline test data. Real answers depend on what the web returns.)*

* **Knows when you're talking to him and when you want facts.** Questions about the world
  ("what is the...", "who wrote...") and commands ("search ...", "look for ...", `/search ...`)
  are searched. Anything about him ("who made you?", "you are a project") or about you is
  conversation. A bare topic ("black holes") gets an offer first; `/auto` searches those directly.
* Answers who, what, when, where, why, how and how-many questions, plus "tell me about X",
  "define X", or just a topic name.
* Follows the conversation: "it", "its", "he", "she", "they", "there" and "what about X?".
* Shows numbered sources for every answer.
* Asks which one you mean when a word has several meanings (for example "Mercury").
* Says plainly when it can't find a reliable answer, rather than guessing.
* Points out when sources disagree on a date or number.
* Handles greetings, thanks, jokes, and questions about itself ("what's your purpose?"), reacts
  to what you tell it about yourself, and remembers your name for the session.
* Has his own personality: reacts to what you say ("my exams are next week"), reflects your
  words back like the classic ELIZA chatbot, and answers questions about himself honestly.
* Copes with no internet, slow sites and search engines that refuse requests.

## Requirements

* **Python 3.10 or newer** ([python.org/downloads](https://www.python.org/downloads/)).
  On Windows, tick **"Add python.exe to PATH"** in the installer.
* An internet connection (for answering questions).

## Installation

### Windows (PowerShell or Command Prompt)

```powershell
git clone https://github.com/jeff-khan/pegasus.git
cd pegasus
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
```

No git? On GitHub click **Code → Download ZIP**, unzip it, and open a terminal in that folder.
If PowerShell refuses to run `activate`, run this once:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

### macOS / Linux

```bash
git clone https://github.com/jeff-khan/pegasus.git
cd pegasus
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

## Running

```bash
python -m pegasus
```

Options:

| Option | Effect |
|---|---|
| `--auto-search` | also search bare topics without offering first |
| `--debug` | show how each question was understood and how sentences were scored |
| `--no-color` | plain text output |
| `--no-web` | Wikipedia only (skip general web search) |
| `--no-wikipedia` | general web search only |
| `--diagnose` | check Wikipedia and each web search engine from your computer, then exit |
| `--version` | print the version |

### Commands inside the chat

| Command | Effect |
|---|---|
| `/help` | show help |
| `/search <question>` | search for something right now |
| `/auto` | toggle searching bare topics without offering first |
| `/more` | show more detail on the last answer (saying "more" works too) |
| `/sources` | show the sources of the last answer again |
| `/history` | show this session's conversation |
| `/reset` | forget the conversation and start fresh |
| `/debug` | turn debug details on or off |
| `/quit` or `/exit` | leave (Ctrl+C or typing "bye" also work) |

## Testing

```bash
pytest                    # the full offline suite (no internet needed)
pytest -m live --live     # real-internet checks against Wikipedia and web search
```

The offline tests use fake search providers and hand-written pages in
`tests/fixtures/`, so they are fast and give the same result every time. See
[docs/testing.md](docs/testing.md) for what is covered and the latest results.

## How it works (short version)

```
your message
  → intent detection        greeting? thanks? question?
  → reference resolution    "How tall is it?" → "How tall is Eiffel Tower?"
  → question parsing        type=when, expects a date, subject="Eiffel Tower"
  → evidence gathering      Wikipedia API + web search (ddgs) + read top pages
  → ranking                 score every sentence (BM25 + answer type + trust + agreement)
  → answer composition      quote the best 1–3 sentences with numbered sources
```

The full explanation, written for beginners, is in [docs/](docs/README.md).

## Search sources and their limits

* **Wikipedia**, through its official free API. Reliable for encyclopedic facts.
* **General web search** through the open-source [`ddgs`](https://pypi.org/project/ddgs/)
  library, which queries DuckDuckGo, Bing, Brave, Mojeek and Yahoo. It needs no API key, but it
  is not an official API: engines can rate-limit or change their pages, and PEGASUS then falls
  back to Wikipedia.
* **Google is not used.** Its free search API is closed to new users and shuts down on
  1 January 2027, and scraping google.com breaks its terms of service.

## Known limitations

* Answers are **quoted, not written**. PEGASUS picks real sentences from sources, so replies can
  read a little stiff, and a sentence may start with "It" or "Its" as in the original.
* Best at factual questions. Weak at opinions, reasoning, maths, multi-step questions and
  breaking news.
* Reference resolution is rule-based and can guess wrong; it always says what it assumed.
* Pages that need JavaScript, paywalled pages and PDFs are skipped.
* A question usually takes a few seconds, because pages have to be downloaded and read.

## Project layout

```
pegasus/
  cli/app.py            terminal interface and commands
  engine.py             the conversation pipeline
  config.py, errors.py  settings and error types
  nlp/                  text tools, intent detection, question parsing
  context/              session state and reference resolution
  memory/               memory interface (session-only now; Google Drive in Stage 2)
  search/               Wikipedia, web search, page fetching and text extraction
  ranking/              BM25 and sentence scoring
  answer/               building replies with sources
  personality/          PEGASUS's tone, phrasing and small talk
tests/                  automated tests and offline fixtures
docs/                   detailed technical documentation for learning the code
```

## License

Not chosen yet. All rights reserved by the owner until a license is added.
