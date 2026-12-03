"""The terminal reports OSC 7501 on the wire, without mixing it into the conversation."""
from __future__ import annotations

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


@pytest.mark.parametrize("result, final", [("replied", "done"), ("error", "error"), (None, "idle")])
def test_status_follows_the_interactive_turn(tmp_path, monkeypatch, result, final):
    monkeypatch.setenv("OPENAI_API_KEY", "fake-test-key")
    monkeypatch.setenv("HC_TERMINAL_ID", "test-terminal")
    states = []
    report = ui.Interactive.report_agent_status

    def observe(app, state):
        # Driver has no real terminal, even under a Herdr-launched pytest.
        assert app._status_output is None
        states.append(state)
        report(app, state)

    monkeypatch.setattr(ui.Interactive, "report_agent_status", observe)
    drv = Driver(session.create(tmp_path, interactive=True), tmp_path)
    try:
        def submit(*args, **kwargs):
            if result is None:
                raise Cancelled()
            return result, "test turn"

        monkeypatch.setattr(drv.app.agent, "submit", submit)
        drv.turn("test status")
        assert states == ["idle", "working", final]
        assert "7501" not in drv.out
    finally:
        drv.quit()
    assert states[-1] == "clear"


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
