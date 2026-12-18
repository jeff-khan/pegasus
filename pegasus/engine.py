"""The conversation engine: one call per user message.

``Pegasus.handle(message)`` runs the whole pipeline::

    message
      -> pending clarification?  (user picking "1", "2"... after an ambiguous question)
      -> intent detection        (greeting? thanks? question?)
      -> small talk              -> personality reply
      -> question:
           reference resolution  ("it" -> "the Eiffel Tower")
           question parsing      (type, subject, expected answer)
           evidence gathering    (Wikipedia + web search + page reading)
           ranking               (score every sentence)
           answer composition    (quote best sentences with sources)
      -> update session context
"""

from __future__ import annotations

import random
import re

from pegasus.answer.composer import (Response, ResponseKind, compose_answer, compose_clarification,
                                     compose_more)
from pegasus.config import Config
from pegasus.context.resolver import Resolution, resolve
from pegasus.context.session import Clarification, EntityKind, Session, Turn, guess_kind
from pegasus.errors import NetworkError, RateLimitError, SearchError
from pegasus.nlp.intent import Intent, detect_intent
from pegasus.nlp.question import AnswerType, ParsedQuestion, QType, parse_question, strip_determiners
from pegasus.nlp.text import capitalize_first, content_terms, expand_slang, normalize, tokenize
from pegasus.personality import smalltalk
from pegasus.personality.persona import Persona
from pegasus.ranking.scorer import rank
from pegasus.search.manager import Evidence, SearchManager

_NAME_TELL = re.compile(r"^(?:my name is|my name's|call me|i am called|i'm called)\s+([A-Za-z][A-Za-z' \-]{0,40})\W*$",
                        re.IGNORECASE)
_NAME_ASK = re.compile(r"^(?:what(?:'s| is) my name|who am i|do you (?:know|remember) my name)\W*$", re.IGNORECASE)
_PLACE_ATTRIBUTES = {"capital", "population", "area", "gdp", "president", "prime minister", "mayor",
                     "currency", "language", "flag", "king", "queen"}
# "more", "tell me more", "go on", "details please" right after an answer.
MORE_RE = re.compile(r"^(?:(?:ok|okay|and|so)\s+)?(?:(?:tell|show|give) me\s+)?(?:(?:some|a (?:bit|little))\s+)?"
                     r"(?:more|more details?|more info(?:rmation)?|details?|elaborate|go on|continue|"
                     r"what else|anything else)(?:\s+(?:please|pls|plz))?[\s?!.]*$", re.IGNORECASE)

_DECLINE = re.compile(r"^(?:no+|nope|nah)\b[\s,!.]*(?P<rest>.*)$", re.IGNORECASE)
# "for marks", "because...": a continuation of the conversation, not a topic to look up.
_FRAGMENT_START = re.compile(r"^(?:for|to|with|about|because|since|as|of|in|on|at|by|from|and|but|or|so)\b",
                             re.IGNORECASE)
_SECOND_PERSON = re.compile(r"\b(?:you|your|yours|yourself|you're)\b")
# Words that make a short message conversational rather than a topic to look up.
_CONVERSATIONAL = {"yet", "maybe", "later", "now", "sure", "really", "whatever", "nothing", "something",
                   "anything", "idk", "hmm", "lol", "cool", "okay", "ok", "yeah", "yes", "no", "not", "never",
                   "always", "still", "already", "again", "too", "well", "right", "fine", "good", "bad",
                   "thing", "stuff", "bro", "dude", "please", "pls", "hey", "hi", "hello", "wow", "nice"}
_VERBISH = re.compile(r"\b(?:is|are|was|were|am|be|been|have|has|had|do|does|did|i|you|we|my|your|"
                      r"think|feel|like|love|hate|want|need)\b", re.IGNORECASE)


