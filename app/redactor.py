import re
import pymupdf


def redact_pdf(input_path: str, output_path: str, values: list[str]) -> None:
    doc = pymupdf.open(input_path)
    for page in doc:
        for value in values:
            for rect in page.search_for(value):
                page.add_redact_annot(rect, fill=(0, 0, 0))
        page.apply_redactions()
    doc.set_metadata({})
    doc.save(output_path, garbage=4, deflate=True)


def remaining(path: str, values: list[str]) -> list[str]:
    """Return the values that still appear in the PDF text."""
    doc = pymupdf.open(path)
    text = " ".join(page.get_text() for page in doc)
    return [v for v in values if re.search(re.escape(v), text, re.IGNORECASE)]


if __name__ == "__main__":
    targets = ["Juan Pérez", "juan.perez@ejemplo.com", "555-123-4567"]
    redact_pdf("samples/sample.pdf", "samples/redacted.pdf", targets)
    left = remaining("samples/redacted.pdf", targets)
    print("Still present:", left or "none")