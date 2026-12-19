"""No external requests. Test the console prompt and the selected NVIDIA payload."""

import io, json, sys, os, tempfile
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import start, settings
from intelligence import answer

with patch.dict(os.environ, clear=False):
    os.environ.pop("TL_MODEL", None)
    report = dict(
        sources=[dict(name="Test", text="Registered address: Thane", ref=1)],
        checks=[],
        months={},
    )
    with patch("sys.stdin.isatty", return_value=True), patch(
        "getpass.getpass", side_effect=["", "placeholder"]
    ), patch("urllib.request.urlopen") as send:
        start.configure()
        assert not settings.enabled()
        assert answer("Address?", report)["mode"] == "Local retrieval"
        send.assert_not_called()
        start.configure()
        assert settings.enabled()
        send.return_value = io.BytesIO(
            b'{"choices":[{"message":{"content":"Thane [1]"}}]}'
        )
        assert answer("Office location?", report)["mode"].startswith("NVIDIA")
        request = send.call_args.args[0]
        payload = json.loads(request.data)
        assert (
            payload["model"] == settings.DEFAULT_MODEL
            and b"placeholder" not in request.data
        )
        assert request.get_header("Authorization") == "Bearer placeholder"
        send.side_effect = HTTPError(request.full_url, 429, "limited", {}, None)
        result = answer("Office location?", report)
        assert "429" in result["mode"] and "Thane" in result["text"]
print("PASS • local and hosted paths, prompt, model, citations, HTTP 429 fallback")
