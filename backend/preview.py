"""Render demo. Seeded cases are read-only. Submitted evidence requires lender assignment and browser access."""

import asyncio
import secrets
import re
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

shutil.copyfile(Path(__file__).with_name("portfolio.seed"), shared)
os.environ["TL_DB"] = str(shared)
# Load the normal extraction pipeline for new evidence, including OCR.
os.environ.pop("TL_PREVIEW_CACHE_ONLY", None)
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
os.environ.setdefault("TL_SEND_SYNTHETIC", "NO")

from main import app, dist, session_db, connect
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

with closing(connect()) as db:
    seeded = {r[0] for r in db.execute("SELECT id FROM users")}
    fixed_cases = {r[0] for r in db.execute("SELECT id FROM loans")}


def scoped_session(request: Request):
    with closing(connect()) as db, db:
        db.visitor = request.state.visitor
        yield db


app.dependency_overrides[session_db] = scoped_session

notice = """<style>
body::before{display:block;background:#e3f5ee;color:#134542;text-align:center;font:600 13px/1.5 system-ui;padding:8px}
body::before{content:"Demo only. Use fictional documents and a test password. Live capture shares your camera and location. Selected lenders can review submitted files in this browser or with your case code. Accounts reset on restart."}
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
    visitor = request.cookies.get("tl_review", "")
    fresh = not re.fullmatch(r"[a-f0-9]{48}", visitor)
    request.state.visitor = secrets.token_hex(24) if fresh else visitor
    if request.method != "GET":
        with closing(connect()) as db:
            row = db.execute(
                "SELECT uid FROM sessions WHERE token=? AND expires>?",
                (request.cookies.get("tl"), time.time()),
            ).fetchone()
            if (
                path == "/api/auth/register"
                and db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
                >= len(seeded) + 200
            ):
                return error("Temporary demo is full.", 429)
        common = request.method == "POST" and (
            path
            in {
                "/api/logout",
                "/api/auth/register",
                "/api/auth/login",
                "/api/unlock",
                "/api/score",
            }
            or path.startswith("/api/ask/")
        )
        practice = (
            row
            and row[0] not in seeded
            and (request.method, path)
            in {
                ("POST", "/api/role/borrower"),
                ("PUT", "/api/profile"),
                ("POST", "/api/loans"),
                ("POST", "/api/file"),
                ("POST", "/api/live"),
                ("POST", "/api/camera/selfieVideo"),
                ("POST", "/api/camera/businessVideo"),
                ("POST", "/api/camera/businessPhoto"),
            }
        )
        review = (
            request.method == "POST"
            and path.startswith(("/api/loans/", "/api/journal/"))
            and path.rstrip("/").split("/")[-1] not in fixed_cases
        )
        if not (common or practice or review):
            return error(
                "The original sample records are read-only. Create a borrower account for a new request."
            )
    if path.startswith(("/api/evidence/", "/api/ask/", "/api/loans", "/api/score")):
        async with analysis_slot:
            response = await call_next(request)
    else:
        response = await call_next(request)
    if path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    if "set-cookie" in response.headers:
        response.headers["set-cookie"] += "; Secure"
    if fresh and path.startswith("/api/"):
        response.set_cookie(
            "tl_review",
            request.state.visitor,
            secure=True,
            httponly=True,
            samesite="strict",
            max_age=28800,
        )
    return response
