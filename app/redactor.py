import re
import pymupdf

# INSET = 0.5  # points trimmed from the left/right edge of each box
INSET = 2.0

def _norm(s: str) -> str:
    """Lowercase and strip punctuation at both ends, keeping accents."""
    return re.sub(r"^\W+|\W+$", "", s).casefold()


def _find_rects(page: pymupdf.Page, value: str) -> list[pymupdf.Rect]:
    words = page.get_text("words")  # (x0, y0, x1, y1, word, block, line, n)
    norm = [_norm(w[4]) for w in words]
    target = [t for t in (_norm(t) for t in value.split()) if t]
    if not target:
        return []

    rects = []
    n = len(target)
    for i in range(len(words) - n + 1):
        if norm[i:i + n] != target:
            continue
        lines: dict[tuple, list[pymupdf.Rect]] = {}
        for w in words[i:i + n]:
            lines.setdefault((w[5], w[6]), []).append(pymupdf.Rect(w[:4]))
        for group in lines.values():
            r = pymupdf.Rect(group[0])
            for g in group[1:]:
                r.include_rect(g)
            rects.append(pymupdf.Rect(r.x0 + INSET, r.y0, r.x1 - INSET, r.y1))
    return rects


def redact_pdf(input_path: str, output_path: str, values: list[str]) -> None:
    doc = pymupdf.open(input_path)
    for page in doc:
        for value in values:
            for rect in _find_rects(page, value):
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