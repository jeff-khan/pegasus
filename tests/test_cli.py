import io

from pegasus.cli.app import ChatApp, main
from tests.fakes import make_bot


def run(lines, debug=False):
    feed = iter(lines)

    def fake_input(prompt):
        try:
            return next(feed)
        except StopIteration:
            raise EOFError

    out = io.StringIO()
    code = ChatApp(make_bot(), color=False, debug=debug, input_func=fake_input, out=out).run()
    return code, out.getvalue()


def test_chat_session_with_commands():
    code, out = run(["/help", "When was the Eiffel Tower built?", "/sources", "How tall is it?",
                     "/history", "/debug", "photosynthesis", "/reset", "/nonsense", "/quit"])
    assert code == 0
    assert "Commands:" in out
    assert "Sources:" in out and "https://en.wikipedia.org/wiki/Eiffel_Tower" in out
    assert "(I took \"it\" to mean Eiffel Tower.)" in out
    assert "You: When was the Eiffel Tower built?" in out          # history
    assert "-- debug --" in out and "parsed:" in out
    assert "Conversation forgotten" in out
    assert "Unknown command" in out


def test_search_and_auto_commands():
    code, out = run(["/auto", "/search when was the Eiffel Tower built", "/search", "/quit"])
    assert "Mode: offer before searching a bare topic." in out          # make_bot starts with auto search on
    assert "1887" in out
    assert "Tell me what to search for" in out


def test_goodbye_ends_and_eof_ends():
    code, out = run(["goodbye"])
    assert code == 0 and "PEGASUS:" in out
    code, out = run([])
    assert code == 0


def test_main_version(capsys):
    try:
        main(["--version"])
    except SystemExit as exit_:
        assert exit_.code == 0
    assert "PEGASUS" in capsys.readouterr().out


def test_diagnose_reports_each_engine(monkeypatch):
    from pegasus.cli import diagnose
    from pegasus.search.base import SearchResult

    monkeypatch.setattr(diagnose.WikipediaProvider, "search",
                        lambda self, q, n: [SearchResult("Eiffel Tower", "https://en.wikipedia.org/wiki/Eiffel_Tower")])

    def fake_run(self, client, query, max_results, backend):
        return [SearchResult("x", "https://x.com")] if backend == "mojeek" else []
    monkeypatch.setattr(diagnose.WebSearchProvider, "_run", fake_run)
    monkeypatch.setattr(diagnose, "installed_backends", lambda: {"duckduckgo", "mojeek"})
    monkeypatch.setattr("pegasus.search.web.installed_backends", lambda: {"duckduckgo", "mojeek"})
    out = io.StringIO()
    code = diagnose.run_diagnostics(out=out)
    text = out.getvalue()
    assert code == 0
    assert "[OK] Wikipedia" in text and "[OK] mojeek" in text and "[!!] duckduckgo: no results" in text


def test_more_command_shows_details():
    _, out = run(["how tall is the Eiffel Tower", "/more", "/quit"])
    assert "330 metres (1,083 ft)" in out
