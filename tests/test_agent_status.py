import base64

from freehand.ui import encode_status_preview


def test_status_preview_is_short_and_safe():
    reply = "Готово: test=ok; ✅\n\x1b[31mDetails\x1b[0m\a\x9f\ud800 " + "x" * 200
    preview = base64.b64decode(encode_status_preview(reply), validate=True).decode("utf-8")
    assert preview.startswith("Готово: test=ok; ✅ Details ? ")
    assert len(preview) <= 160 and preview.endswith("…")
