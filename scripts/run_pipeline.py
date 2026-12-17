from app.detector import detect_personal_data
from app.redactor import redact_pdf, remaining

src, dst = "samples/sample.pdf", "samples/redacted_ai.pdf"

values = detect_personal_data(src)
print("Detected:", values)

redact_pdf(src, dst, values)
print("Still present:", remaining(dst, values) or "none")