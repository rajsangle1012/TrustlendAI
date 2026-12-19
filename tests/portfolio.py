"""Offline integration regression using a disposable copy of the demo portfolio."""

from pathlib import Path
import sqlite3, sys, os, tempfile, shutil, csv, json
from fastapi.testclient import TestClient

base = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(base / "backend"))
with tempfile.TemporaryDirectory() as d:
    os.environ["TL_DB"] = str(Path(d) / "test.db")
    os.environ["TL_SEND_SYNTHETIC"] = "NO"
    shutil.copyfile(base / "backend" / "portfolio.seed", os.environ["TL_DB"])
    import main

    rows = list(csv.DictReader((base / "DEMO-ACCOUNTS.csv").open(encoding="utf-8-sig")))
    assert len(rows) == 64

    def login(email):
        c = TestClient(main.app)
        row = next(r for r in rows if r["Email"] == email + "@trustlend.test")
        assert c.post(
            "/api/auth/login", json={"email": row["Email"], "password": row["Password"]}
        ).is_success
        return c

    with main.closing(main.connect()) as db:
        for loan in db.execute("select * from loans"):
            body = json.loads(loan["body"])
            p = body["snapshot"]
            assert main.assess(p, main.report(db, p, loan["uid"])) == body["assessment"]
        assert db.execute("select count(*) from loans").fetchone()[0] == 60
        for u in db.execute("select * from users"):
            rec = next(r for r in rows if r["Email"] == u["email"])
            salt, h = u["secret"].split(":")
            assert main.digest(rec["Password"], salt) == h
    for n in range(1, 5):
        loans = login("lender" + str(n)).get("/api/state").json()["loans"]
        assert len(loans) == 15 and len({x["assessment"]["band"] for x in loans}) == 3
    l = login("lender1")
    borrower = login("borrower01")
    other = login("lender2")
    key = "TL-1001"

    def read(c):
        return c.get("/api/state").json()["loans"][0]

    f = read(borrower)["snapshot"]["files"]["statement"]["id"]
    assert (
        l.get("/api/file/" + f).status_code == 200
        and other.get("/api/file/" + f).status_code == 403
    )
    for c in [other, login("borrower02")]:
        assert c.get("/api/evidence/" + key).status_code == 403
        assert c.post("/api/ask/" + key, json=dict(text="summary")).status_code == 403
        assert (
            c.post(
                "/api/journal/" + key, json=dict(kind="Note", note="wrong")
            ).status_code
            == 403
        )

    def post(c, path, **kw):
        return c.post("/api/" + path + "/" + key, json=kw)

    assert post(l, "journal", kind="Flag", note="internal only").is_success
    assert "internal only" not in borrower.get("/api/state").text
    assert "internal only" not in post(borrower, "ask", text="next steps").text
    assert (
        post(l, "loans", version=1, status="Approved", note="attempt").status_code
        == 409
    )
    assert post(l, "journal", kind="Resolve", note="checked", target=1).is_success
    assert post(
        l,
        "loans",
        version=1,
        status="Request documents",
        note="Need supporting voucher",
    ).is_success
    assert "Need supporting voucher" in post(borrower, "ask", text="status").text
    assert post(
        borrower, "loans", version=2, status="Resubmitted", note="done"
    ).is_success
    assert post(
        l, "loans", version=3, status="Approved", note="verified by reviewer"
    ).is_success
    assert read(borrower)["status"] == "Approved"
    assert "TL-1003" in l.post("/api/ask/workspace", json={"text": "site visits"}).text
    assert "Cash-flow risk" in post(l, "ask", text="Explain score").text
    print(
        "PASS: 64 passwords, all 60 case assessments, routing, access, flags, private notes, approval controls, return, resubmit, Tara"
    )
