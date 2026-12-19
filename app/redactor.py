import re
import pymupdf
import unicodedata

# INSET = 0.5  # points trimmed from the left/right edge of each box
INSET = 2.0

def _norm(s: str) -> str:
    """Lowercase and strip punctuation at both ends, keeping accents."""
    return re.sub(r"^\W+|\W+$", "", s).casefold()

def _clean(s: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", s).split()).casefold()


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

def redact_pdf(input_path: str, output_path: str, values: list[str]) -> list[int]:
    """Returns page numbers with no text layer (likely scans)."""
    no_text_pages = []
    with pymupdf.open(input_path) as doc:
        if doc.needs_pass:
            raise ValueError("Encrypted PDF")

        for page in doc:
            if not page.get_text("words"):
                no_text_pages.append(page.number + 1)
            for value in values:
                for rect in page.search_for(value):
                    page.add_redact_annot(rect, fill=(0, 0, 0))
            page.apply_redactions()

        # Clean everything outside the visible page text
        doc.scrub(
            metadata=True,        # classic Info dictionary
            xml_metadata=True,    # XMP metadata
            attached_files=True,  # file attachment annotations
            embedded_files=True,  # embedded files
            remove_links=True,    # links, e.g. mailto: with the email
            javascript=True,
            reset_fields=True,    # form field values
            reset_responses=True, # annotation replies / comments
            hidden_text=True,
            thumbnails=True,
            clean_pages=True,
        )
        doc.set_toc([])           # bookmarks can contain names

        doc.save(output_path, garbage=4, deflate=True)
    return no_text_pages


def remaining(path: str, values: list[str]) -> list[str]:
    with pymupdf.open(path) as doc:
        text = _clean(" ".join(p.get_text() for p in doc))
    return [v for v in values if _clean(v) in text]

def leftovers(path: str) -> dict:
    with pymupdf.open(path) as doc:
        return {
            "metadata": {k: v for k, v in (doc.metadata or {}).items() if v and k != "format"},
            "xmp": bool(doc.get_xml_metadata().strip()),
            "embedded_files": doc.embfile_count(),
            "bookmarks": len(doc.get_toc()),
            "links": sum(len(p.get_links()) for p in doc),
            "annotations": sum(len(list(p.annots())) for p in doc),
            "form_fields": sum(len(list(p.widgets())) for p in doc),
        }

if __name__ == "__main__":
    targets = ["Juan Pérez", "juan.perez@ejemplo.com", "555-123-4567"]
    redact_pdf("samples/sample.pdf", "samples/redacted.pdf", targets)
    left = remaining("samples/redacted.pdf", targets)
    print("Still present:", left or "none")