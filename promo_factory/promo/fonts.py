"""Шрифты, перенос строк и автоподбор кегля. Только локальные файлы."""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from PIL import ImageFont

from . import config

# эмодзи и пиктограммы не рисуем на кадре: в локальных шрифтах нет цветных глифов
_EMOJI = re.compile(
    "[" "\U0001F000-\U0001FAFF" "\U00002600-\U000027BF" "\U0001F1E6-\U0001F1FF"
    "\U00002190-\U000021FF" "\U0000FE0F" "\U00002B00-\U00002BFF" "\U0000200D" "]",
    flags=re.UNICODE,
)

NUNITO = config.FONTS_DIR / "Nunito-Variable.ttf"
DEJAVU_BOLD = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
DEJAVU = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")


def clean_text(text: str) -> str:
    """Убирает эмодзи и лишние пробелы — чтобы на кадре не было пустых квадратов."""
    text = _EMOJI.sub("", text or "")
    return re.sub(r"[ \t]+", " ", text).strip()


@lru_cache(maxsize=64)
def get_font(size: int, weight: int = 800) -> ImageFont.FreeTypeFont:
    if NUNITO.exists():
        font = ImageFont.truetype(str(NUNITO), size)
        try:
            font.set_variation_by_axes([max(200, min(1000, weight))])
        except Exception:
            pass
        return font
    fallback = DEJAVU_BOLD if weight >= 600 and DEJAVU_BOLD.exists() else DEJAVU
    if fallback.exists():
        return ImageFont.truetype(str(fallback), size)
    # последний шанс — встроенный шрифт Pillow
    return ImageFont.load_default(size)


def text_width(text: str, font) -> float:
    return font.getlength(text)


def wrap(text: str, font, max_width: int) -> list[str]:
    """Перенос по словам с учётом ширины. Длинные слова режем по буквам."""
    words = clean_text(text).split()
    lines: list[str] = []
    current = ""
    for word in words:
        trial = f"{current} {word}".strip()
        if font.getlength(trial) <= max_width or not current:
            if font.getlength(trial) > max_width and not current:
                # слово шире строки — режем
                part = ""
                for ch in word:
                    if font.getlength(part + ch) > max_width and part:
                        lines.append(part)
                        part = ch
                    else:
                        part += ch
                current = part
            else:
                current = trial
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def fit(text: str, max_width: int, max_height: int, max_size: int, min_size: int,
        weight: int = 900, line_gap: float = 1.14) -> tuple[object, list[str], int]:
    """Подбирает кегль так, чтобы текст влез в рамку. Возвращает (шрифт, строки, кегль)."""
    size = max_size
    while size > min_size:
        font = get_font(size, weight)
        lines = wrap(text, font, max_width)
        height = len(lines) * size * line_gap
        if height <= max_height:
            return font, lines, size
        size -= 4
    font = get_font(min_size, weight)
    return font, wrap(text, font, max_width), min_size
