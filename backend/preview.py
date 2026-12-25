"""Render demo. Shared examples are read-only. Signups use a separate temporary sandbox."""

import asyncio
import os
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
# Load the normal extraction pipeline for new evidence, including OCR.
os.environ.pop("TL_PREVIEW_CACHE_ONLY", None)
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
os.environ.setdefault("TL_SEND_SYNTHETIC", "NO")

from main import app, dist, session_db
from settings import enabled
from functools import lru_cache
import extract


@lru_cache(maxsize=1)
def hosted_ocr():
    # Bound detector input and recognition batches on small web instances.
    return extract.RapidOCR(
        params={
            "Global.use_cls": False,
            "Global.log_level": "error",
            "Det.limit_type": "max",
            "Det.limit_side_len": 800,
            "Rec.rec_batch_num": 1,
            "EngineConfig.onnxruntime.intra_op_num_threads": 1,
            "EngineConfig.onnxruntime.inter_op_num_threads": 1,
            "EngineConfig.onnxruntime.enable_cpu_mem_arena": False,
        }
    )


extract.engine = hosted_ocr

# intelligence.py selects its extractor on import and checks this flag separately
# at request time to enforce the existing shared NVIDIA budget.
os.environ["TL_PREVIEW_CACHE_ONLY"] = "1"
analysis_slot = asyncio.Semaphore(1)

shutil.copyfile(shared, personal)
with closing(sqlite3.connect(personal)) as db:
    with db:
        for table in (
            "users",
            "loans",
            "journal",
            "files",
            "analysis",
            "captures",
            "sessions",
            "challenges",
        ):
            db.execute(f"DELETE FROM {table}")


def database(path):
    db = sqlite3.connect(path, timeout=10, check_same_thread=False)
    db.row_factory = sqlite3.Row
    return db


def scoped_session(request: Request):
    with closing(database(request.state.db_path)) as db, db:
        yield db


app.dependency_overrides[session_db] = scoped_session

notice = """<style>
body::before{display:block;background:#e3f5ee;color:#134542;text-align:center;font:600 13px/1.5 system-ui;padding:8px}
body::before{content:"Demo only. Use fictional documents and a test password. Live capture shares your camera and location. Practice applications stay separate from demo lenders. Accounts reset on restart."}
.entry .demo{display:none!important}
.entry .signin form p a{display:inline-block;font-weight:700;text-decoration:underline;text-underline-offset:3px;color:#00695c}
.entry .signin form p:has(a){margin:12px 0;text-align:center}
/* The only direct button between the step description and details grid
   is the optional "Fill sample details" shortcut. */
form.tl-card > h2 + p + button:has(+ .tl-grid){display:none}
</style>"""
if enabled():
    notice = notice.replace(
        "Accounts reset on restart.",
        "Resets on restart. Tara may send questions and sample evidence to NVIDIA.",
    )
html = (
    (dist / "index.html")
    .read_text(encoding="utf-8")
    .replace("</head>", notice + "</head>")
)


def error(message, status=403):
    return JSONResponse({"detail": message}, status)


@app.middleware("http")
async def preview(request: Request, call_next):
    path = request.url.path
    if request.method == "GET":
        if path == "/healthz":
            return JSONResponse({"ready": True})
        if path.startswith(("/docs", "/openapi.json", "/redoc")):
            return JSONResponse({}, 404)
        if not path.startswith(("/api/", "/assets/")):
            return HTMLResponse(html)
    else:
        size = request.headers.get("content-length", "")
        upload = path in ("/api/file", "/api/live")
        limit = 16 * 1024 * 1024 + 65536 if upload else 32768
        if not size.isdigit() or len(size) > 10 or int(size) > limit:
            return error(
                "Use a file of 16 MB or less." if upload else "Request too large.", 413
            )
    auth = (
        path in ("/api/auth/register", "/api/auth/login") and request.method == "POST"
    )
    target = shared
    if auth:
        try:
            email = (await request.json())["email"].lower()
            if not isinstance(email, str):
                raise ValueError
        except (KeyError, TypeError, ValueError, AttributeError):
            return error("Enter a valid email.", 422)
        with closing(database(shared)) as db:
            existing = db.execute(
                "SELECT 1 FROM users WHERE email=?", (email,)
            ).fetchone()
        if existing and path.endswith("/register"):
            return error("This demo account already exists. Sign in instead.", 409)
        if not existing:
            target = personal
            if path.endswith("/register"):
                with closing(database(personal)) as db:
                    if db.execute("SELECT COUNT(*) FROM users").fetchone()[0] >= 200:
                        return error("Temporary demo is full. Use a demo login.", 429)
    elif path.startswith("/api/"):
        with closing(database(personal)) as db:
            row = db.execute(
                "SELECT uid FROM sessions WHERE token=? AND expires>?",
                (request.cookies.get("tl"), time.time()),
            ).fetchone()
            if row:
                target = personal
    request.state.db_path = target
    if request.method != "GET" and not auth:
        common = request.method == "POST" and (
            path == "/api/logout" or path.startswith("/api/ask/")
        )
        practice = target == personal and (request.method, path) in {
            ("POST", "/api/role/borrower"),
            ("PUT", "/api/profile"),
            ("POST", "/api/loans"),
            ("POST", "/api/file"),
            ("POST", "/api/live"),
            ("POST", "/api/camera/selfieVideo"),
            ("POST", "/api/camera/businessVideo"),
            ("POST", "/api/camera/businessPhoto"),
        }
        if not common and not practice:
            return error(
                "Shared cases are read-only. Create a borrower account to enter details and capture evidence."
            )
    if target == personal and (
        path.startswith(("/api/evidence/", "/api/ask/")) or path == "/api/loans"
    ):
        async with analysis_slot:
            response = await call_next(request)
    else:
        response = await call_next(request)
    if path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    if "set-cookie" in response.headers:
        response.headers["set-cookie"] += "; Secure"
    return response
