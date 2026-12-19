"""Local extraction. No network calls, identity claims or biometric inference."""

import base64, io, threading, tempfile, hashlib, json, re, os
from pathlib import Path
from functools import lru_cache
import cv2, numpy as np, pymupdf
from PIL import Image, ImageOps
from rapidocr import RapidOCR

lock = threading.Lock()
cv2.setNumThreads(1)


@lru_cache(maxsize=1)
def engine():
    return RapidOCR(
        params={
            "Global.use_cls": False,
            "Global.log_level": "error",
            "EngineConfig.onnxruntime.intra_op_num_threads": 2,
            "EngineConfig.onnxruntime.inter_op_num_threads": 1,
        }
    )


def read(img):
    result = engine()(img)
    if not result.txts:
        return "", None
    return "\n".join(result.txts), round(100 * float(np.mean(result.scores)))


def image_info(img):
    grey = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    thumb = cv2.resize(
        img,
        (300, max(1, round(300 * img.shape[0] / img.shape[1]))),
        interpolation=cv2.INTER_AREA,
    )
    ok, jpg = cv2.imencode(".jpg", thumb)
    return dict(
        sharpness=round(cv2.Laplacian(grey, cv2.CV_64F).var(), 1),
        light=round(grey.mean()),
        preview=base64.b64encode(jpg).decode(),
    )


def small(img):
    k = min(1, 1400 / max(img.shape[:2]))
    return (
        cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
        if k < 1
        else img
    )


def extract(raw, mime):
    out = dict(pages=[], warnings=[], digest=hashlib.sha256(raw).hexdigest(), media={})

    def add(label, img, text="", allow=True):
        confidence = None
        method = "PDF text"
        if not text.strip():
            method = "OCR" if allow else "Frame metrics"
            if allow:
                text, confidence = read(img)
        text = re.sub(
            r"(?<!\d)\d{4}[ -]?\d{4}[ -]?(\d{4})(?!\d)", r"•••• •••• \1", text
        )
        if len(text) > 8000:
            out["warnings"].append("Text truncated at 8,000 characters per page.")
        out["pages"].append(
            dict(
                label=label,
                text=text[:8000],
                method=method,
                confidence=confidence,
                **image_info(img),
            )
        )

    try:
        if mime == "application/pdf":
            with pymupdf.open(stream=raw, filetype="pdf") as doc:
                if doc.needs_pass:
                    raise ValueError()
                if len(doc) > 8:
                    out["warnings"].append("Partial extraction • first 8 pages only.")
                for i in range(min(8, len(doc))):
                    page = doc[i]
                    z = min(2.5, 1500 / max(page.rect.width, page.rect.height))
                    pix = page.get_pixmap(
                        matrix=pymupdf.Matrix(z, z), colorspace=pymupdf.csRGB
                    )
                    img = cv2.cvtColor(
                        np.frombuffer(pix.samples, dtype=np.uint8).reshape(
                            pix.height, pix.width, 3
                        ),
                        cv2.COLOR_RGB2BGR,
                    )
                    add("Page " + str(i + 1), img, page.get_text(sort=True))
        elif mime.startswith("image"):
            with Image.open(io.BytesIO(raw)) as pic:
                if pic.width * pic.height > 24000000:
                    raise ValueError()
                pic = ImageOps.exif_transpose(pic)
                add(
                    "Image",
                    small(
                        cv2.cvtColor(np.array(pic.convert("RGB")), cv2.COLOR_RGB2BGR)
                    ),
                )
                gps = pic.getexif().get_ifd(34853)
                if gps and 2 in gps and 4 in gps:

                    def deg(v):
                        return sum(float(x) / 60**i for i, x in enumerate(v))

                    out["media"]["gps"] = [
                        round(deg(gps[2]) * (-1 if gps.get(1) == "S" else 1), 5),
                        round(deg(gps[4]) * (-1 if gps.get(3) == "W" else 1), 5),
                    ]
        else:
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / ("clip." + mime.split("/")[1])
                path.write_bytes(raw)
                cap = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG)
                try:
                    fps = cap.get(cv2.CAP_PROP_FPS) or 25
                    n = cap.get(cv2.CAP_PROP_FRAME_COUNT)
                    known = 0 < n < fps * 3600
                    if known:
                        out["media"]["seconds"] = round(n / fps, 2)
                    for idx, t in enumerate((0.1, 0.5, 0.9)):
                        if known:
                            cap.set(cv2.CAP_PROP_POS_FRAMES, int(n * t))
                        elif idx:
                            for _ in range(12):
                                cap.grab()
                        ok, frame = cap.read()
                        if ok:
                            label = (
                                f"{int(n*t)/fps:.1f}s"
                                if known
                                else "Sample " + str(idx + 1)
                            )
                            add(label, small(frame), allow=True)
                finally:
                    cap.release()
        if not out["pages"]:
            out["warnings"].append("No readable pages or frames.")
        elif not any(p["text"].strip() for p in out["pages"]):
            out["warnings"].append("No legible text detected.")
    except Exception:
        out["warnings"].append(
            "Could not fully decode this file. Inspect the original or replace it."
        )
    return out


def process(db, fid, uid):
    with lock:
        hit = db.execute("SELECT result FROM analysis WHERE fid=?", (fid,)).fetchone()
        if hit:
            return json.loads(hit[0])
        row = db.execute(
            "SELECT data,mime FROM files WHERE id=? AND uid=?", (fid, uid)
        ).fetchone()
        if not row:
            raise ValueError("Missing evidence")
        result = extract(row[0], row[1])
        outer = db.in_transaction
        db.execute(
            "INSERT OR REPLACE INTO analysis VALUES(?,?)", (fid, json.dumps(result))
        )
        if not outer:
            db.commit()
        return result
