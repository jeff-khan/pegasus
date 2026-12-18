"""The terminal interface: read a line, ask the engine, print the reply.

Run with ``python -m pegasus`` (or ``pegasus`` after ``pip install -e .``).
"""

from __future__ import annotations

import argparse
import os
import sys
import textwrap
from typing import Callable, TextIO

from pegasus import __version__
from pegasus.answer.composer import Response, ResponseKind
from pegasus.config import Config
from pegasus.engine import Pegasus

HELP_TEXT = """\
Talk to me about anything, including me. When you want facts, just ask:
  when was the Eiffel Tower built?         search who wrote Pride and Prejudice
  how tall is it?                          look for the population of Japan
  what about Big Ben?                      black holes  -> I'll offer to search; say "yes"

Commands:
  /help      show this help
  /search    search for something right now, e.g. /search capital of Peru
  /auto      also search bare topics without asking first (toggle)
  /more      show more detail on my last answer (or just say "more")
  /sources   show the sources of my last answer again
  /history   show this session's conversation
  /reset     forget this conversation (start fresh)
  /debug     turn debug details on or off (how I understood and ranked things)
  /quit      leave (also /exit, or Ctrl+C)"""


class Colors:
    """ANSI colour codes. Disabled when output is not a terminal or with --no-color."""

    def __init__(self, enabled: bool) -> None:
        self.enabled = enabled

    def _wrap(self, code: str, text: str) -> str:
        return f"\033[{code}m{text}\033[0m" if self.enabled else text

    def bot(self, text: str) -> str:
        return self._wrap("1;36", text)

    def you(self, text: str) -> str:
        return self._wrap("1;32", text)

    def dim(self, text: str) -> str:
        return self._wrap("2", text)

    def warn(self, text: str) -> str:
        return self._wrap("33", text)

    def link(self, text: str) -> str:
        return self._wrap("4;34", text)


def enable_windows_ansi() -> bool:
    """Turn on ANSI colour support in the Windows console. Returns success."""
    if os.name != "nt":
        return True
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        handle = kernel32.GetStdHandle(-11)          # STD_OUTPUT_HANDLE
        mode = ctypes.c_uint32()
        if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            return False
        return bool(kernel32.SetConsoleMode(handle, mode.value | 0x0004))  # ENABLE_VIRTUAL_TERMINAL_PROCESSING
    except Exception:
        return False


def _wrap_text(text: str, width: int, indent: str) -> str:
    lines = []
    for paragraph in text.split("\n"):
        if paragraph.startswith("  "):
            lines.append(indent + paragraph)   # keep pre-formatted lines (numbered options)
        else:
            lines.append(textwrap.fill(paragraph, width=width, initial_indent=indent,
                                       subsequent_indent=indent) or indent)
    return "\n".join(lines)


