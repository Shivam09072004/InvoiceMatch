"""Generate sample purchase orders and invoices for InvoiceMatch tests and demos."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[2]
SAMPLES_DIR = ROOT / "samples"

COLUMNS = {"name": 50, "qty": 320, "unit": 400, "total": 500}


def draw_pdf(
    path: Path,
    *,
    title: str,
    supplier: str | None,
    number_label: str,
    number: str | None,
    date: str | None,
    currency: str | None,
    items: list[tuple[str, str, str, str | None]],
    summary: list[tuple[str, str]],
) -> None:
    page_width, page_height = A4
    pdf = canvas.Canvas(str(path), pagesize=A4)
    y = page_height - 60
    pdf.setFont("Helvetica-Bold", 18)
    pdf.drawString(COLUMNS["name"], y, title)
    y -= 40

    pdf.setFont("Helvetica", 11)
    if supplier is not None:
        pdf.drawString(COLUMNS["name"], y, f"Supplier: {supplier}")
        y -= 20
    if number is not None:
        pdf.drawString(COLUMNS["name"], y, f"{number_label}: {number}")
        y -= 20
    if date is not None:
        pdf.drawString(COLUMNS["name"], y, f"Date: {date}")
        y -= 20
    if currency is not None:
        pdf.drawString(COLUMNS["name"], y, f"Currency: {currency}")
        y -= 20

    y -= 24
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawString(COLUMNS["name"], y, "Item")
    pdf.drawString(COLUMNS["qty"], y, "Qty")
    pdf.drawString(COLUMNS["unit"], y, "Unit Price")
    pdf.drawString(COLUMNS["total"], y, "Line Total")
    y -= 8
    pdf.line(COLUMNS["name"], y, page_width - 50, y)
    y -= 22

    pdf.setFont("Helvetica", 11)
    for name, qty, unit_price, line_total in items:
        pdf.drawString(COLUMNS["name"], y, name)
        pdf.drawString(COLUMNS["qty"], y, qty)
        pdf.drawString(COLUMNS["unit"], y, unit_price)
        if line_total is not None:
            pdf.drawString(COLUMNS["total"], y, line_total)
        y -= 22

    y -= 16
    pdf.line(COLUMNS["name"], y, page_width - 50, y)
    y -= 24
    for label, value in summary:
        pdf.drawString(COLUMNS["unit"], y, f"{label}: {value}")
        y -= 20

    pdf.showPage()
    pdf.save()


def draw_image(path: Path, lines: list[str]) -> None:
    font = None
    for candidate in (
        r"C:\Windows\Fonts\arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
    ):
        if Path(candidate).exists():
            font = ImageFont.truetype(candidate, 32)
            break
    if font is None:
        font = ImageFont.load_default(size=32)

    line_height = 52
    width = 1700
    height = 80 + line_height * len(lines)
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    y = 50
    for line in lines:
        draw.text((60, y), line, fill="black", font=font)
        y += line_height
    image.save(path)


def main() -> None:
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)

    # Standard purchase order: Shirts 100 x 200 = 20000, Jeans 50 x 500 = 25000, total 45000.
    standard_po_items = [
        ("Shirts", "100", "200.00", "20000.00"),
        ("Jeans", "50", "500.00", "25000.00"),
    ]
    zero_summary = [("Tax", "0.00"), ("Discount", "0.00")]

    draw_pdf(
        SAMPLES_DIR / "po_standard.pdf",
        title="PURCHASE ORDER",
        supplier="Acme Traders Pvt Ltd",
        number_label="PO Number",
        number="PO-1001",
        date="2026-01-15",
        currency="INR",
        items=standard_po_items,
        summary=[*zero_summary, ("Total", "45000.00")],
    )

    # Invoice with a price difference on Shirts (220 instead of 200), total 47000.
    draw_pdf(
        SAMPLES_DIR / "invoice_price_diff.pdf",
        title="INVOICE",
        supplier="Acme Traders Pvt Ltd",
        number_label="Invoice Number",
        number="INV-2001",
        date="2026-01-20",
        currency="INR",
        items=[
            ("Shirts", "100", "220.00", "22000.00"),
            ("Jeans", "50", "500.00", "25000.00"),
        ],
        summary=[*zero_summary, ("Total", "47000.00")],
    )

    # Identical invoice: total 45000.
    draw_pdf(
        SAMPLES_DIR / "invoice_identical.pdf",
        title="INVOICE",
        supplier="Acme Traders Pvt Ltd",
        number_label="Invoice Number",
        number="INV-2002",
        date="2026-01-20",
        currency="INR",
        items=standard_po_items,
        summary=[*zero_summary, ("Total", "45000.00")],
    )

    # Missing item: Jeans is not invoiced, total 20000.
    draw_pdf(
        SAMPLES_DIR / "invoice_missing_item.pdf",
        title="INVOICE",
        supplier="Acme Traders Pvt Ltd",
        number_label="Invoice Number",
        number="INV-2003",
        date="2026-01-20",
        currency="INR",
        items=[("Shirts", "100", "200.00", "20000.00")],
        summary=[*zero_summary, ("Total", "20000.00")],
    )

    # Extra item: Cap is added, total 46000.
    draw_pdf(
        SAMPLES_DIR / "invoice_extra_item.pdf",
        title="INVOICE",
        supplier="Acme Traders Pvt Ltd",
        number_label="Invoice Number",
        number="INV-2004",
        date="2026-01-20",
        currency="INR",
        items=[*standard_po_items, ("Cap", "10", "100.00", "1000.00")],
        summary=[*zero_summary, ("Total", "46000.00")],
    )

    # Fuzzy match pair: Formal Shirt vs Formal Shirts.
    draw_pdf(
        SAMPLES_DIR / "po_fuzzy.pdf",
        title="PURCHASE ORDER",
        supplier="Acme Traders Pvt Ltd",
        number_label="PO Number",
        number="PO-1002",
        date="2026-01-15",
        currency="INR",
        items=[("Formal Shirt", "100", "200.00", "20000.00")],
        summary=[*zero_summary, ("Total", "20000.00")],
    )
    draw_pdf(
        SAMPLES_DIR / "invoice_fuzzy.pdf",
        title="INVOICE",
        supplier="Acme Traders Pvt Ltd",
        number_label="Invoice Number",
        number="INV-2005",
        date="2026-01-20",
        currency="INR",
        items=[("Formal Shirts", "100", "200.00", "20000.00")],
        summary=[*zero_summary, ("Total", "20000.00")],
    )

    # Variant mismatch: capacity 32GB vs 64GB.
    draw_pdf(
        SAMPLES_DIR / "po_variant_capacity.pdf",
        title="PURCHASE ORDER",
        supplier="Acme Traders Pvt Ltd",
        number_label="PO Number",
        number="PO-1003",
        date="2026-01-15",
        currency="INR",
        items=[("Portable SSD 32GB", "2", "1500.00", "3000.00")],
        summary=[*zero_summary, ("Total", "3000.00")],
    )
    draw_pdf(
        SAMPLES_DIR / "invoice_variant_capacity.pdf",
        title="INVOICE",
        supplier="Acme Traders Pvt Ltd",
        number_label="Invoice Number",
        number="INV-2006",
        date="2026-01-20",
        currency="INR",
        items=[("Portable SSD 64GB", "2", "1500.00", "3000.00")],
        summary=[*zero_summary, ("Total", "3000.00")],
    )

    # Variant mismatch: size M vs L.
    draw_pdf(
        SAMPLES_DIR / "po_variant_size.pdf",
        title="PURCHASE ORDER",
        supplier="Acme Traders Pvt Ltd",
        number_label="PO Number",
        number="PO-1004",
        date="2026-01-15",
        currency="INR",
        items=[("Cotton Shirt Size M", "10", "500.00", "5000.00")],
        summary=[*zero_summary, ("Total", "5000.00")],
    )
    draw_pdf(
        SAMPLES_DIR / "invoice_variant_size.pdf",
        title="INVOICE",
        supplier="Acme Traders Pvt Ltd",
        number_label="Invoice Number",
        number="INV-2007",
        date="2026-01-20",
        currency="INR",
        items=[("Cotton Shirt Size L", "10", "500.00", "5000.00")],
        summary=[*zero_summary, ("Total", "5000.00")],
    )

    # Wrong total: lines match the PO (sum 45000) but the invoice states 50000.
    draw_pdf(
        SAMPLES_DIR / "invoice_wrong_total.pdf",
        title="INVOICE",
        supplier="Acme Traders Pvt Ltd",
        number_label="Invoice Number",
        number="INV-2008",
        date="2026-01-20",
        currency="INR",
        items=standard_po_items,
        summary=[*zero_summary, ("Total", "50000.00")],
    )

    # Missing values: no supplier, no date, no tax, no discount; Shirts line has no line total.
    draw_pdf(
        SAMPLES_DIR / "po_missing_fields.pdf",
        title="PURCHASE ORDER",
        supplier=None,
        number_label="PO Number",
        number="PO-1005",
        date=None,
        currency=None,
        items=[("Shirts", "100", "200.00", None)],
        summary=[("Total", "20000.00")],
    )

    # Image invoice (PNG and JPG) for OCR: same numbers as invoice_price_diff.
    image_lines = [
        "INVOICE",
        "Supplier: Acme Traders Pvt Ltd",
        "Invoice Number: INV-2009",
        "Date: 2026-01-20",
        "Currency: INR",
        "",
        "Item      Qty      Unit Price      Line Total",
        "Shirts    100      220.00          22000.00",
        "Jeans     50       500.00          25000.00",
        "",
        "Tax: 0.00",
        "Discount: 0.00",
        "Total: 47000.00",
    ]
    draw_image(SAMPLES_DIR / "invoice_image.png", image_lines)
    draw_image(SAMPLES_DIR / "invoice_image.jpg", image_lines)

    # Scanned PDF for OCR: build a fresh image and save it as PDF.
    scanned_png = SAMPLES_DIR / "_scanned_source.png"
    draw_image(scanned_png, image_lines)
    with Image.open(scanned_png) as scanned:
        scanned.convert("RGB").save(SAMPLES_DIR / "invoice_scanned.pdf", "PDF", resolution=150.0)
    scanned_png.unlink()

    # Bad file: has a PDF header but is not a valid PDF.
    (SAMPLES_DIR / "bad.pdf").write_bytes(
        b"%PDF-1.4\n% broken sample file\n1 0 obj\n<< /Type /Catalog >>\nthis is not a valid PDF body\n"
    )

    print(f"Samples written to {SAMPLES_DIR}")
    for file in sorted(SAMPLES_DIR.iterdir()):
        print(f" - {file.name} ({file.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
