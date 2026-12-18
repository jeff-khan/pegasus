# Algorithms

Every technique PEGASUS uses, explained step by step. File names show where to find the code.

## 1. Text normalisation (`nlp/text.py: normalize`)

Text from users and web pages comes in many forms: curly quotes (“ ”), long dashes (—),
non-breaking spaces. `normalize` makes it uniform:

1. `unicodedata.normalize("NFKC", text)` converts compatibility characters to plain ones
   (for example the single character "ﬁ" becomes "fi").
2. `str.translate` with a mapping table replaces curly quotes with straight ones and dashes
   with "-".
3. A regular expression `\s+` collapses runs of whitespace into one space.

## 1b. Chat slang (`nlp/text.py: expand_slang`)

Before any other step, lower-case chat abbreviations are replaced from a table (`SLANG`):
"u" → "you", "r" → "are", "gd" → "good", "hru" → "how are you", "wdym" → "what do you mean",
"abt" → "about", "plz" → "please", "im" → "i'm"... Only lower-case tokens are replaced, so a
capitalised "R" (the programming language) or "U.S." is left alone.

## 2. Tokenizing (`tokenize`, `words`)

A *token* is one word-like unit. The regular expression

```
[A-Za-z0-9]+(?:[.,][0-9]+)*(?:['\-][A-Za-z0-9]+)*
```

reads as: letters or digits, optionally followed by decimal parts ("3.14", "1,083"), optionally
followed by apostrophe or hyphen parts ("don't", "France's", "well-known"). `re.findall`
returns every match. `tokenize` lower-cases them; `words` keeps capitals (needed to spot names).

## 3. Stopwords and stemming (`STOPWORDS`, `stem`, `content_terms`)

*Stopwords* are very common words ("the", "is", "of") that say little about the topic. They
are removed before matching.

*Stemming* cuts words down to a common root so that "planets" matches "planet" and
"founded" matches "founding". PEGASUS's stemmer is a short list of suffix rules, checked in
order; the first that fits is applied, as long as at least three letters remain:

| Suffix | Becomes | Example |
|---|---|---|
| ational | ate | relational → relate |
| sses | ss | classes → class |
| ies / ied | y | studies → study |
| ing, ed, edly, ly, ment, ness | (removed) | founding → found |
| s (not ss, us, is) | (removed) | planets → planet |

Then a doubled final consonant is reduced ("stopp" → "stop"). It is much simpler than the
famous Porter stemmer, but predictable, and it only has to make matching *better*, not perfect.

`content_terms(text)` = tokenize → remove stopwords → stem. This is the representation used
for all matching and scoring.

## 4. Sentence splitting (`split_sentences`)

Splitting on every full stop would break "Dr. Smith" and "3.14". The rule used:

1. Find each `.`, `!` or `?` followed by whitespace (optionally after a closing quote or bracket).
2. For a full stop, **do not split** if the word before it is a known abbreviation
   (Dr, Mr, U.S, e.g, Jan, ...), a single initial ("J."), or the next character is lower-case.
3. Otherwise end the sentence there.

Decimals never match because they are not followed by whitespace.

## 5. Intent detection (`nlp/intent.py`)

An ordered list of regular expressions, one per intent (farewell, thanks, how-are-you, ...).
The first matching rule wins. Before that, a leading greeting is removed and remembered, so
"Hi, who wrote Hamlet?" is treated as a question with a greeting in front. Anything that ends
with "?", starts with a question word or auxiliary ("is", "does"...), or starts with a command
("tell me", "define", "explain") is a `QUESTION`; everything else is a `STATEMENT`. A short
statement with no verb ("black holes") is treated as a topic lookup by the engine.

## 5b. Small talk and chat mode (`personality/smalltalk.py`)

Messages are checked against small-talk patterns *before* they can become searches:

1. Standardise informal writing: "im" → "i'm", "whats" → "what's", "ur" → "your",
   "wanna" → "want to"; remove "bro", "dude", "pegasus".
2. "Just chat" requests ("I want to talk to you first", "don't search") switch on **chat mode**;
   "you can search now" switches it off. In chat mode a bare phrase is answered conversationally
   instead of being looked up; real questions are still answered.
3. Statements about the user ("I'm your creator", "I'm tired", "I study X", "I'm from X",
   "I love X", "I'm a X") get a matching reply; facts are kept in session memory.
4. Short conversational replies ("not yet", "maybe later", "hmm", "idk") are acknowledged.
5. Questions *about PEGASUS* ("what's your purpose", "how do you feel being born",
   "who made you", "do you like X", "what do you think of X") get honest answers from templates:
   PEGASUS says it is a rule-based program without feelings. Any other question addressed to
   "you" gets a general reply about itself. Requests such as "can you tell me..." or
   "do you know..." are let through to search.

