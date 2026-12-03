"""The terminal reports OSC 7501 on the wire, without mixing it into the conversation."""
from __future__ import annotations

import base64
import io

import pytest

from freehand import session, ui
from freehand.runtime.agent import Cancelled
from repl_driver import Driver


def test_status_is_written_as_raw_osc_and_flushed():
    class Wire(io.StringIO):
        flushed = False

        def flush(self):
            self.flushed = True

    wire = Wire()
    app = object.__new__(ui.Interactive)
    app._status_output = wire
    app.report_agent_status("working")
    assert wire.getvalue() == "\x1b]7501;state=working\x1b\\"
    assert wire.flushed
    app._status_output = None
    app.report_agent_status("done")
    assert wire.getvalue() == "\x1b]7501;state=working\x1b\\"


@pytest.mark.parametrize("reply, expected", [
    ("Готово: test=ok; ✅\n\x1b[31mDetails\x1b[0m\a", "Готово: test=ok; ✅ Details"),
    ("é" * 200, "é" * 159 + "…"),
    ("  \n\a", ""),
])
def test_status_encodes_a_short_plain_reply_preview(reply, expected):
    wire = io.StringIO()
    app = object.__new__(ui.Interactive)
    app._status_output = wire
    app.report_agent_status("done", reply)
    frame = wire.getvalue()
    prefix, suffix = "\x1b]7501;state=done", "\x1b\\"
    if expected:
        assert frame.startswith(prefix + ":msg=") and frame.endswith(suffix)
        encoded = frame[len(prefix + ":msg="):-len(suffix)]
        assert base64.b64decode(encoded, validate=True).decode("utf-8") == expected
    else:
        assert frame == prefix + suffix


@pytest.mark.parametrize("result, final", [("replied", "done"), ("error", "error"), (None, "idle")])
def test_status_follows_the_interactive_turn(tmp_path, monkeypatch, result, final):
    monkeypatch.setenv("OPENAI_API_KEY", "fake-test-key")
    monkeypatch.setenv("HC_TERMINAL_ID", "test-terminal")
    states = []
    report = ui.Interactive.report_agent_status

    def observe(app, state, summary=""):
        # Driver has no real terminal, even under a Herdr-launched pytest.
        assert app._status_output is None
        states.append((state, summary))
        report(app, state, summary)

    monkeypatch.setattr(ui.Interactive, "report_agent_status", observe)
    drv = Driver(session.create(tmp_path, interactive=True), tmp_path)
    try:
        def submit(*args, **kwargs):
            if result is None:
                raise Cancelled()
            return result, "test turn"

        monkeypatch.setattr(drv.app.agent, "submit", submit)
        drv.turn("test status")
        assert states == [("idle", ""), ("working", ""), (final, "test turn" if final == "done" else "")]
        assert "7501" not in drv.out
    finally:
        drv.quit()
    assert states[-1] == ("clear", "")


def test_waiting_for_required_sign_in_is_blocked(tmp_path, monkeypatch):
    app = ui.Interactive(session.create(tmp_path, interactive=True), tmp_path)
    states = []
    monkeypatch.setattr(app, "report_agent_status", states.append)

    def cancel_login():
        assert states == ["blocked"]
        return False

    monkeypatch.setattr(app, "login", cancel_login)
    assert not app.login_required()
    assert states == ["blocked", "idle"]
