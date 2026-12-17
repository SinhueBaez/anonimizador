import pymupdf

doc = pymupdf.open()
page = doc.new_page()
text = (
    "Constancia de empleo\n\n"
    "Esta carta confirma que Juan Pérez trabaja en Acme Corp.\n"
    "Contacto: juan.perez@ejemplo.com, tel 555-123-4567.\n"
    "Domicilio: Calle Principal 123, Buenos Aires.\n"
)
page.insert_text((72, 72), text, fontsize=12)
doc.save("samples/sample.pdf")