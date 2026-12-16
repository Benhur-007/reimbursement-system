"""Labelled fictional test inputs generated in memory, never stored as evidence fixtures."""

from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image, ImageDraw, ImageFont


def font_at(size):
    try:
        return ImageFont.truetype("Arial.ttf", size)
    except OSError:
        return ImageFont.load_default(size=size)


def receipt(
    lines=(
        "North Print",
        "2026-11-12",
        "Printing",
        "Subtotal  $40.00",
        "Tax  $1.60",
        "Total  $41.60",
    ),
):
    page = Image.new("RGB", (680, 540), "#fffcf5")
    draw = ImageDraw.Draw(page)
    for i, line in enumerate(lines):
        size = 46 if i == 0 else 34
        font = font_at(size)
        draw.text((56, 38 + i * 71), line, font=font, fill="#262724")
    draw.line((55, 235, 625, 235), fill="#aea799", width=2)
    draw.line((55, 470, 625, 470), fill="#aea799", width=2)
    draw.text(
        (56, 486),
        "Fictional sample   /   CAD",
        font=font_at(22),
        fill="#65605b",
    )
    data = BytesIO()
    page.save(data, "PNG")
    return SimpleUploadedFile("sample.png", data.getvalue(), content_type="image/png")
