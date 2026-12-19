"""Check automatic loading and fail-closed behavior without real credentials."""

import os, sys, tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import settings

with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ):
    path = Path(temp) / ".env"
    template = (Path(__file__).resolve().parents[1] / ".env.example").read_text()
    os.environ["NVIDIA_API_KEY"] = "stale"
    assert not settings.load_local_config(path)
    assert "NVIDIA_API_KEY" not in os.environ
    path.write_text(template)
    assert not settings.load_local_config(path)
    example = template.replace("NVIDIA_API_KEY=", "NVIDIA_API_KEY=nvapi-test")
    path.write_text(example, encoding="utf-8-sig")
    for _ in range(2):
        assert settings.load_local_config(path)
        assert os.environ["NVIDIA_API_KEY"] == "nvapi-test"
        assert settings.model() == settings.DEFAULT_MODEL
    assert not settings.load_local_config(path, local=True)
    path.write_text(example.replace("=YES", "=NO"))
    assert not settings.load_local_config(path)
    path.write_text(example + "NVIDIA_API_KEY=invalid\n")
    try:
        settings.load_local_config(path)
    except ValueError as e:
        assert "invalid" not in str(e) and not settings.enabled()
    else:
        raise AssertionError("Duplicate setting accepted")
print("PASS: missing, blank, repeated load, local override, opt out and invalid .env")
