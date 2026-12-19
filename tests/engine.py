"""Run with python tests/engine.py. Creates a disposable SQLite database."""

import os, sys, tempfile, json
from pathlib import Path
from unittest.mock import patch
from io import BytesIO

with tempfile.TemporaryDirectory() as tmp:
    os.environ["TL_DB"] = str(Path(tmp) / "demo.db")
    os.environ["TL_SEND_SYNTHETIC"] = "NO"
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
    import main
    from intelligence import report, answer
    from extract import extract

    with main.closing(main.connect()) as db:
        main.showcase(main.Response(), db)
        p = json.loads(db.execute("SELECT body FROM loans").fetchone()[0])["snapshot"]
        uid = db.execute("SELECT uid FROM loans").fetchone()[0]
        r = report(db, p, uid)
        assert len(r["rows"]) == 6 and r["months"]["2026-03"]["net"] == -6000
        assert sum(v["net"] for v in r["months"].values()) == 57000
        assert any(f["key"] == "panLast4" and f["value"] == "111A" for f in r["facts"])
        assert any("19.02 km" in x["detail"] for x in r["checks"])
        assert "83,000" in answer("Average monthly credits", r)["text"]
        assert "Thane" in answer("Why flagged?", r)["text"]
        assert not answer("passport expiry", r)["refs"]
        assert extract(b"%PDF-invalid", "application/pdf")["warnings"]
        with patch(
            "extract.extract", side_effect=AssertionError("Unexpected second OCR pass")
        ):
            p["files"]["response7"] = p["files"]["statement"]
            p["businessAddress"] = "Thane"
            r2 = report(db, p, uid)
            assert len(r2["rows"]) == 6 and any(
                f["title"] == "Repeated file" for f in r2["checks"]
            )
            assert any(
                f["title"] == "Registered address" and f["status"] == "Match"
                for f in r2["checks"]
            )
        with patch.dict(
            os.environ, NVIDIA_API_KEY="test", TL_MODEL="test", TL_SEND_SYNTHETIC="YES"
        ), patch("urllib.request.urlopen") as mock:
            mock.return_value = BytesIO(
                b'{"choices":[{"message":{"content":"Thane [3]"}}]}'
            )
            assert answer("Why flagged?", r)["mode"].startswith("NVIDIA")
            mock.return_value = BytesIO(
                b'{"choices":[{"message":{"content":"Invalid [987]"}}]}'
            )
            assert "local retrieval" in answer("Why flagged?", r)["mode"]
    print(
        "PASS • local OCR, transactions, location, retrieval, cache, duplicates, recheck and mocked model citations"
    )
