import pymupdf
from app.redactor import _find_rects

doc = pymupdf.open("samples/sample.pdf")  # the PDF containing your sentence
page = doc[0]
value = "Juan Pérez"

rects = _find_rects(page, value)
print("Rects:", [tuple(round(v, 1) for v in r) for r in rects])

for w in page.get_text("words"):
    if w[4].strip(".,") in ("Juan", "Pérez", "trabaja"):
        print(w[4], [round(v, 1) for v in w[:4]])

for r in rects:
    page.draw_rect(r, color=(1, 0, 0), width=0.5)
doc.save("samples/debug_rects.pdf")