6. **Talking to him vs. asking for facts.** A message is a *search* if it is a command
   ("search", "look up", "look for", "google", "find out", optionally after "can you"/"please",
   or ending with "look it up": `smalltalk.search_request`) or a question about the world
   ("what is the capital of France?"). It is *conversation* if it mentions "you/your" outside an
   information request: the "you" in "do you know when the war ended" belongs to the request, so
   the rest ("when the war ended") is checked instead. A bare topic ("black holes") gets an
   *offer* kept in `session.offer`: "yes", "search it" or "look it up" runs it; "no" drops it, and
   "no, I'm talking to you" drops it and handles the rest of the message.
6b. **Keeping the topic about PEGASUS.** Each reply about himself records a topic
   (`session.self_topic`, e.g. `self_creator`). A short follow-up with no new subject ("do you
   know who they are?", "why?", "for marks") gets that topic's `_more` reply. Questions about him
   are matched by exact patterns first, then by keyword groups (creator/developer, purpose/why
   created, born/age, feelings, nature, project/marks, name...). "You are ..." statements get
   replies by sentiment (cool → thanks, dumb → apology, project → "I'm Jim's project").
7. **Reactions to statements** (`smalltalk.react`): reflection patterns ("I think X" → "Why do you
   think X?") with pronoun swapping (`reflect`: my → your, you → I/me, "I are" → "I am"), then
   keyword topics (exams, work, music, games, food, code...) with matching replies.

This is the same idea as ELIZA (1966), one of the first chatbots: match a pattern, fill in a
reply template.

## 6. Question parsing (`nlp/question.py`)

Goal: from "When was the Eiffel Tower built?" get *type* WHEN, *expected answer* DATE,
*subject* "the Eiffel Tower", *entity* "Eiffel Tower", *predicate* "built".

1. **Clean**: normalise, drop fillers ("ok so", "please"), drop the final "?".
2. **Match a pattern**: an ordered list (`_PATTERNS`) recognises "tell me about X",
   "what about X", "define X", "what does X mean", "how many", "how old/tall/far...", "who",
   "when", "where", "why", "which", "how", "what", and yes/no questions. "Do you know who
   wrote Hamlet?" is unwrapped and parsed again as "who wrote Hamlet".
3. **Default expected answer** from the type: who → PERSON, when → DATE, where → PLACE,
   why → REASON, how → METHOD, how many → NUMBER, is/does → BOOLEAN.
4. **Remove the auxiliary** ("was", "does") after the question word.
5. **Find the predicate**: a final past participle ("built", "located", any "-ed" word) or the
   final verb after do/does/did ("when did the war **end**"); a leading verb in who/what
   questions ("who **founded** Tesla").
6. **Attribute questions**: "the X of Y" or "Y's X" (e.g. "the capital of France",
   "France's population") give attribute X and owner Y. A table (`ATTRIBUTE_TYPES`) refines the
   expected answer: capital → PLACE, population → NUMBER, president → PERSON...
7. **Definitions**: "what is X" with nothing else becomes a DEFINITION question; "who is X"
   (a name, not "the president of...") expects a definition-style answer about a person.
8. **Entity**: the longest run of Capitalised Words (`proper_noun_spans`, allowing "of", "the",
   "de" inside, e.g. "Bank of England"); if there are none (user typed in lower case), the owner
   of an attribute, else the subject without "the/a/an".

## 6b. Units of measurement (`nlp/units.py`)

Quantity questions need a number *of the right kind*. Units are grouped into families (mass,
length, area, temperature, speed, time, population, money, volume, energy), each with a regular
expression of unit words ("kg|kilograms?|tonnes?|..."). The family comes from:

1. a unit at the end of the question, which is also removed from the text:
   "mass of the sun **in kilograms**" → family `mass`, unit "kilograms";
2. otherwise the attribute or adjective: mass/heavy → mass, tall/far/distance → length,
   population → population, price/cost → money...

`number_with_unit(sentence, family)` looks for a number (including "1.989 × 10^30" and
Wikipedia's flattened "7.342×1022") followed by a unit of that family. Populations and money may
also be bare numbers like "68.4 million". In ranking, such a sentence scores 1.0 for answer type;
a sentence with only some other number ("99.86% of the mass") scores 0.15 and is multiplied by
0.45, which pushes it under the answer threshold. If nothing has the right unit, PEGASUS says his
sources don't give the exact figure, instead of showing a related sentence.

**The figure must sit next to the word asked about** (`number_near_word`, added after Jim's
"whats the mass of the sun" picked a sentence about nuclear fusion). One sentence can hold
several masses: "...the mass–energy conversion rate of 4.26 billion kg/s (which requires 600
billion kg of hydrogen)". "600 billion kg" is a mass, but not *the Sun's* mass. So for the
families where this happens (mass, length, area, temperature, speed, volume, energy) the scorer
builds a set of *anchor words* from the question (`scorer.value_anchors`: "mass" →
mass/weight/weighs..., "tall" → tall/height/high/stands...) and the value only counts if it
starts at most 10 words after an anchor ("the mass of the Sun is 1.989 × 10^30 kg") or ends at most
5 words before one ("330 metres (1,083 ft) tall"). Words joined by a dash ("mass–energy") count
as one different word. A figure of the right unit that is *not* near an anchor gets type score
0.4 (and the 0.45 penalty), so it falls under the answer threshold. A figure followed by "per
second / a year..." is a rate and never counts.

**Where the figure is found.** Wikipedia's plain-text "Sun" article has no kg figure (it is in the
info box, which the API leaves out). So for "the X of Y" questions the search manager also
searches Wikipedia for the whole phrase ("mass of the sun"), which finds "Solar mass", and reads
its top article (`SearchManager._attribute_article`). Wikipedia links among the web results are
read through the API too, instead of being skipped. In ranking, a subject word counts as present
when a related form appears ("Sun" ↔ "solar", "Moon" ↔ "lunar").

## 7. Reference resolution (`context/resolver.py`)

The session keeps a list of **mentions** (things talked about), newest last, each with a
**kind**: PERSON, PLACE, THING, GROUP or UNKNOWN.

*Where kinds come from* (`context/session.py: guess_kind`): the first sentence of the
Wikipedia article is checked for "is/was a/an/the ..." and the next eight words are compared
with word lists: "mathematician" → PERSON, "city" → PLACE, "band"/"company" → GROUP, anything
else → THING. Question shapes also help ("who is X" → PERSON, "capital of X" → X is a PLACE).
After a "who" question, the person named in the answer is added as a PERSON mention.

*Resolving a pronoun*:

1. Each pronoun has a kind: he/she/him/her/his → PERSON; it/its → THING; they/them/their →
   GROUP; there → PLACE.
2. A compatibility table says which mention kinds each pronoun may refer to (for example "it"
   may refer to a THING, PLACE, GROUP or UNKNOWN, but never a PERSON).
3. Pick the most recent compatible mention, preferring an exact kind match from the latest turn.
4. Replace it:
   * plain pronoun: "How tall is it?" → "How tall is Eiffel Tower?"
   * possessive + noun phrase: "What is its population?" → "What is the population of France?"
   * "there" → "in France" (unless already after a preposition).
5. Exceptions that are not references: "is there", "there are", "how long does it take",
   "what does it mean", and "this/that" unless they stand alone.

*Follow-ups*: "what about X?", "how about X?" and "and X?" reuse the previous question with the
old entity swapped for the new one ("What is the capital of France?" + "What about Germany?" →
"What is the capital of Germany"). After a topic request it becomes "tell me about X".

If a question has only an unresolved pronoun ("How tall is it?" at the very start), PEGASUS asks
what "it" refers to instead of searching.

## 8. BM25 (`ranking/bm25.py`)

BM25 scores how well a text matches a query. For each query term *t* found in sentence *d*:

```
score += weight(t) * IDF(t) * tf * (k1 + 1) / (tf + k1 * (1 - b + b * |d| / avg|d|))

IDF(t) = ln(1 + (N - df + 0.5) / (df + 0.5))
```

* `tf` = how many times *t* occurs in the sentence; the formula gives diminishing returns.
* `df` = in how many sentences *t* occurs; `N` = number of sentences. Rare terms get a high IDF.
* `|d| / avg|d|` = sentence length relative to the average; long sentences are penalised a
  little (b = 0.75), so they do not win just by containing more words.
* `k1 = 1.5` controls how fast repeated terms stop adding score.
* PEGASUS adds a per-term `weight`: subject terms ×1.5, predicate terms ×1.3, related terms ×0.8.

Here each *sentence* is a "document", and all candidate sentences together form the collection.

**Query expansion** (`RELATED_TERMS` in `scorer.py`): sources often use different words from
the user ("moons" vs "satellites", "tall" vs "height"). A small hand-written table adds related
words to the query with a lower weight.

## 9. Sentence scoring (`ranking/scorer.py: rank`)

Each candidate sentence gets these parts (each from 0 to 1):

| Part | How it is computed |
|---|---|
| bm25 | BM25 score divided by the best BM25 score among all candidates |
| coverage | share of the subject's terms present; at least 0.7 if the page's title is about the subject (articles say "It" instead of repeating the name) |
| type | does the sentence contain what was asked for: a year or full date (DATE), a number with units or number words (NUMBER), a capitalised full name that is not the subject (PERSON), a place word plus a capitalised name (PLACE), "X is/was ..." at the start (DEFINITION), "because/due to" (REASON), "by/through/process" (METHOD) |
| predicate | 1 if the predicate or attribute (or a related word) appears |
| position | 1 / (1 + 0.25 × paragraph number + 0.1 × sentence number): earlier is better |

Weighted sum (weights in `WEIGHTS` / `VALUE_WEIGHTS`; value questions weight *type* more), then:

* **trust** bonus for reliable domains (wikipedia.org, britannica.com, .gov, .edu ...)
* ×0.3 if the sentence is itself a question; ×0.85 if it is only a search snippet; ×0.5 if it
  shares no words with the question
* **relevance gate**: the question's key words (without question words and vague verbs such as
  "work" or "happen") must mostly appear, directly or as a related word, in the sentence or its
  page title. At least 75% are required (rounded up: all of them for questions with up to three key words).
  Sentences that fail are multiplied by 0.35. This stops "How do you feel being born?" matching a
  song called "Make You Feel My Love" just because it contains "feel".
