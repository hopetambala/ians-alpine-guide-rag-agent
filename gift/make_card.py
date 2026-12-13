"""Make the 4 × 6 inch print card: python gift/make_card.py https://your-gift-url/

Requires Pillow, ReportLab and pypdfium2, only for regenerating the artwork.
"""
import argparse
import io
from pathlib import Path
from urllib.parse import urlsplit

import pypdfium2 as pdfium
from PIL import Image, ImageOps
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.lib import colors
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

HERE = Path(__file__).resolve().parent
PAPER = colors.HexColor("#f8f4e9")
SPRUCE = colors.HexColor("#173e34")
RUST = colors.HexColor("#9c422b")
RULE = colors.HexColor("#b4b7a5")


def small_caps(page, x, y, content, align_right=False):
    font = "Helvetica-Bold"
    size = 6.3
    tracking = 1.05
    if align_right:
        x -= stringWidth(content, font, size) + (len(content) - 1) * tracking
    text = page.beginText(x, y)
    text.setFont(font, size)
    text.setCharSpace(tracking)
    text.textOut(content)
    text.setCharSpace(0)
    page.drawText(text)


def draw_qr(page, url, x, y, size):
    # Four clear modules on each edge are part of the QR quiet zone.
    code = QrCodeWidget(url, barLevel="M").qr
    code.make()
    count = code.getModuleCount()
    module = size / (count + 8)
    page.setFillColor(colors.white)
    page.rect(x, y, size, size, fill=1, stroke=0)
    page.setFillColor(SPRUCE)
    path = page.beginPath()
    for row in range(count):
        for column in range(count):
            if code.isDark(row, column):
                path.rect(x + (column + 4) * module, y + (count - row + 3) * module,
                          module, module)
    page.drawPath(path, fill=1, stroke=0)
    page.linkURL(url, (x, y, x + size, y + size), relative=0, thickness=0)


def make_card(url, output):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Provide the public HTTPS address of the gift.")
    address = url.removeprefix("https://").rstrip("/")
    font_size = min(9, 248 / stringWidth(address, "Helvetica", 1))
    if font_size < 7:
        raise ValueError("Use a shorter, human-readable gift address.")

    output.mkdir(parents=True, exist_ok=True)
    pdf = output / "ians-alpine-gift-card.pdf"
    page = Canvas(str(pdf), pagesize=(288, 432), pageCompression=1)
    page.setTitle("Merry Christmas, Ian")
    page.setAuthor("Hope")
    page.setSubject("Ian’s Alpine Guide • 4 × 6 inch gift card")
    page.setFillColor(PAPER)
    page.rect(0, 0, 288, 432, fill=1, stroke=0)

    page.setStrokeColor(SPRUCE)
    page.setLineWidth(1.2)
    mark = page.beginPath()
    mark.moveTo(20, 403)
    mark.lineTo(25, 411)
    mark.lineTo(30, 403)
    mark.lineTo(32.7, 407.2)
    mark.lineTo(35.4, 403)
    page.drawPath(mark)
    page.setFillColor(SPRUCE)
    small_caps(page, 42, 404, "ALPINE FIELD NOTES")
    small_caps(page, 268, 404, "FROM HOPE", align_right=True)
    page.setLineWidth(0.55)
    page.setStrokeColor(RULE)
    page.line(20, 392, 268, 392)
    page.setFont("Times-Roman", 34)
    page.drawString(19, 355, "Merry Christmas,")
    page.setFillColor(RUST)
    page.setFont("Times-Italic", 46)
    page.drawString(18, 311, "Ian.")

    source = HERE.parent / "site" / "sierra.webp"
    with Image.open(source) as landscape:
        photo = ImageOps.fit(landscape.convert("RGB"), (1240, 680), centering=(0.5, 0.35))
        jpeg = io.BytesIO()
        photo.save(jpeg, format="JPEG", quality=89)
        jpeg.seek(0)
        page.drawImage(ImageReader(jpeg), 20, 160, width=248, height=136)

    page.setFillColor(SPRUCE)
    page.setFont("Times-Roman", 22)
    page.drawString(20, 122, "Open your gift")
    page.setFont("Helvetica", 10.4)
    for y, line in [(102, "Point your phone camera"), (88, "at the code to unwrap"), (74, "your alpine guide.")]:
        page.drawString(20, y, line)
    draw_qr(page, url, 174, 55, 94)
    page.line(20, 43, 268, 43)
    page.setFillColor(SPRUCE)
    page.setFont("Helvetica", font_size)
    page.drawString(20, 25, address)
    page.linkURL(url, (20, 21, 268, 36), relative=0, thickness=0)
    page.showPage()
    page.save()

    with pdfium.PdfDocument(str(pdf)) as document:
        bitmap = document[0].render(scale=300 / 72)
        image = bitmap.to_pil().crop((0, 0, 1200, 1800))
        image.save(output / "ians-alpine-gift-card.png", dpi=(300, 300))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("--output", type=Path, default=HERE)
    args = parser.parse_args()
    make_card(args.url, args.output)