class Pegasus:
    """The chatbot. Create one per session and call :meth:`handle` for each message."""

    def __init__(self, config: Config | None = None, search: SearchManager | None = None,
                 persona: Persona | None = None, session: Session | None = None,
                 rng: random.Random | None = None) -> None:
        self.config = config or Config()
        self.search = search or SearchManager(self.config)
        self.persona = persona or Persona(rng)
        self.session = session or Session(self.config.history_limit, self.config.auto_search,
                                          self.config.creator_name)

    # ------------------------------------------------------------------
    def handle(self, message: str) -> Response:
        """Process one user message and return PEGASUS's reply."""
        message = expand_slang(normalize(message))
        resolved_text = message

        response: Response | None = None
        extras, self.session.more = self.session.more, None
        if extras is not None and MORE_RE.match(message.strip()):
            response, self.session.more = compose_more(extras, self.persona)
        if response is None and self.session.pending is not None:
            response = self._handle_clarification_reply(message)

        if response is None:
            result = detect_intent(message)
            response = self._handle_intent(result.intent, result.remainder)
            if result.greeted and result.intent not in (Intent.GREETING,):
                user = self.session.memory.recall("name", "")
                response.text = self.persona.say("greeting_prefix", name=user) + response.text
            resolved_text = response.debug[0][len("resolved: "):] if response.debug and \
                response.debug[0].startswith("resolved: ") else message

        self.session.add_turn(Turn(message, resolved_text, response.text, response.kind.value,
                                   list(response.sources)))
        return response

    # ------------------------------------------------------------------
    def _handle_intent(self, intent: Intent, text: str) -> Response:
        session = self.session
        user = session.memory.recall("name", "")
        say = self.persona.say
        previous_topic, session.self_topic = session.self_topic, None

        # "no, I'm talking to you": decline the pending offer, then handle the rest.
        declined = _DECLINE.match(text)
        if session.offer and declined and declined.group("rest"):
            session.offer = None
            rest = detect_intent(declined.group("rest"))
            session.self_topic = previous_topic
            return self._handle_intent(rest.intent, rest.remainder)

        # 1. Explicit search requests: "search ...", "look up ...", "yes" after an offer.
        query = self._search_request(intent, text)
        if query is not None:
            session.offer = None
            if not query:
                session.awaiting_query = True
                return Response(say("ask_query", name=user))
            return self._answer_question(query)
        if session.awaiting_query:
            session.awaiting_query = False
            if intent in (Intent.QUESTION, Intent.STATEMENT) and not smalltalk.reply(text, session, self.persona):
                return self._answer_question(text)
        if intent == Intent.DENY and session.offer:
            session.offer = None
            return Response(say("offer_declined", name=user))
        session.offer = None

        simple = {
            Intent.EMPTY: "empty", Intent.GREETING: "greeting", Intent.FAREWELL: "farewell",
            Intent.THANKS: "thanks", Intent.HOW_ARE_YOU: "how_are_you", Intent.ABOUT_BOT: "about_bot",
            Intent.CAPABILITIES: "capabilities", Intent.AFFIRM: "affirm", Intent.DENY: "deny",
            Intent.PRAISE: "praise", Intent.COMPLAINT: "complaint",
        }
        if intent in simple:
            return Response(say(simple[intent], name=user), end_conversation=intent == Intent.FAREWELL)
        if intent == Intent.JOKE:
            return Response(self.persona.joke())

        name_match = _NAME_TELL.match(text)
        if name_match:
            name = " ".join(w.capitalize() for w in name_match.group(1).split())
            session.memory.remember("name", name)
            return Response(say("name_learned", user=name))
        if _NAME_ASK.match(text):
            return Response(say("name_recall", user=user) if user else say("name_unknown"))

        # 2. Talk about PEGASUS or about the user, and mode switches.
        session.self_topic = previous_topic
        chat = smalltalk.reply(text, session, self.persona)
        session.self_topic = chat.topic if chat else None
        if chat is not None:
            if chat.chat_mode is not None:
                session.auto_search = not chat.chat_mode
            return Response(chat.text)

        # 3. Questions about the world ("what is the...", "who wrote...", "when did...") are
        #    requests for facts, so PEGASUS searches. Questions about PEGASUS himself were
        #    already answered by small talk above and never reach this point.
        if intent == Intent.QUESTION:
            return self._answer_question(text)

        # 4. Statements.
        words = tokenize(text)
        topical = [w for w in words if w not in _CONVERSATIONAL]
        looks_like_topic = (len(words) <= 5 and topical and content_terms(" ".join(topical))
                            and not _VERBISH.search(text) and not _FRAGMENT_START.match(text)
                            and not _SECOND_PERSON.search(smalltalk.standardise(text)))
        if looks_like_topic and session.auto_search:
            return self._answer_question(text)
        reaction = smalltalk.react(text, session, self.persona)
        if reaction:
            return Response(reaction)
        if looks_like_topic:
            return self._offer(text)
        return Response(say("chat_statement"))

    # ------------------------------------------------------------------
    def _search_request(self, intent: Intent, text: str) -> str | None:
        """Return the query if the user asked PEGASUS to search ("" = asked, but said no query)."""
        offer = self.session.offer
        if intent == Intent.AFFIRM and offer:
            return offer
        request = smalltalk.search_request(text)
        if request is None:
            return None
        if request.lower() in ("", "it", "that", "this", "it up", "that up", "for it", "for that") and offer:
            return offer
        if request.lower() in ("it", "that", "this", "it up", "that up", "for it", "for that"):
            last = self.session.last_question
            return last.text if last else ""
        return request

    def _offer(self, text: str) -> Response:
        """Offer to search for a bare topic ("black holes") instead of searching unasked."""
        resolution = resolve(text, self.session)
        if resolution.unresolved and not resolution.replacements:
            # "do you know who they are?" with nothing to connect "they" to.
            return Response(self.persona.say("no_subject"))
        query = resolution.text.rstrip("?.! ")
        self.session.offer = query
        response = Response(self.persona.say("offer_search", q=query))
        response.debug = [f"resolved: {resolution.text}", "offer: waiting for the user to say yes"]
        return response

    # ------------------------------------------------------------------
    def _answer_question(self, text: str, topic: str | None = None,
                         question: ParsedQuestion | None = None) -> Response:
        say = self.persona.say
        resolution = Resolution(text) if question else resolve(text, self.session)
        if question is None:
            question = parse_question(resolution.text)
        debug = [f"resolved: {resolution.text}",
                 f"parsed: type={question.qtype.value} answer={question.answer_type.value} "
                 f"subject={question.subject!r} entity={question.entity!r} predicate={question.predicate!r}"]

        # A question that is only an unresolved pronoun ("what is it?") has no subject.
        subject_terms = set(content_terms(question.subject))
        if resolution.unresolved and not resolution.replacements and \
                (not subject_terms or tokenize(question.subject) == [w.lower() for w in resolution.unresolved]):
            return Response(say("no_subject"), ResponseKind.UNKNOWN, debug=debug)
        if not content_terms(question.text):
            return Response(say("no_subject"), ResponseKind.UNKNOWN, debug=debug)

        # Re-use the meaning the user already chose for an ambiguous word.
        topic = topic or self.session.memory.recall(f"topic:{question.topic_query.lower()}")

        try:
            evidence = self.search.gather(question, topic=topic, allow_ambiguity=topic is None)
        except NetworkError as exc:
            return Response(say("offline"), ResponseKind.ERROR, debug=debug + [f"error: {exc}"])
        except RateLimitError as exc:
            return Response(say("rate_limited"), ResponseKind.ERROR, debug=debug + [f"error: {exc}"])
        except SearchError as exc:
            return Response(say("search_failed"), ResponseKind.ERROR, debug=debug + [f"error: {exc}"])
        debug += [f"error: {e}" for e in evidence.errors]

        if evidence.ambiguous and evidence.wiki and evidence.wiki.options:
            term = question.topic_query
            self.session.pending = Clarification(evidence.wiki.options, question, term)
            response = compose_clarification(term, evidence.wiki.options, self.persona)
            response.debug = debug
            return response

        ranked = rank(question, evidence.documents, self.config)
        for c in ranked[:5]:
            parts = " ".join(f"{k}={v:.2f}" for k, v in c.parts.items())
            debug.append(f"candidate {c.score:.2f} [{parts}] {c.document.domain}: {c.text[:90]}")

        response = compose_answer(question, ranked, self.config, self.persona)
        response.debug = debug
        response.assumptions = [f"I took \"{old}\" to mean {new}." for old, new in resolution.replacements
                                if not resolution.followup]
        if resolution.followup and resolution.replacements:
            response.assumptions.append(f"I read that as: {capitalize_first(resolution.text)}?")

        self._update_context(question, evidence, response, ranked[0] if ranked else None, topic)
        self.session.more = list(response.more) if response.kind == ResponseKind.ANSWER else None
        return response

    # ------------------------------------------------------------------
    def _handle_clarification_reply(self, message: str) -> Response | None:
        """If the user is choosing between offered meanings, continue that question."""
        pending = self.session.pending
        assert pending is not None
        choice: str | None = None
        cleaned = message.strip().rstrip(".!").lower()
        number = re.fullmatch(r"(?:number\s+|option\s+|the\s+)?(\d+)(?:st|nd|rd|th)?", cleaned)
        ordinals = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5}
        ordinal = re.fullmatch(r"(?:the\s+)?(first|second|third|fourth|fifth)(?: one)?", cleaned)
        if number:
            index = int(number.group(1))
            if 1 <= index <= len(pending.options):
                choice = pending.options[index - 1]
        elif ordinal:
            index = ordinals[ordinal.group(1)]
            if index <= len(pending.options):
                choice = pending.options[index - 1]
        else:
            words = set(content_terms(cleaned)) - set(content_terms(pending.term))
            best, best_overlap = None, 0
            for option in pending.options:
                overlap = len(words & set(content_terms(option)))
                if cleaned and cleaned in option.lower():
                    overlap += 2
                if overlap > best_overlap:
                    best, best_overlap = option, overlap
            if best is not None and len(tokenize(cleaned)) <= 6:
                choice = best

        self.session.pending = None
        if choice is None:
            return None                     # not an answer to our question: treat as new message
        self.session.memory.remember(f"topic:{pending.term.lower()}", choice)
        question = pending.question
        response = self._answer_question(question.text, topic=choice, question=question)
        response.assumptions.insert(0, f"Showing results for {choice}.")
        return response

    # ------------------------------------------------------------------
    def _update_context(self, question: ParsedQuestion, evidence: Evidence, response: Response,
                        top, topic: str | None) -> None:
        """Remember what this question was about, for pronouns in later questions."""
        session = self.session
        session.last_question = question
        entity = topic or strip_determiners(question.entity)
        kind = EntityKind.UNKNOWN
        wiki_doc = evidence.wiki.document if evidence.wiki and evidence.wiki.document else None
        if wiki_doc and wiki_doc.paragraphs and set(content_terms(entity)) & set(content_terms(wiki_doc.title)):
            kind = guess_kind(wiki_doc.paragraphs[0])
        if kind == EntityKind.UNKNOWN:
            if question.qtype == QType.WHO and question.answer_type == AnswerType.DEFINITION:
                kind = EntityKind.PERSON
            elif question.attribute in _PLACE_ATTRIBUTES:
                kind = EntityKind.PLACE
        session.add_mention(entity, kind)

        # "Who founded Tesla?" -> the answer (a person) becomes the newest "he/she".
        if response.kind == ResponseKind.ANSWER and top is not None and top.value and \
                question.answer_type == AnswerType.PERSON:
            session.add_mention(top.value, EntityKind.PERSON)
