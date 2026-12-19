import os
import secrets
import shutil
import tempfile
from pathlib import Path
import threading 
import pymupdf

from dotenv import load_dotenv
from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from app.detector import detect_personal_data, extract_text
from app.redactor import redact_pdf, remaining

load_dotenv()

MAX_BYTES = 10 * 1024 * 1024  # 10 MB
STATIC_DIR = Path(__file__).parent / "static"
MAX_PAGES = 110
_slots = threading.BoundedSemaphore(2)  # at most 2 documents at once

app = FastAPI(title="PDF Anonymizer MVP")


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/anonymize")
def anonymize(
    background: BackgroundTasks,
    file: UploadFile = File(...),
    password: str = Form(...),
):
    expected = os.environ.get("APP_PASSWORD")
    if not expected:
        raise HTTPException(500, "El servidor no está configurado.")
    if not secrets.compare_digest(password.encode(), expected.encode()):
        raise HTTPException(401, "Contraseña incorrecta.")

    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "El archivo es mayor a 10 MB.")
    if not data.startswith(b"%PDF"):
        raise HTTPException(400, "El archivo no es un PDF.")
    if not _slots.acquire(blocking=False):
        raise HTTPException(503, "El servidor está ocupado. Intenta de nuevo en un momento.")

    workdir = tempfile.mkdtemp(prefix="anon_")
    src = os.path.join(workdir, "input.pdf")
    dst = os.path.join(workdir, "output.pdf")
    try:
        with open(src, "wb") as f:
            f.write(data)
        with pymupdf.open(src) as probe:
            if probe.page_count > MAX_PAGES:
                raise HTTPException(413, f"Más de {MAX_PAGES} páginas.")
        if not extract_text(src).strip():
            raise HTTPException(
                422, "No hay texto extraible. Los PDFs escaneados no tienen soporte aún."
            )
        values = detect_personal_data(src)
        scanned = redact_pdf(src, dst, values)
        if scanned:
            print(f"Las páginas {scanned} no tienen capa de texto; por lo que no fueron censuradas (necesitan proceso OCR).")
        leftover = remaining(dst, values)
        print("Still present:", leftover or "none")
    except HTTPException:
        shutil.rmtree(workdir, ignore_errors=True)
        raise
    except Exception as exc:
        shutil.rmtree(workdir, ignore_errors=True)
        print(f"Processing failed: {type(exc).__name__}")
        raise HTTPException(502, "El procesamiento falló. Intenta de nuevo en un momento.")
    finally:
        _slots.release()

    background.add_task(shutil.rmtree, workdir, True)  # after the file is sent
    return FileResponse(
            dst,
            media_type="application/pdf",
            headers={
                "X-Redacted-Count": str(len(values)),
                "X-Unredacted-Count": str(len(leftover)),
            },
    )