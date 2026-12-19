"""TrustLendAI terminal workflow. The outer process only needs Python."""

import argparse
import os
from pathlib import Path
import re
import socket
import sqlite3
import struct
import subprocess
import sys
import sysconfig

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv"
PY = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
REQ = ROOT / "backend" / "requirements.txt"
os.chdir(ROOT)


def stop(message):
    print("[STOP]", message, flush=True)
    raise SystemExit(1)


def ok(message):
    print("[OK]", message, flush=True)


def execute(*cmd):
    try:
        subprocess.run(cmd, check=True)
    except subprocess.CalledProcessError as e:
        raise SystemExit(e.returncode)
    except OSError as exc:
        stop(str(exc))


def version():
    if (
        sys.version_info[:2] not in [(3, 12), (3, 13), (3, 14)]
        or struct.calcsize("P") != 8
        or sysconfig.get_config_var("Py_GIL_DISABLED")
    ):
        stop("Use standard 64-bit Python 3.12 - 3.14. See README.md.")
    ok("Python " + sys.version.split()[0] + " | " + sys.executable)


def preflight(port):
    version()
    from importlib.metadata import version as installed, PackageNotFoundError
    from packaging.requirements import Requirement

    for line in REQ.read_text().splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        dep = Requirement(line)
        try:
            if installed(dep.name) not in dep.specifier:
                stop(line + " required. Rerun setup.")
        except PackageNotFoundError:
            stop(dep.name + " is missing. Rerun setup.")
    execute(sys.executable, "-m", "pip", "check")
    ok("Package versions and dependencies")
    dist = ROOT / "frontend" / "dist"
    if not (dist / "index.html").is_file():
        stop("Missing React build. See README > Frontend editing.")
    assets = re.findall(
        r'"/(assets/[^"]+)"', (dist / "index.html").read_text(encoding="utf-8")
    )
    if len(assets) < 2 or any(not (dist / a).is_file() for a in assets):
        stop("React assets missing. Rebuild frontend.")
    for name in [
        "Identity.jpg",
        "Aadhaar.pdf",
        "Registration.pdf",
        "Statement.pdf",
        "Sign.jpg",
        "Site.mp4",
    ]:
        if not (ROOT / "samples" / name).is_file():
            stop("Missing sample " + name + ". Extract the entire project.")
    ok("React bundle and sample case")
    sock = socket.socket()
    if os.name == "posix":
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.bind(("127.0.0.1", port))
    except OSError:
        stop(f"Port {port} is busy. Stop the previous server with Ctrl+C.")
    finally:
        sock.close()
    sys.path.insert(0, str(ROOT / "backend"))
    from extract import extract

    import main
    from contextlib import closing

    with closing(main.connect()) as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("SELECT id FROM users LIMIT 1")
        db.rollback()
    ok("FastAPI and SQLite access")
    photo = extract((ROOT / "samples" / "Identity.jpg").read_bytes(), "image/jpeg")
    if not any("111A" in row["text"].upper() for row in photo["pages"]):
        stop("OCR sample failed. Check the installation instructions in README.md.")
    ok("OpenCV and RapidOCR sample inference")
    ok("Email sign-in and review database")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["setup", "check", "run", "test"])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--local", action="store_true", help="Ignore the saved key for this session"
    )
    mode.add_argument(
        "--nvidia", action="store_true", help="Prompt privately for a replacement key"
    )
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        stop("Invalid port")
    if args.action == "setup":
        version()
        if not PY.exists():
            execute(sys.executable, "-m", "venv", str(ENV))
        execute(str(PY), "-m", "pip", "install", "--only-binary=:all:", "-r", str(REQ))
        execute(str(PY), str(ROOT / "project.py"), "check", "--port", str(args.port))
        return
    if not PY.exists():
        stop("Run py project.py setup from the extracted project first.")
    if Path(sys.prefix).resolve() != ENV.resolve():
        execute(str(PY), str(ROOT / "project.py"), *sys.argv[1:])
        return
    if args.action == "test":
        for name in ["config", "engine", "portfolio", "provider"]:
            execute(sys.executable, "tests/" + name + ".py")
        return
    try:
        preflight(args.port)
    except (ImportError, OSError, sqlite3.Error) as exc:
        stop(f"{exc}. See README.md for repair steps.")
    from settings import load_local_config

    if not args.nvidia:
        try:
            hosted = load_local_config(ROOT / ".env", local=args.local)
        except (ValueError, OSError) as e:
            stop(
                str(e) if type(e) is ValueError else "Cannot read .env. Save as UTF-8."
            )
        ok(
            "Tara: NVIDIA configured (not yet verified)"
            if hosted
            else "Tara: local retrieval"
        )
    if args.action == "run":
        import uvicorn

        if args.nvidia:
            from start import configure

            configure()
        print(
            f"Open http://localhost:{args.port} after startup. Ctrl+C stops the server.",
            flush=True,
        )
        uvicorn.run("main:app", host="127.0.0.1", port=args.port)
    else:
        ok("Checks complete. Start with py project.py run.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
