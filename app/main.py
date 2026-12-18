import os
import secrets
import shutil
import tempfile
from pathlib import Path

from dotenv import load_dotenv
from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from app.detector import detect_personal_data, extract_text
from app.redactor import redact_pdf, remaining

load_dotenv()

MAX_BYTES = 20 * 1024 * 1024  # 20 MB
STATIC_DIR = Path(__file__).parent / "static"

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
        raise HTTPException(500, "Server is not configured.")
    if not secrets.compare_digest(password.encode(), expected.encode()):
        raise HTTPException(401, "Wrong password.")

    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "File is larger than 10 MB.")
    if not data.startswith(b"%PDF"):
        raise HTTPException(400, "That file is not a PDF.")

    workdir = tempfile.mkdtemp(prefix="anon_")
    background.add_task(shutil.rmtree, workdir, True)  # always clean up

    src = os.path.join(workdir, "input.pdf")
    dst = os.path.join(workdir, "output.pdf")
    with open(src, "wb") as f:
        f.write(data)

    try:
        if not extract_text(src).strip():
            raise HTTPException(
                422, "No extractable text. Scanned PDFs are not supported yet."
            )
        values = detect_personal_data(src)
        redact_pdf(src, dst, values)
        leftover = remaining(dst, values)
    except HTTPException:
        raise
    except Exception as exc:
        # Log the error type only, never document content
        print(f"Processing failed: {type(exc).__name__}")
        raise HTTPException(502, "Processing failed. Try again in a moment.")

    return FileResponse(
        dst,
        media_type="application/pdf",
        headers={
            "X-Redacted-Count": str(len(values)),
            "X-Unredacted-Count": str(len(leftover)),
        },
    )