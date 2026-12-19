import ipaddress
import re
import pymupdf
import unicodedata

# INSET = 0.5  # points trimmed from the left/right edge of each box
INSET = 2.0

PATTERNS = {
    "phone": re.compile(
        r'(?:\+?54\s?9?\s?)?(?:\(?0?\d{2,4}\)?[\s.-]?)?(?:15[\s.-]?)?\d{3,4}[\s.-]?\d{4}'
    ),
    "dni_cuit_cuil": re.compile(
        r'\b(?:\d{2}-)?\d{7,8}(?:-\d)?\b|\b\d{1,2}\.\d{3}\.\d{3}\b'
    ),
    "plate": re.compile(
        r'\b[A-Z]{2}\s?\d{3}\s?[A-Z]{2}\b|\b[A-Z]{3}\s?\d{3}\b'
    ),
    "handle_email": re.compile(
        r'@[a-zA-Z0-9_.]+|[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+'
    ),
    "IMEI_RE": re.compile(r'\b\d{2}[\s-]?\d{6}[\s-]?\d{6}[\s-]?\d\b'),
    "IPV4_RE": re.compile(
    r'(?<![\d.])(?:(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}'
    r'(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(?!\.?\d)'
    ),
    "IPV6_CAND_RE": re.compile(
    r'(?<![\w:.])(?:[0-9A-Fa-f]{0,4}:){2,7}[0-9A-Fa-f]{0,4}(?![\w:])'
    ),
}

def find_pii(text: str) -> set[str]:
    """Run every pattern line by line (so numbers in neighboring lines or
    table cells don't get glued together) and return the matched strings."""
    found = set()
    for line in text.splitlines():
        for pat in PATTERNS.values():
            for m in pat.finditer(line):
                s = " ".join(m.group().split()).rstrip(".,;:-")
                if s:
                    found.add(s)
    return found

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

def redact_pdf(input_path: str, output_path: str, values: list[str],
               use_patterns: bool = True) -> list[int]:
    """Returns page numbers with no text layer (likely scans)."""
    no_text_pages = []
    with pymupdf.open(input_path) as doc:
        if doc.needs_pass:
            raise ValueError("Encrypted PDF")

        for page in doc:
            if not page.get_text("words"):
                no_text_pages.append(page.number + 1)

            page_values = set(values)
            if use_patterns:
                page_values |= find_pii(page.get_text())

            for value in page_values:
                for rect in page.search_for(value):
                    page.add_redact_annot(rect, fill=(0, 0, 0))
            page.apply_redactions()

        doc.scrub(
            metadata=True, xml_metadata=True, attached_files=True,
            embedded_files=True, remove_links=True, javascript=True,
            reset_fields=True, reset_responses=True, hidden_text=True,
            thumbnails=True, clean_pages=True,
        )
        doc.set_toc([])
        doc.save(output_path, garbage=4, deflate=True)
    return no_text_pages

def remaining_patterns(path: str) -> dict[str, int]:
    """Re-run the detectors on the OUTPUT. Returns counts per category
    (never the values, so nothing sensitive gets printed or logged)."""
    with pymupdf.open(path) as doc:
        lines = [l for p in doc for l in p.get_text().splitlines()]
    return {
        name: sum(len(pat.findall(line)) for line in lines)
        for name, pat in PATTERNS.items()
    }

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
    print("Pattern hits left:", remaining_patterns(out))   # expect all zeros