class ChatApp:
    """The read-eval-print loop. Input/output are injectable for testing."""

    def __init__(self, bot: Pegasus | None = None, *, color: bool = True, debug: bool = False,
                 input_func: Callable[[str], str] = input, out: TextIO | None = None) -> None:
        self.bot = bot or Pegasus()
        self.out = out or sys.stdout
        self.c = Colors(color)
        self.debug = debug
        self.input = input_func
        try:
            self.width = max(50, min(100, os.get_terminal_size().columns - 2))
        except OSError:
            self.width = 90

    def print(self, text: str = "") -> None:
        print(text, file=self.out, flush=True)

    def show(self, response: Response) -> None:
        name = self.c.bot("PEGASUS:")
        body = _wrap_text(response.text, self.width, "  ")
        self.print(f"{name}\n{body}")
        for note in response.assumptions:
            self.print(self.c.dim(f"  ({note})"))
        if response.sources:
            label = "Sources:" if response.kind == ResponseKind.ANSWER else "You could look here:"
            self.print(self.c.dim(f"  {label}"))
            for s in response.sources:
                self.print(f"  [{s.number}] {s.title}\n      {self.c.link(s.url)}")
        if self.debug and response.debug:
            self.print(self.c.dim("  -- debug --"))
            for line in response.debug:
                self.print(self.c.dim(f"  {line}"))
        self.print()

    def command(self, text: str) -> bool:
        """Handle a /command. Returns False when the app should exit."""
        cmd = text.split()[0].lower()
        if cmd in ("/quit", "/exit", "/q"):
            self.print(self.c.bot("PEGASUS: ") + self.bot.persona.say("farewell"))
            return False
        if cmd == "/help":
            self.print(HELP_TEXT + "\n")
        elif cmd == "/search":
            query = text[len("/search"):].strip()
            if not query:
                self.print(self.c.dim("Tell me what to search for, e.g. /search capital of Peru\n"))
            else:
                self.show(self.bot.handle(f"search {query}"))
        elif cmd == "/more":
            self.show(self.bot.handle("more"))
        elif cmd == "/auto":
            session = self.bot.session
            session.auto_search = not session.auto_search
            mode = "search topics without asking" if session.auto_search else "offer before searching a bare topic"
            self.print(self.c.dim(f"Mode: {mode}.\n"))
        elif cmd == "/reset":
            self.bot.session.reset()
            self.print(self.c.dim("Conversation forgotten. Let's start fresh.\n"))
        elif cmd == "/debug":
            self.debug = not self.debug
            self.print(self.c.dim(f"Debug details {'on' if self.debug else 'off'}.\n"))
        elif cmd == "/sources":
            sources = self.bot.session.last_sources
            if not sources:
                self.print(self.c.dim("No sources yet.\n"))
            for s in sources:
                self.print(f"  [{s.number}] {s.title}\n      {self.c.link(s.url)}")
            self.print()
        elif cmd == "/history":
            if not self.bot.session.turns:
                self.print(self.c.dim("Nothing yet.\n"))
            for turn in self.bot.session.turns:
                self.print(self.c.you("You: ") + turn.user_text)
                first_line = turn.reply.split("\n")[0]
                self.print(self.c.bot("PEGASUS: ") + textwrap.shorten(first_line, 100))
            self.print()
        else:
            self.print(self.c.warn(f"Unknown command {cmd}. Type /help for the list.\n"))
        return True

    def run(self) -> int:
        self.print(self.c.bot(f"PEGASUS v{__version__}") + self.c.dim(
            "  - your independent terminal companion. Type /help for help, /quit to leave."))
        self.print()
        while True:
            try:
                line = self.input(self.c.you("You: "))
            except (EOFError, KeyboardInterrupt):
                self.print()
                self.print(self.c.bot("PEGASUS: ") + self.bot.persona.say("farewell"))
                return 0
            line = line.strip()
            if not line:
                continue
            if line.startswith("/"):
                if not self.command(line):
                    return 0
                continue
            try:
                response = self.bot.handle(line)
            except KeyboardInterrupt:
                self.print(self.c.warn("\n  (Search cancelled.)\n"))
                continue
            except Exception as exc:  # last line of defence: never crash the chat
                self.print(self.c.warn(f"  Sorry, something went wrong inside me: {type(exc).__name__}: {exc}\n"))
                continue
            self.show(response)
            if response.end_conversation:
                return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pegasus", description="PEGASUS terminal chatbot")
    parser.add_argument("--no-color", action="store_true", help="disable coloured output")
    parser.add_argument("--debug", action="store_true", help="show how questions are understood and ranked")
    parser.add_argument("--auto-search", action="store_true",
                        help="search every question straight away (default: only when asked)")
    parser.add_argument("--no-web", action="store_true", help="use Wikipedia only (no general web search)")
    parser.add_argument("--no-wikipedia", action="store_true", help="use general web search only")
    parser.add_argument("--diagnose", action="store_true",
                        help="check Wikipedia and each web search engine, then exit")
    parser.add_argument("--version", action="version", version=f"PEGASUS {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    config = Config()
    config.use_web = not args.no_web
    config.use_wikipedia = not args.no_wikipedia
    config.auto_search = args.auto_search
    if args.diagnose:
        from pegasus.cli.diagnose import run_diagnostics
        return run_diagnostics(config)
    # Make sure non-ASCII text (accents, symbols) prints on Windows consoles.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(errors="replace")
            except Exception:
                pass
    color = not args.no_color and sys.stdout.isatty() and enable_windows_ansi() \
        and os.environ.get("NO_COLOR") is None
    app = ChatApp(Pegasus(config), color=color, debug=args.debug)
    return app.run()


if __name__ == "__main__":
    raise SystemExit(main())
