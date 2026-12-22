"""Étiquettes à coller sur les bobines : 50 × 30 mm à 300 points par pouce, avec un code QR lu par « Scanner ».

Le code contient « filotheque:bobine:<numéro> » et non une adresse : celle de l'interface change à chaque
connexion à Home Assistant. Même image pour une étiquette seule (PNG) et pour la planche A4 (PDF)."""
import io
from functools import lru_cache
from pathlib import Path

import segno
from PIL import Image, ImageDraw, ImageFont

from ..routers.catalog import kind_text

DPI = 300


def _px(mm: float) -> int:
    return round(mm * DPI / 25.4)


LABEL_PX = (_px(50), _px(30))
PAGE_PX = (_px(210), _px(297))
COLUMNS, ROWS = 3, 8
GAP = _px(4)
PER_PAGE = COLUMNS * ROWS
MARGIN = _px(2)
FONTS = Path("/usr/share/fonts/truetype/dejavu")  # paquet fonts-dejavu-core (Dockerfile)


def code_text(spool_id: int) -> str:
    return f"filotheque:bobine:{spool_id}"


@lru_cache(maxsize=32)
def _font(size: int, bold: bool = False):
    path = FONTS / ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")
    # police absente (essai hors du module) : celle de Pillow, sans les accents
    return ImageFont.truetype(str(path), size) if path.is_file() else ImageFont.load_default(size)


def fitted_font(text: str, size: int, width: int):
    """Police grasse, réduite jusqu'à ce que `text` tienne en entier (le numéro n'est jamais coupé)."""
    while size > 12 and _font(size, True).getlength(text) > width:
        size -= 2
    return _font(size, True)


def _cut(text: str, font, width: int) -> str:
    if font.getlength(text) <= width:
        return text
    while text and font.getlength(text.rstrip() + "…") > width:
        text = text[:-1]
    return text.rstrip() + "…"


def _wrap(text: str, font, width: int, lines: int) -> list[str]:
    """Texte sur `lines` lignes au plus ; ce qui dépasse est coupé avec « … »."""
    out, words = [], text.split()
    while words:
        line = words.pop(0)
        if len(out) == lines - 1:
            return out + [_cut(" ".join([line, *words]), font, width)]
        while words and font.getlength(f"{line} {words[0]}") <= width:
            line += f" {words.pop(0)}"
        out.append(_cut(line, font, width))
    return out


def label_image(spool: dict) -> Image.Image:
    """`spool` : id, brand, model, material, color_name, translucent."""
    image = Image.new("L", LABEL_PX, 255)
    draw = ImageDraw.Draw(image)
    w, h = LABEL_PX
    qr = segno.make(code_text(spool["id"]), error="m", micro=False)
    side = qr.symbol_size(border=0)[0]
    scale = min((h - 2 * MARGIN) // side, w * 48 // 100 // side)
    size = side * scale
    x0, y0 = MARGIN + scale, (h - size) // 2
    for y, row in enumerate(qr.matrix):
        for x, dark in enumerate(row):
            if dark:
                draw.rectangle((x0 + x * scale, y0 + y * scale, x0 + (x + 1) * scale - 1, y0 + (y + 1) * scale - 1), fill=0)
    x = x0 + size + 4 * scale  # marge blanche exigée autour du code
    width = w - MARGIN - x
    kind = kind_text(spool["model"], spool["material"])
    color = (spool["color_name"] or "Sans nom") + (" translucide" if spool["translucent"] else "")
    number = f"n° {spool['id']}"
    draw.text((x, MARGIN), number, font=fitted_font(number, 54, width), fill=0)
    y = MARGIN + 73
    for text, points, bold, lines in ((color, 32, True, 3), (spool["brand"], 27, False, 1), (kind, 27, False, 2)):
        font = _font(points, bold)
        for line in _wrap(text, font, width, lines):
            draw.text((x, y), line, font=font, fill=0)
            y += round(points * 1.22)
        y += 7
    return image


def label_png(spool: dict) -> bytes:
    out = io.BytesIO()
    label_image(spool).save(out, "PNG", dpi=(DPI, DPI))
    return out.getvalue()


def labels_pdf(spools: list[dict]) -> bytes:
    """Planches A4, 24 étiquettes par page, avec un cadre fin pour découper."""
    pages = []
    left = (PAGE_PX[0] - COLUMNS * LABEL_PX[0] - (COLUMNS - 1) * GAP) // 2
    top = (PAGE_PX[1] - ROWS * LABEL_PX[1] - (ROWS - 1) * GAP) // 2
    for start in range(0, len(spools), PER_PAGE):
        page = Image.new("1", PAGE_PX, 1)  # noir et blanc pur : code net à l'impression
        draw = ImageDraw.Draw(page)
        for i, spool in enumerate(spools[start:start + PER_PAGE]):
            x = left + (i % COLUMNS) * (LABEL_PX[0] + GAP)
            y = top + (i // COLUMNS) * (LABEL_PX[1] + GAP)
            page.paste(label_image(spool).convert("1", dither=Image.Dither.NONE), (x, y))
            draw.rectangle((x, y, x + LABEL_PX[0] - 1, y + LABEL_PX[1] - 1), outline=0)
        pages.append(page)
    out = io.BytesIO()
    pages[0].save(out, "PDF", resolution=DPI, save_all=True, append_images=pages[1:])
    return out.getvalue()
