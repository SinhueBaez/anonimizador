import pymupdf

doc = pymupdf.open()
page = doc.new_page()
text = (
    "Employment letter\n\n"
    "This certifies that John Smith works at Acme Corp.\n"
    "Contact: john.smith@example.com, phone 555-123-4567.\n"
    "Address: 123 Main Street, Springfield.\n"
)
page.insert_text((72, 72), text, fontsize=12)
doc.save("samples/sample.pdf")