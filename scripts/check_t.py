import pymupdf

page = pymupdf.open("samples/redacted_ai.pdf")[0]
print(repr(page.get_text()))