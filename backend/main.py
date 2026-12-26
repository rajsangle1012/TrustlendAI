"""TrustLendAI • local, synthetic-data demonstration."""

import shutil
from settings import enabled, model
from assessment import assess
from workbench import guide, queue_reply
import hashlib, hmac, json, os, secrets, sqlite3, time
from pathlib import Path
from datetime import datetime, timezone
from contextlib import closing
from typing import Literal
from fastapi import FastAPI, Depends, HTTPException, Request, UploadFile, Response
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

root = Path(__file__).resolve().parent
db_path = os.getenv("TL_DB", str(root / "workbench.sqlite"))
if "TL_DB" not in os.environ and not Path(db_path).exists():
    temp = root / ("initial-" + secrets.token_hex(6) + ".sqlite")
    shutil.copyfile(root / "portfolio.seed", temp)
    try:
        os.link(temp, db_path)
    except FileExistsError:
        pass
    except OSError:
        if not Path(db_path).exists():
            temp.rename(db_path)
    finally:
        temp.unlink(missing_ok=True)

app = FastAPI(title="TrustLendAI sandbox")
banks = [
    "TrustLend Demo Bank",
    "National MSME Finance",
    "Unity Business Bank",
    "Growth Capital Partners",
]
actions = [
    "Under review",
    "Request documents",
    "Return for correction",
    "Physical underwriting",
    "Approved",
    "Rejected",
]
slots = {
    "panFile",
    "aadhaarFile",
    "gstFile",
    "udyamFile",
    "registrationFile",
    "selfieVideo",
    "businessPhoto",
    "businessVideo",
    "statement",
    "extra",
}


def now():
    return datetime.now(timezone.utc).isoformat()


class WorkspaceDB(sqlite3.Connection):
    visitor = None


def connect():
    db = sqlite3.connect(
        db_path, timeout=10, check_same_thread=False, factory=WorkspaceDB
    )
    db.row_factory = sqlite3.Row
    return db


with closing(connect()) as db:
    db.executescript("""
    CREATE TABLE IF NOT EXISTS review_links(loan TEXT PRIMARY KEY,code TEXT UNIQUE);
    CREATE TABLE IF NOT EXISTS review_access(loan TEXT, visitor TEXT, PRIMARY KEY(loan,visitor));
    CREATE TABLE IF NOT EXISTS journal(id INTEGER PRIMARY KEY,loan TEXT,kind TEXT,note TEXT,at TEXT,author TEXT,resolved INTEGER DEFAULT 0);
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,email TEXT UNIQUE,secret TEXT,name TEXT,role TEXT,bank TEXT,profile TEXT DEFAULT '{}');
    CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,uid INTEGER,expires REAL);
    CREATE TABLE IF NOT EXISTS files(id TEXT PRIMARY KEY,uid INTEGER,name TEXT,mime TEXT,data BLOB);
    CREATE TABLE IF NOT EXISTS loans(id TEXT PRIMARY KEY,uid INTEGER,bank TEXT,body TEXT,status TEXT,history TEXT);
    CREATE INDEX IF NOT EXISTS bank_idx ON loans(bank);
    CREATE INDEX IF NOT EXISTS owner_idx ON loans(uid);
    """)


def session_db():
    with closing(connect()) as db:
        with db:
            yield db


DB = Depends(session_db)


def check(ok, msg="Access denied", code=403):
    if not ok:
        raise HTTPException(code, msg)


def digest(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 400000).hex()


def current(req: Request, db=DB):
    row = db.execute(
        "SELECT users.* FROM users JOIN sessions ON users.id=sessions.uid WHERE token=? AND expires>?",
        (req.cookies.get("tl"), time.time()),
    ).fetchone()
    check(row, "Please sign in again", 401)
    return row


User = Depends(current)


