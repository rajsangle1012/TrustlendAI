"""Read-only case viewer for an ephemeral Render service. Local app stays unchanged."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

# Never open an existing developer database in a public preview.
sandbox = TemporaryDirectory(prefix="trustlend-")
os.environ["TL_DB"] = str(Path(sandbox.name) / "preview.sqlite")
os.environ.setdefault("TL_SEND_SYNTHETIC", "NO")
os.environ["TL_PREVIEW_CACHE_ONLY"] = "1"

import shutil
shutil.copyfile(Path(__file__).with_name("portfolio.seed"), os.environ["TL_DB"])

from main import app, dist

from settings import enabled

notice = """<style>
body::before {display:block;background:#ffeab3;color:#352900;text-align:center;
font:600 13px/1.5 system-ui;padding:8px}
body::before {content:"Reviewer preview • Fictional data • Read only • Use Lender or Borrower, then Sign in"}
.entry .demo,.entry form>p:has(a),a[href$="-onboarding"],a[href="/new-application"]{display:none!important}
form:not(.entry form,.chat form){opacity:.6;pointer-events:none}
</style>"""
if enabled():
    notice = notice.replace("Use Lender or Borrower, then Sign in", "Tara may send questions and sample evidence to NVIDIA. Do not enter personal data.")
html = (dist / "index.html").read_text(encoding="utf8").replace("</head>", notice+"</head>")


@app.middleware("http")
async def preview(request, call_next):
    path = request.url.path
    if request.method == "GET":
        if path == "/healthz":
            return JSONResponse({"ready": True})
        if path.startswith(("/docs", "/openapi.json", "/redoc")):
            return JSONResponse({}, 404)
        if path in ("/register", "/new-application") or path.endswith("-onboarding"):
            return RedirectResponse("/")
        if not path.startswith(("/api/", "/assets/")):
            return HTMLResponse(html)
    elif request.method != "POST" or not (
        path in ("/api/auth/login", "/api/logout") or path.startswith("/api/ask/")
    ):
        return JSONResponse({"detail": "Read-only demo. Use the local version to make changes."}, 403)
    elif not request.headers.get("content-length","").isdigit() or int(request.headers["content-length"]) > 4096:
        return JSONResponse({"detail": "Small JSON requests only."}, 413)
    response = await call_next(request)
    if path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    if "set-cookie" in response.headers:
        response.headers["set-cookie"] += "; Secure"
    return response
