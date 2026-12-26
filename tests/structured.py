"""Regression checks for cached transcripts, full identifier comparison and case guidance."""

import sys, json, sqlite3
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from intelligence import report
from assessment import assess
from workbench import guide
from fields import parse_page

db = sqlite3.connect(":memory:")
db.executescript(
    "create table files(id text,uid integer,data blob,mime text);create table analysis(fid text primary key,result text);"
)


def store(fid, text, confidence=99):
    db.execute("insert into files values(?,1,null,null)", (fid,))
    db.execute(
        "insert into analysis values(?,?)",
        (
            fid,
            json.dumps(
                dict(
                    pages=[
                        dict(
                            text=text, confidence=confidence, label="page", method="OCR"
                        )
                    ],
                    digest=fid,
                    media={},
                    warnings=[],
                )
            ),
        ),
    )


store("id", "Name\nAsha Shah\nPermanent Account Number Card\nABCPD1234F")
store(
    "match",
    "GSTIN\n27ABCPD1234F1Z5\nTrade Name\nSample Tools\nPrincipal Place of Business\nThane",
)
store(
    "conflict",
    "27ZZZPD1234F1Z5\nBusiness Name: Sample Tools\nRegistered Address: Thane",
)
store("unclear", "PAN: ABCPD1234F", 65)
store("proof", "Name: Asha Shah\n•••• •••• 1234")
store(
    "udyam",
    "UDYAM REGISTRATION NUMBER\nUDYAM-MH-01-1234567\nNAME OF ENTERPRISE\nSample Tools\nPAN Number: ABCPD1234F",
)
p = dict(
    fullName="Asha Shah",
    panLast4="234F",
    businessName="Sample Tools",
    businessAddress="Thane",
    businessType="Proprietorship",
    files={},
)


def run(gst, identity="id"):
    p["files"] = {
        slot: dict(id=fid)
        for slot, fid in dict(
            panFile=identity, aadhaarFile="proof", gstFile=gst
        ).items()
    }
    r = report(db, p, 1)
    return r, assess(p, r)


r, a = run("match")
assert a["parts"][0][1] == 30 and any(
    x["title"] == "Business PAN comparison" and x["status"] == "Match"
    for x in r["checks"]
), r
assert "ABCPD1234F" not in json.dumps(r["facts"][:2])
assert (
    "panFull" in db.execute("select result from analysis where fid='id'").fetchone()[0]
)
r, b = run("conflict")
assert b["readiness"] < a["readiness"] and "PANs differ" in b["reason"]
p["businessType"] = "Private Limited"
assert not any(
    x["title"] == "Business PAN comparison" for x in run("conflict")[0]["checks"]
)
p["businessType"] = "Proprietorship"
assert run("match", "unclear")[1]["parts"][0][1] == 20
p["files"] = {"udyamFile": dict(id="udyam"), "panFile": dict(id="id")}
r = report(db, p, 1)
assert any(
    f["key"] == "udyam" and f["value"] == "UDYAM-MH-01-1234567" for f in r["facts"]
)
assert any(
    x["title"] == "Business PAN comparison" and x["status"] == "Match"
    for x in r["checks"]
)
loan = dict(
    assessment=b, snapshot=p, status="Submitted", id="Test", history=[dict(note="")]
)
assert "PANs differ" in guide("why not approve", loan, [], True)["text"]
loan.update(status="Rejected", history=[dict(note="Missing invoice")])
assert "Missing invoice" in guide("why rejected?", loan, [], False)["text"]
print(
    "PASS structured fields, separated OCR lines, full PAN conflict, company exception, low confidence, Udyam and Tara"
)