class Credentials(BaseModel):
    email: str = Field(max_length=150, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(default="", max_length=90)


@app.post("/api/auth/{mode}")
def auth(
    mode: Literal["register", "login"], data: Credentials, response: Response, db=DB
):
    email = data.email.lower()
    if mode == "register":
        check(data.name.strip(), "Enter a name", 422)
        salt = secrets.token_hex(16)
        try:
            db.execute(
                "INSERT INTO users(email,secret,name) VALUES(?,?,?)",
                (email, salt + ":" + digest(data.password, salt), data.name.strip()),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(409, "Email already registered. Sign in instead.")
    row = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    if mode == "login":
        salt, key = row["secret"].split(":") if row else ("dummy", "")
        check(
            hmac.compare_digest(key, digest(data.password, salt)) and row,
            "Incorrect email or password",
            401,
        )
    return open_session(row["id"], db, response)


def open_session(uid, db, response):
    token = secrets.token_urlsafe(32)
    db.execute("INSERT INTO sessions VALUES(?,?,?)", (token, uid, time.time() + 28800))
    response.set_cookie("tl", token, httponly=True, samesite="strict", max_age=28800)
    return True


@app.post("/api/logout")
def logout(req: Request, response: Response, db=DB):
    db.execute("DELETE FROM sessions WHERE token=?", (req.cookies.get("tl"),))
    response.delete_cookie("tl")
    return True


def internal(db, key):
    entries = [
        dict(row)
        for row in db.execute(
            "SELECT id,kind,note,at,author,resolved FROM journal WHERE loan=? ORDER BY id DESC",
            (key,),
        )
    ]
    return entries, [x for x in entries if x["kind"] == "Flag" and not x["resolved"]]


class Entry(BaseModel):
    kind: Literal["Flag", "Note", "Resolve"]
    note: str = Field(min_length=1, max_length=900)
    target: int | None = None


@app.post("/api/journal/{key}")
def annotate(key: str, data: Entry, u=User, db=DB):
    db.execute("BEGIN IMMEDIATE")
    row = db.execute("SELECT bank,status FROM loans WHERE id=?", (key,)).fetchone()
    check(
        row and u["role"] == "lender" and row["bank"] == u["bank"] and visible(db, key)
    )
    check(data.note.strip(), "Enter your reasoning", 422)
    check(row["status"] not in ["Approved", "Rejected"], "Case closed", 409)
    if data.kind == "Resolve":
        check(
            db.execute(
                "UPDATE journal SET resolved=1 WHERE id=? AND loan=? AND kind='Flag' AND resolved=0",
                (data.target, key),
            ).rowcount,
            "Flag is no longer open",
            409,
        )
    label = (
        f"Flag #{data.target} • " if data.kind == "Resolve" else ""
    ) + data.note.strip()
    db.execute(
        "INSERT INTO journal(loan,kind,note,at,author) VALUES(?,?,?,?,?)",
        (key, data.kind, label, now(), u["name"]),
    )
    return True


def visible(db, key):
    if not getattr(db, "visitor", None):
        return True
    return db.execute(
        "SELECT 1 FROM review_links WHERE loan=?", (key,)
    ).fetchone() is None or bool(
        db.execute(
            "SELECT 1 FROM review_access WHERE loan=? AND visitor=?", (key, db.visitor)
        ).fetchone()
    )


class Access(BaseModel):
    code: str = Field(min_length=12, max_length=48)


@app.post("/api/unlock")
def unlock(data: Access, u=User, db=DB):
    check(u["role"] == "lender" and getattr(db, "visitor", None))
    row = db.execute(
        "SELECT loan FROM review_links JOIN loans ON loan=id WHERE bank=? AND code=?",
        (u["bank"], data.code.strip()),
    ).fetchone()
    check(row, "Check the lender and the case code.", 403)
    db.execute(
        "INSERT OR IGNORE INTO review_access VALUES(?,?)", (row["loan"], db.visitor)
    )
    return True


@app.get("/api/state")
def state(u=User, db=DB):
    loans = []
    locked = []
    if u["role"]:
        condition, value = (
            ("bank", u["bank"]) if u["role"] == "lender" else ("uid", u["id"])
        )
        for r in db.execute(
            f"SELECT * FROM loans WHERE {condition}=? ORDER BY rowid DESC", (value,)
        ):
            if u["role"] == "lender" and not visible(db, r["id"]):
                locked.append(r["id"])
                continue
            item = json.loads(r["body"])
            if u["role"] == "borrower" and getattr(db, "visitor", None):
                link = db.execute(
                    "SELECT code FROM review_links WHERE loan=?", (r["id"],)
                ).fetchone()
                if link:
                    item["reviewCode"] = link[0]
            if "assessment" not in item or (
                r["status"] not in ("Approved", "Rejected")
                and item.get("rulesVersion") != 2
            ):
                item["assessment"] = assess(
                    item["snapshot"], report(db, item["snapshot"], r["uid"])
                )
            if u["role"] == "lender":
                item["journal"], item["flags"] = internal(db, r["id"])
            loans.append(
                dict(
                    id=r["id"],
                    bank=r["bank"],
                    status=r["status"],
                    history=json.loads(r["history"]),
                    **item,
                )
            )
    return dict(
        name=u["name"],
        email=u["email"],
        role=u["role"],
        bank=u["bank"],
        profile=json.loads(u["profile"]),
        banks=banks,
        actions=actions,
        loans=loans,
        locked=locked,
        hosted=bool(getattr(db, "visitor", None)),
        taraModel=model() if enabled() else None,
    )


@app.post("/api/role/{role}")
def role(role: Literal["borrower", "lender"], u=User, db=DB):
    check(
        not u["role"] and role == "borrower",
        "Use an assigned staff account for lender access.",
    )
    db.execute("UPDATE users SET role=? WHERE id=? AND role IS NULL", (role, u["id"]))
    return True


def validate_profile(p, u, db):
    fields = [
        "fullName",
        "email",
        "phone",
        "businessName",
        "businessType",
        "businessAddress",
        "businessAge",
        "turnover",
        "panLast4",
        "aadhaarLast4",
        "bank",
        "accountType",
        "accountHolder",
        "accountLast4",
    ]
    check(
        all(str(p.get(k, "")).strip() for k in fields) and p.get("consent") is True,
        "Complete the details and demo bank consent.",
        422,
    )
    f = p["files"]
    check(
        all(k in f for k in ["panFile", "aadhaarFile"])
        and any(k in f for k in ["udyamFile", "gstFile", "registrationFile"]),
        "Add both identity samples and a business document.",
        422,
    )


from fastapi import Form

live_slots = {"selfieVideo", "businessVideo", "businessPhoto"}
with closing(connect()) as db:
    db.executescript("""
    CREATE TABLE IF NOT EXISTS captures(fid TEXT PRIMARY KEY,slot TEXT,metadata TEXT);
    CREATE TABLE IF NOT EXISTS challenges(token TEXT PRIMARY KEY,uid INTEGER,slot TEXT,issued REAL);
    """)


@app.post("/api/camera/{slot}")
def challenge(slot: str, u=User, db=DB):
    check(slot in live_slots and u["role"] == "borrower")
    token = secrets.token_urlsafe(24)
    db.execute("DELETE FROM challenges WHERE issued<?", (time.time() - 120,))
    db.execute(
        "INSERT INTO challenges VALUES(?,?,?,?)", (token, u["id"], slot, time.time())
    )
    return dict(token=token)


class Stamp(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    accuracy: float = Field(gt=0, le=1000000)
    fix: float = Field(gt=0, allow_inf_nan=False)
    captured: float = Field(gt=0, allow_inf_nan=False)


@app.post("/api/live")
def live(file: UploadFile, token: str = Form(), stamp: str = Form(), u=User, db=DB):
    try:
        meta = Stamp.model_validate_json(stamp)
    except ValueError:
        raise HTTPException(422, "Location data incomplete. Retry capture.")
    db.execute("BEGIN IMMEDIATE")
    row = db.execute(
        "SELECT * FROM challenges WHERE token=? AND uid=?", (token, u["id"])
    ).fetchone()
    check(
        row and row["issued"] >= time.time() - 120,
        "Capture expired. Open the camera again.",
        409,
    )
    check(
        row["issued"] - 3 <= meta.captured / 1000 <= time.time() + 3
        and abs(meta.fix - meta.captured) <= 15000,
        "Location or device clock is stale. Retry.",
        422,
    )
    item = upload(file, u, db)
    slot = row["slot"]
    check(
        item["mime"]
        in (["image/jpeg"] if slot == "businessPhoto" else ["video/mp4", "video/webm"]),
        "Invalid camera format.",
        422,
    )
    data = dict(**meta.model_dump(), slot=slot, received=now())
    db.execute(
        "INSERT INTO captures VALUES(?,?,?)", (item["id"], slot, json.dumps(data))
    )
    db.execute("DELETE FROM challenges WHERE token=?", (token,))
    return dict(**item, capture=data)


def clean_file(fid, u, db):
    row = db.execute(
        "SELECT id,name,mime FROM files WHERE id=? AND uid=?", (fid, u["id"])
    ).fetchone()
    check(row)
    capture = db.execute("SELECT metadata FROM captures WHERE fid=?", (fid,)).fetchone()
    return dict(**dict(row), capture=json.loads(capture[0])) if capture else dict(row)


@app.put("/api/profile")
def profile(p: dict, u=User, db=DB):
    check(u["role"])
    bank = u["bank"]
    if u["role"] == "lender":
        bank = p.get("bankName")
        check(
            bank in banks
            and (not u["bank"] or bank == u["bank"])
            and p.get("employeeId"),
            "Select your demo institution and employee ID.",
            422,
        )
        p["completed"] = True
    else:
        p["files"] = {
            k: clean_file(v["id"], u, db)
            for k, v in p.get("files", {}).items()
            if k in slots and isinstance(v, dict) and isinstance(v.get("id"), str)
        }
        p.pop("location", None)
        for key, f in p["files"].items():
            if key in live_slots:
                loc = f.get("capture", {})
                check(loc.get("slot") == key, "Use live capture for media.", 422)
                p["location"] = "Capture-specific coordinates available with each file"
            else:
                check(
                    not f["mime"].startswith("video/"),
                    "Use a document or image here.",
                    422,
                )
        if p.get("completed"):
            validate_profile(p, u, db)
    db.execute(
        "UPDATE users SET profile=?, bank=? WHERE id=?", (json.dumps(p), bank, u["id"])
    )
    return True


@app.post("/api/file")
def upload(file: UploadFile, u=User, db=DB):
    check(u["role"] == "borrower")
    raw = file.file.read(16 * 1024 * 1024 + 1)
    check(len(raw) <= 16 * 1024 * 1024, "Maximum file size is 16 MB", 413)
    mime = next(
        (
            m
            for sig, m in [
                (b"%PDF-", "application/pdf"),
                (b"\xff\xd8\xff", "image/jpeg"),
                (b"\x89PNG\r\n\x1a\n", "image/png"),
                (b"\x1aE\xdf\xa3", "video/webm"),
            ]
            if raw.startswith(sig)
        ),
        None,
    )
    if raw[4:8] == b"ftyp":
        mime = "video/mp4"
    check(mime, "Select PDF, PNG, JPEG, WebM or MP4.", 415)
    fid = secrets.token_hex(16)
    db.execute(
        "INSERT INTO files VALUES(?,?,?,?,?)",
        (fid, u["id"], (file.filename or "sample")[:120], mime, raw),
    )
    return clean_file(fid, u, db)


@app.get("/api/file/{fid}")
def view(fid: str, u=User, db=DB):
    r = db.execute("SELECT * FROM files WHERE id=?", (fid,)).fetchone()
    check(r, "File unavailable", 404)
    if r["uid"] != u["id"]:
        check(
            u["role"] == "lender"
            and any(
                visible(db, a["id"])
                and fid
                in [
                    f["id"] for f in json.loads(a["body"])["snapshot"]["files"].values()
                ]
                for a in db.execute(
                    "SELECT id,body FROM loans WHERE bank=? AND uid=?",
                    (u["bank"], r["uid"]),
                )
            )
        )
    return Response(
        r["data"],
        media_type=r["mime"],
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
            "Content-Security-Policy": "sandbox",
        },
    )


class Loan(BaseModel):
    amount: int = Field(gt=0, le=1000000000)
    rate: float = Field(gt=0, le=100)
    months: int = Field(ge=1, le=360)
    purpose: str = Field(min_length=2, max_length=250)
    lenders: list[str] = Field(min_length=1, max_length=4)


@app.post("/api/loans")
def create(data: Loan, u=User, db=DB):
    p = json.loads(u["profile"])
    check(u["role"] == "borrower" and p.get("completed"), "Finish your profile first")
    validate_profile(p, u, db)
    assessment = assess(p, report(db, p, u["id"]))
    group = secrets.token_hex(5).upper()
    for bank in dict.fromkeys(data.lenders):
        check(bank in banks, "Unknown lender", 422)
        key = "TL-" + group + "-" + str(banks.index(bank) + 1)
        body = dict(
            snapshot=p,
            rulesVersion=2,
            assessment=assessment,
            **data.model_dump(exclude={"lenders"}),
        )
        db.execute(
            "INSERT INTO loans VALUES(?,?,?,?,?,?)",
            (
                key,
                u["id"],
                bank,
                json.dumps(body),
                "Submitted",
                json.dumps([dict(at=now(), status="Submitted", note="")]),
            ),
        )
        if getattr(db, "visitor", None):
            db.execute(
                "INSERT INTO review_links VALUES(?,?)", (key, secrets.token_urlsafe(12))
            )
            db.execute("INSERT INTO review_access VALUES(?,?)", (key, db.visitor))
    return True


class Update(BaseModel):
    status: str
    note: str = Field(max_length=1600)
    version: int
    attachment: str | None = None


@app.post("/api/loans/{key}")
def change(key: str, data: Update, u=User, db=DB):
    db.execute("BEGIN IMMEDIATE")
    r = db.execute("SELECT * FROM loans WHERE id=?", (key,)).fetchone()
    check(r and r["status"] not in ["Approved", "Rejected"])
    body = json.loads(r["body"])
    history = json.loads(r["history"])
    check(data.version == len(history), "Record changed. Refresh and retry.", 409)
    check(data.note.strip(), "Add remarks first.", 422)
    if u["role"] == "lender":
        check(u["bank"] == r["bank"] and data.status in actions and visible(db, key))
        if data.status == "Approved":
            check(
                not internal(db, key)[1],
                "Resolve open staff flags before approval.",
                409,
            )
    else:
        check(
            r["uid"] == u["id"]
            and r["status"] in actions[1:3]
            and data.status == "Resubmitted"
        )
        if data.attachment:
            body["snapshot"]["files"]["response" + str(len(history))] = clean_file(
                data.attachment, u, db
            )
            snap = body["snapshot"]
            body["assessment"] = assess(snap, report(db, snap, u["id"]))
    history.append(dict(at=now(), status=data.status, note=data.note.strip()))
    db.execute(
        "UPDATE loans SET status=?,history=?,body=? WHERE id=?",
        (data.status, json.dumps(history), json.dumps(body), key),
    )
    return True


from intelligence import report, answer

with closing(connect()) as db:
    db.execute("CREATE TABLE IF NOT EXISTS analysis(fid TEXT PRIMARY KEY,result TEXT)")


def dossier(scope, u, db):
    if scope == "profile":
        check(u["role"] == "borrower")
        return json.loads(u["profile"]), u["id"]
    row = db.execute("SELECT * FROM loans WHERE id=?", (scope,)).fetchone()
    check(
        row
        and (
            (u["role"] == "borrower" and u["id"] == row["uid"])
            or (
                u["role"] == "lender"
                and u["bank"] == row["bank"]
                and visible(db, scope)
            )
        )
    )
    return json.loads(row["body"])["snapshot"], row["uid"]


@app.post("/api/score")
def draft_score(p: dict, u=User, db=DB):
    check(u["role"] == "borrower")
    incoming = p.pop("files", {})
    check(isinstance(incoming, dict), "Invalid evidence", 422)
    draft = {k: v for k, v in p.items() if isinstance(v, (str, int, float, bool))}
    draft["files"] = {}
    for slot, entry in incoming.items():
        check(
            slot in slots
            and isinstance(entry, dict)
            and isinstance(entry.get("id"), str),
            "Invalid file",
            422,
        )
        f = clean_file(entry["id"], u, db)
        if slot in live_slots:
            check(
                f.get("capture", {}).get("slot") == slot, "Live capture required", 422
            )
        draft["files"][slot] = f
    return assess(draft, report(db, draft, u["id"]))


@app.get("/api/evidence/{scope}")
def evidence(scope: str, u=User, db=DB):
    p, uid = dossier(scope, u, db)
    return report(db, p, uid)


class Question(BaseModel):
    text: str = Field(min_length=1, max_length=450)


@app.post("/api/ask/{scope}")
def ask(scope: str, q: Question, u=User, db=DB):
    import re

    text = q.text.casefold()

    def local(msg):
        return dict(text=msg, mode="Live database · " + now()[:19] + " UTC", refs=[])

    if scope in ("profile", "workspace") and ("odds" in text or "probability" in text):
        return local(
            "I can't predict approval or credit risk. Ask for flags, evidence or status."
        )
    if scope == "workspace":
        if "my name" in text or "my profile" in text:
            return local(f"{u['name']} · {u['bank'] or u['role']}")
        items = state(u, db)["loans"]
        if u["role"] == "lender":
            for item in items:
                if re.search(r"\b" + re.escape(item["id"].lower()) + r"\b", text):
                    return {
                        **ask(item["id"], q, u, db),
                        "links": [item["id"]],
                        "refs": [],
                    }
            if re.search("approv|reject|declin|blocked|pending", text):
                return dict(
                    text="Which application do you mean? Open one below or include the case ID in your question.",
                    mode="Your queue",
                    refs=[],
                    links=[i["id"] for i in items[:5]],
                )
            return queue_reply(items, text)
        if not items:
            return local(
                "No requests yet. Complete your profile or wait for a borrower submission."
            )
        return local(
            f"{len(items)} requests in your workspace. Open a request for documents and remarks. Latest submissions:\n"
            + "\n".join(f"{a['id']} · {a['bank']} · {a['status']}" for a in items[:5])
        )
    p, uid = dossier(scope, u, db)
    if scope != "profile":
        row = db.execute("SELECT * FROM loans WHERE id=?", (scope,)).fetchone()
        body = json.loads(row["body"])
        if "assessment" not in body or (
            row["status"] not in ("Approved", "Rejected")
            and body.get("rulesVersion") != 2
        ):
            body["assessment"] = assess(p, report(db, p, uid))
        guided = guide(
            text,
            dict(
                **body,
                id=scope,
                status=row["status"],
                history=json.loads(row["history"]),
            ),
            internal(db, scope)[1] if u["role"] == "lender" else [],
            u["role"] == "lender",
        )
        if guided:
            return guided
        if re.search(
            r"\b(status|remarks?|feedback|latest|decision|update|updates|history|next|comment|comments|stage|approved|rejected)\b",
            text,
        ):
            events = json.loads(row["history"])
            message = "\n".join(
                f"{h['at'][:16]} UTC · {h['status']} · {h['note']}"
                for h in (events if "history" in text else events[-1:])
            )
            if row["status"] in actions[1:3]:
                message += (
                    "\nBorrower action requested. Review the note and submit a reply."
                )
            return local(row["bank"] + " · " + scope + "\n" + message)
        if re.search(
            r"\b(lender|institution|tenure|loan amount|rate|term|purpose|borrower)\b",
            text,
        ) and not re.search("flag|mismatch|address|income|document", text):
            return local(
                f"{p['fullName']} · {p['businessName']} → {row['bank']}\nINR {body['amount']:,} · {body['months']} months · {body['rate']}% requested · {body['purpose']}"
            )
    if scope == "profile" and re.search("approv|reject|declin|blocked|pending", text):
        items = state(u, db)["loans"]
        matches = [i for i in items if i["id"].lower() in text]
        if len(matches) == 1 or len(items) == 1:
            return {**ask((matches or items)[0]["id"], q, u, db), "refs": []}
        return local(
            "Open the specific application to see its lender feedback."
            if items
            else "No application has been submitted yet. Finish your profile and choose a lender first."
        )
    if scope == "profile" and not p.get("completed"):
        instructions = [
            "Complete personal and business details. Use fictional information only.",
            "From samples, select Identity.jpg for PAN (111A) and Aadhaar.pdf for masked identity (1234). Enter only the endings.",
            "Attach samples/Registration.pdf under Registration proof. You can leave GSTIN and Udyam blank. The address on the proof is compared with the address you entered.",
            "Attach samples/Statement.pdf and tick consent. Enter average monthly incoming credits, before expenses. Account access is simulated.",
            "Capture site evidence with location permission or skip and explain gaps during desk review.",
            "Open your dashboard.",
        ]
        if re.search("camera|gps|photo|video|selfie|location", text):
            return local(instructions[4])
        if "pan" in text or "aadhaar" in text:
            return local(instructions[1])
        if "gst" in text or "udyam" in text or "registration" in text:
            return local(instructions[2])
        if "bank" in text or "statement" in text:
            return local(instructions[3])
        return local(instructions[p.get("step", 0)])
    if "missing" in text:
        files = p.get("files", {})
        gaps = [
            name
            for name, ok in [
                ("PAN", files.get("panFile")),
                ("Identity", files.get("aadhaarFile")),
                (
                    "Business proof",
                    any(
                        k in files for k in ["registrationFile", "gstFile", "udyamFile"]
                    ),
                ),
                ("Statement (optional)", files.get("statement")),
                ("Business photo (optional)", files.get("businessPhoto")),
                ("Video selfie (optional)", files.get("selfieVideo")),
                ("Location (optional)", p.get("location")),
            ]
            if not ok
        ]
        return local(
            "Missing items: " + ", ".join(gaps)
            if gaps
            else "All checklist items supplied. Authenticity unverified."
        )
    if scope == "profile" and re.search("status|next|application|lender|profile", text):
        if "application" in text or "lender" in text:
            return ask("workspace", q, u, db)
        return local(
            f"{u['name']} · "
            + (
                "Profile complete. Choose Apply to submit."
                if p.get("completed")
                else "Continue onboarding in Profile."
            )
        )
    return answer(q.text, report(db, p, uid), role=u["role"])


@app.post("/api/showcase")
def showcase(response: Response, db=DB):
    """New isolated reviewer and sample request. Never impersonate a registered account."""
    key = secrets.token_hex(8)
    bank = "Studio Bank • " + key

    def identity(name, role, bank, profile):
        return db.execute(
            "INSERT INTO users(email,secret,name,role,bank,profile) VALUES(?,?,?,?,?,?)",
            (
                role + key + "@demo.invalid",
                "disabled:!",
                name,
                role,
                bank,
                json.dumps(profile),
            ),
        ).lastrowid

    officer = identity(
        "Demo reviewer",
        "lender",
        bank,
        dict(bankName=bank, completed=True, employeeId="TEST"),
    )
    uid = identity("Asha Shah", "borrower", None, {})
    p = dict(
        fullName="Asha Shah",
        email="asha@example.test",
        phone="0000000000",
        businessName="Sample Tools",
        businessAddress="Mumbai",
        businessAge="4",
        businessType="Proprietorship",
        turnover="₹10–25 lakh",
        registrationNumber="TEST-456",
        panLast4="111A",
        aadhaarLast4="1234",
        accountHolder="Asha Shah",
        accountLast4="1234",
        declaredCredits="100000",
        accountType="Current",
        bank="Sample Bank",
        consent=True,
        location="19.0760, 72.8777 ± 30 m · synthetic Mumbai point",
        files={},
    )
    for slot, name in dict(
        panFile="Identity.jpg",
        aadhaarFile="Aadhaar.pdf",
        registrationFile="Registration.pdf",
        statement="Statement.pdf",
        businessPhoto="Sign.jpg",
        businessVideo="Site.mp4",
    ).items():
        fid = secrets.token_hex(16)
        mime = {"jpg": "image/jpeg", "pdf": "application/pdf", "mp4": "video/mp4"}[
            name.split(".")[-1]
        ]
        db.execute(
            "INSERT INTO files VALUES(?,?,?,?,?)",
            (fid, uid, name, mime, (root.parent / "samples" / name).read_bytes()),
        )
        p["files"][slot] = clean_file(fid, dict(id=uid), db)
    body = dict(
        snapshot=p, amount=450000, purpose="Working capital", rate=11, months=24
    )
    db.execute(
        "INSERT INTO loans VALUES(?,?,?,?,?,?)",
        (
            "TL-" + key,
            uid,
            bank,
            json.dumps(body),
            "Submitted",
            json.dumps(
                [
                    dict(
                        at=now(),
                        status="Submitted",
                        note="Synthetic reviewer walkthrough",
                    )
                ]
            ),
        ),
    )
    token = secrets.token_urlsafe(32)
    db.execute(
        "INSERT INTO sessions VALUES(?,?,?)", (token, officer, time.time() + 28800)
    )
    response.set_cookie("tl", token, httponly=True, samesite="strict", max_age=28800)
    return True


@app.api_route(
    "/assets/trustlend-intro.mp4", methods=["GET", "HEAD"], include_in_schema=False
)
def product_intro():
    return FileResponse(root.parent / "TrustlendAI_Intro.mp4", media_type="video/mp4")


dist = root.parent / "frontend" / "dist"
if dist.exists():
    app.mount("/assets", StaticFiles(directory=dist / "assets"))

    @app.get("/{route:path}")
    def spa(route: str):
        check(not route.startswith("api/"), "Unknown API route", 404)
        return FileResponse(dist / "index.html")
