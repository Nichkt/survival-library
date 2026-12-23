"""Render Google Play graphics with Pillow; no external assets are required."""

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


HERE = Path(__file__).resolve().parent
DARK = "#142b25"
GREEN = "#245b48"
PAPER = "#f6f5ef"
ORANGE = "#e89c65"
MUTED = "#b8cbb9"


def font(size, bold=False, serif=False):
    windows = Path("C:/Windows/Fonts")
    if serif:
        candidates = [windows / ("georgiab.ttf" if bold else "georgia.ttf"), "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf", "DejaVuSerif-Bold.ttf" if bold else "DejaVuSerif.ttf"]
    else:
        candidates = [windows / ("segoeuib.ttf" if bold else "segoeui.ttf"), "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"]
    for candidate in candidates:
        try:
            return ImageFont.truetype(str(candidate), size)
        except OSError:
            continue
    raise FileNotFoundError("A system sans/serif font is required to render the graphics.")


def point(center, radius, angle):
    angle = math.radians(angle)
    return center[0] + math.cos(angle) * radius, center[1] + math.sin(angle) * radius


def compass(draw, center, radius, width=3):
    x, y = center
    draw.ellipse((x - radius, y - radius, x + radius, y + radius), outline=PAPER, width=width)
    for angle in (0, 90, 180, 270):
        draw.line((point(center, radius - 6, angle), point(center, radius - 23, angle)), fill=PAPER, width=width)
    def relative(dx, dy):
        return x + dx * radius / 100, y + dy * radius / 100
    draw.polygon([relative(43, -45), relative(23, 14), relative(-37, 43), relative(-14, -23)], fill=ORANGE)
    draw.polygon([relative(43, -45), relative(-3, 6), relative(-37, 43), relative(-14, -23)], fill=PAPER)
    dot = radius * .11
    draw.ellipse((x - dot, y - dot, x + dot, y + dot), fill=DARK, outline=PAPER, width=max(2, width))


def icon():
    scale = 2
    size = 512 * scale
    image = Image.new("RGB", (size, size), DARK)
    draw = ImageDraw.Draw(image)
    compass(draw, (size / 2, size / 2), 168 * scale, 7 * scale)
    image.resize((512, 512), Image.Resampling.LANCZOS).save(HERE / "icon.png")


def feature():
    scale = 2
    width, height = 1024 * scale, 500 * scale
    image = Image.new("RGB", (width, height), DARK)
    draw = ImageDraw.Draw(image)
    for x in range(width):
        blend = x / width
        color = tuple(round(int(DARK[i:i + 2], 16) * (1 - blend * .3) + int(GREEN[i:i + 2], 16) * blend * .3) for i in (1, 3, 5))
        draw.line((x, 0, x, height), fill=color)
    for offset in range(0, 1400, 55):
        draw.line((offset * scale, height, (offset + 370) * scale, 0), fill="#24443a", width=scale)
    compass(draw, (820 * scale, 252 * scale), 170 * scale, 5 * scale)
    draw.ellipse((650 * scale, 82 * scale, 990 * scale, 422 * scale), outline="#4d6d58", width=scale)
    draw.text((70 * scale, 75 * scale), "FIELD NOTES", font=font(20 * scale, bold=True), fill=ORANGE, stroke_width=0)
    draw.text((65 * scale, 120 * scale), "Offline survival", font=font(64 * scale, serif=True), fill=PAPER)
    draw.text((65 * scale, 192 * scale), "guides", font=font(64 * scale, serif=True), fill=PAPER)
    draw.text((70 * scale, 302 * scale), "Search. Save. Read offline.", font=font(26 * scale), fill=MUTED)
    draw.text((70 * scale, 365 * scale), "22 bundled PDFs / 15 offline resources", font=font(19 * scale, bold=True), fill=ORANGE)
    image.resize((1024, 500), Image.Resampling.LANCZOS).save(HERE / "feature.png")


if __name__ == "__main__":
    icon()
    feature()
