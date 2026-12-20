"""Render demo. Shared examples are read-only. Signups use a separate temporary sandbox."""
import json
import os
import secrets
import shutil
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import Request
from fastapi.responses import HTMLResponse, JSONResponse

sandbox = TemporaryDirectory(prefix="trustlend-")
folder = Path(sandbox.name)
shared = folder / "examples.sqlite"
personal = folder / "practice.sqlite"
shutil.copyfile(Path(__file__).with_name("portfolio.seed"), shared)
os.environ["TL_DB"] = str(shared)
os.environ["TL_PREVIEW_CACHE_ONLY"] = "1"
os.environ.setdefault("TL_SEND_SYNTHETIC", "NO")

from main import app, dist, session_db
from settings import enabled

shutil.copyfile(shared, personal)
with closing(sqlite3.connect(shared)) as db:
    template = db.execute("SELECT profile FROM users WHERE email='borrower02@trustlend.test'").fetchone()[0]
with closing(sqlite3.connect(personal)) as db:
    with db:
        for table in ("users","loans","journal","files","analysis","captures","sessions","challenges"):
            db.execute(f"DELETE FROM {table}")

def database(path):
    db = sqlite3.connect(path, timeout=10, check_same_thread=False)
    db.row_factory = sqlite3.Row
    return db

def scoped_session(request: Request):
    with closing(database(request.state.db_path)) as db, db:
        if request.url.path=="/api/role/borrower" and request.state.db_path==personal:
            db.execute("BEGIN IMMEDIATE")
            account=db.execute("SELECT users.* FROM users JOIN sessions ON users.id=sessions.uid WHERE token=? AND expires>?",(request.cookies.get("tl"),time.time())).fetchone()
            if account and not account["role"]:
                seed_practice(db,account["id"],account["email"])
        yield db

app.dependency_overrides[session_db] = scoped_session

def seed_practice(db, uid, email):
    p = json.loads(template)
    p.update(email=email, step=0, completed=False, consent=False)
    with closing(database(shared)) as source:
        for f in p["files"].values():
            old = f["id"]
            fid = secrets.token_hex(16)
            f["id"] = fid
            row = source.execute("SELECT name,mime,data FROM files WHERE id=?", (old,)).fetchone()
            db.execute("INSERT INTO files VALUES(?,?,?,?,?)", (fid,uid,*row))
            result = source.execute("SELECT result FROM analysis WHERE fid=?", (old,)).fetchone()[0]
            db.execute("INSERT INTO analysis VALUES(?,?)", (fid,result))
            if f.get("capture"):
                db.execute("INSERT INTO captures VALUES(?,?,?)", (fid,f["capture"]["slot"],json.dumps(f["capture"])))
    db.execute("UPDATE users SET profile=? WHERE id=?", (json.dumps(p),uid))

notice = """<style>
body::before{display:block;background:#e3f5ee;color:#134542;text-align:center;font:600 13px/1.5 system-ui;padding:8px}
body::before{content:"Use fictional details and a test password. Practice applications stay separate from demo lenders. Accounts reset on restart."}
.entry .demo{display:none!important}
.entry .signin form p a{display:inline-block;font-weight:700;text-decoration:underline;text-underline-offset:3px;color:#00695c}
.entry .signin form p:has(a){margin:12px 0;text-align:center}
.upload input[type=file],form:has(video) .tick,form:has(video) .row:has([aria-pressed]),form:has(video)>p:has(+.tick){display:none!important}
form:has(video) .tick + .row,form:has(video) video + p + .row{display:none!important}
form:has(video) video + p::before{content:"Simulated captures are already attached. Continue to review."}
form:has(.upload)>p:nth-of-type(2){display:none} form:has(.upload)>p:first-of-type::after{content:" Demo files are already attached."}
</style>"""
if enabled():
    notice=notice.replace("Accounts reset on restart.","Resets on restart. Tara may send questions and sample evidence to NVIDIA.")
html=(dist/"index.html").read_text(encoding="utf-8").replace("</head>",notice+"</head>")

def error(message,status=403):
    return JSONResponse({"detail":message},status)

@app.middleware("http")
async def preview(request: Request,call_next):
    path=request.url.path
    if request.method=="GET":
        if path=="/healthz":
            return JSONResponse({"ready":True})
        if path.startswith(("/docs","/openapi.json","/redoc")):
            return JSONResponse({},404)
        if not path.startswith(("/api/","/assets/")):
            return HTMLResponse(html)
    elif not request.headers.get("content-length","").isdigit() or int(request.headers["content-length"])>32768:
        return error("Only the included sample files are supported.",413)
    auth=path in ("/api/auth/register","/api/auth/login") and request.method=="POST"
    target=shared
    if auth:
        try:
            email=(await request.json())["email"].lower()
            if not isinstance(email,str): raise ValueError
        except (KeyError,TypeError,ValueError,AttributeError):
            return error("Enter a valid email.",422)
        with closing(database(shared)) as db:
            existing=db.execute("SELECT 1 FROM users WHERE email=?",(email,)).fetchone()
        if existing and path.endswith("/register"):
            return error("This demo account already exists. Sign in instead.",409)
        if not existing:
            target=personal
            if path.endswith("/register"):
                with closing(database(personal)) as db:
                    if db.execute("SELECT COUNT(*) FROM users").fetchone()[0]>=200:
                        return error("Temporary demo is full. Use a demo login.",429)
    elif path.startswith("/api/"):
        with closing(database(personal)) as db:
            row=db.execute("SELECT uid FROM sessions WHERE token=? AND expires>?",(request.cookies.get("tl"),time.time())).fetchone()
            if row:
                target=personal
    request.state.db_path=target
    if request.method!="GET" and not auth:
        common=request.method=="POST" and (path=="/api/logout" or path.startswith("/api/ask/"))
        practice=target==personal and (request.method,path) in {("POST","/api/role/borrower"),("PUT","/api/profile"),("POST","/api/loans")}
        if not common and not practice:
            return error("Shared cases are read-only. Create a borrower account to practice with the attached samples.")
    response=await call_next(request)
    if path.startswith("/api/"):
        response.headers["Cache-Control"]="no-store"
    if "set-cookie" in response.headers:
        response.headers["set-cookie"]+="; Secure"
    return response