* for date and number questions with a predicate ("how **far**", "when was it **built**"), a
  sentence without that word or a related one is multiplied by 0.6.
* **agreement** bonus: for date/number/person/place questions, the key value of each strong
  sentence is extracted (`extract_value`), and values that appear on several different sites get
  +0.05 per extra site (max +0.15).

## 10. Composing the answer (`answer/composer.py`)

1. If there are no candidates or the best score is below `Config.min_answer_score` (0.5), reply
   "I couldn't find a reliable answer" and list up to two pages worth checking.
2. Otherwise choose sentences (`select_sentences`):
   * always the best one;
   * for definitions, methods and reasons, the following sentences of the same paragraph if
     they also score reasonably (reads like a paragraph);
   * then other sentences scoring at least 75% of the best, skipping near-duplicates (Jaccard
     similarity of terms above 0.45) and sentences giving a different value;
   * value questions (when, who, where, how much) show **one** sentence; definitions and
     topics at most two (`sentence_limit`). Jim asked for short answers.
3. Number the sources in order of first use, and tag each sentence `[n]`.
3b. **Short lead for quantities** (`lead_line`): for a "how much / how tall / what is the mass
   of" question with a value, the reply is one line built from a template plus the figure copied
   exactly from the cited source: "The mass of the Sun is about 1.989 × 10^30 kg. [1]". Templates:
   "The {attribute} of {owner} is about {value}", "{X} is about {value} tall/high/long/wide/deep",
   "{X} is about {value} from {Y}" (far), "{X} has a mass of about {value}" (heavy, weigh). The
   subject's capitals are taken from the source ("the sun" → "the Sun"). Only the wording is
   PEGASUS's; the number is never invented.
