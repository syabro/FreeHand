"""
OSC 7501 reply encoding and status transitions when stdout is not a terminal.
"""
from __future__ import annotations

import base64
import io

import pytest

from freehand import session, ui
from freehand.runtime.agent import Cancelled
from repl_driver import Driver


@pytest.mark.parametrize("state, reply, expected", [
    ("working", "", ""),
    ("done", "Готово: test=ok; ✅\n\x1b[31mDetails\x1b[0m\a\x9f", "Готово: test=ok; ✅ Details"),
    ("done", "é" * 200, "é" * 159 + "…"),
    ("done", "  \n\a", ""),
    ("done", "bad \ud800", "bad ?"),
])
def test_status_encodes_a_short_plain_reply_preview(state, reply, expected):
    """
    OSC 7501 previews are short, plain UTF-8 text.
    """
    wire = io.StringIO()
    app = object.__new__(ui.Interactive)
    app._status_output = wire

    app.report_agent_status(state, reply)

    frame = wire.getvalue()
    prefix, suffix = f"\x1b]7501;state={state}", "\x1b\\"
    if expected:
        assert frame.startswith(prefix + ":msg=") and frame.endswith(suffix)
        encoded = frame[len(prefix + ":msg="):-len(suffix)]
        assert base64.b64decode(encoded, validate=True).decode("utf-8") == expected
    else:
        assert frame == prefix + suffix


@pytest.mark.parametrize("result, final", [("error", "error"), (None, "idle")])
def test_status_after_a_failed_or_cancelled_turn(tmp_path, monkeypatch, result, final):
    """
    Failed and cancelled turns report distinct states without a reply preview.
    """
    monkeypatch.setenv("OPENAI_API_KEY", "fake-test-key")
    monkeypatch.setattr(ui.sys.stdout, "isatty", lambda: False)
    states = []

    def observe(app, state, summary=""):
        """
        Record status updates without writing them to a terminal.
        """
        assert app._status_output is None
        states.append((state, summary))

    monkeypatch.setattr(ui.Interactive, "report_agent_status", observe)
    drv = Driver(session.create(tmp_path, interactive=True), tmp_path)
    try:
        def submit(*args, **kwargs):
            """
            End the model turn with the case's error or cancellation.
            """
            if result is None:
                raise Cancelled()
            return result, "test turn"

        monkeypatch.setattr(drv.app.agent, "submit", submit)
        drv.turn("test status")
        assert states == [("idle", ""), ("working", ""), (final, "")]
    finally:
        drv.quit()
    assert states[-1] == ("clear", "")