3c. **Trimming** (`trim_sentence`): a shown sentence longer than 30 words is cut at clause
   boundaries (";", ":", " — ", ", and/but/which...") down to the clause holding the value (or the
   most key words), widened to at least 8 words, with "…" where text was cut.
3d. **Details on request** (`collect_more`, `compose_more`): up to four good sentences that were
   not shown (score at least half of the best, not near-duplicates) are kept in `Response.more`
   and `Session.more`. "more", "tell me more", "details", "go on" or `/more` right after an
   answer shows the next two; when none are left PEGASUS says so. Any other message clears them.
4. **Conflict detection** (`find_conflict`): if a strong sentence from a *different* site gives
   a different value (compared with `same_value`: measurements within 2% count as the same,
   whole numbers like years must match exactly), and neither sentence mentions the other's value (so "built from 1887 to
   1889" does not conflict with "the 1889 World's Fair"), add a note such as
   "my sources don't fully agree on this (1883 [1], 1884 [2])".

## 11. Ambiguity handling

Wikipedia marks pages like "Mercury" as *disambiguation* pages (a `pageprops.disambiguation`
flag in the API). When the topic lands on one, PEGASUS stops before searching the web and asks
the user to choose from the other search hits ("Mercury (planet)", "Mercury (element)"). The
reply can be a number, "the second one", or words from the option ("the planet"). The choice is
remembered for the session, so later questions about "it" go straight to the right article.
If the reply does not look like a choice, it is treated as a new message.

## 12. Page extraction (`search/extractor.py`)

1. Parse the HTML with BeautifulSoup and the fast `lxml` parser.
2. Delete tags that never hold article text (`script`, `style`, `nav`, `header`, `footer`,
   `aside`, `form`, ...).
3. Delete elements whose class/id/role contains noise words (menu, cookie, banner, ads,
   comment, share, related, newsletter, ...).
4. Prefer the `<article>` or `<main>` element if present.
5. Keep text blocks (`p`, `li`, `td`, headings...) that are at least 40 characters long, are not
   duplicates, and are not mostly link text (menus are mostly links). Citation marks like "[12]"
   are removed.
EOF
echo ok