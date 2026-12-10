"""Отрисовка кадров 1080×1920: фон, карточки, текст, варианты ответа, QR, таймер."""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from . import config, fonts

M = 72                     # боковое поле
RADIUS_BIG = 56
RADIUS_PILL = 999

SUB_BAND_TOP = 1370        # здесь живут субтитры (их вжигает ffmpeg)
TIMER_Y = 1262             # дорожка таймера в кадре вопроса
TIMER_H = 44


# ---------------------------------------------------------------- цвета ---
def hex_rgb(value: str | None, fallback: tuple[int, int, int] = (139, 120, 216)) -> tuple[int, int, int]:
    if not value:
        return fallback
    value = value.strip().lstrip("#")
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    try:
        return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
    except ValueError:
        return fallback


def mix(a: tuple[int, int, int], b: tuple[int, int, int], k: float) -> tuple[int, int, int]:
    return tuple(int(round(a[i] + (b[i] - a[i]) * k)) for i in range(3))  # type: ignore[return-value]


def darken(c: tuple[int, int, int], k: float) -> tuple[int, int, int]:
    return mix(c, (0, 0, 0), k)


# ------------------------------------------------------------- картинки ---
def svg_to_png(svg_path: Path, out_png: Path, size: tuple[int, int] | None = None) -> Path:
    """SVG → PNG. Сначала CairoSVG, затем ffmpeg (librsvg), затем понятная ошибка."""
    out_png.parent.mkdir(parents=True, exist_ok=True)
    try:
        import cairosvg
        cairosvg.svg2png(url=str(svg_path), write_to=str(out_png),
                         output_width=size[0] if size else None,
                         output_height=size[1] if size else None)
        if out_png.exists():
            return out_png
    except Exception:
        pass
    from subprocess import run
    try:
        res = run([config.ffmpeg_bin(), "-hide_banner", "-loglevel", "error", "-y",
                   "-i", str(svg_path), "-frames:v", "1", str(out_png)],
                  capture_output=True, text=True, timeout=60)
        if res.returncode == 0 and out_png.exists():
            return out_png
    except Exception:
        pass
    raise RuntimeError(
        f"Не удалось перевести SVG в PNG: {svg_path}\n"
        "На сервере поставьте: sudo apt install -y libcairo2 (для CairoSVG)"
    )


def load_image(path: Path | None) -> Image.Image | None:
    if not path or not Path(path).exists():
        return None
    suffix = Path(path).suffix.lower()
    if suffix == ".svg":
        tmp = Path(path).with_suffix(".png")
        if not tmp.exists():
            svg_to_png(Path(path), tmp)
        path = tmp
    img = Image.open(path)
    return img.convert("RGB")


def cover(img: Image.Image, size: tuple[int, int]) -> Image.Image:
    """Заполняет рамку без искажений (обрезка по центру)."""
    tw, th = size
    scale = max(tw / img.width, th / img.height)
    nw, nh = max(1, math.ceil(img.width * scale)), max(1, math.ceil(img.height * scale))
    resized = img.resize((nw, nh), Image.LANCZOS)
    left = (nw - tw) // 2
    top = int((nh - th) * 0.42)          # чуть выше центра — там обычно герой
    return resized.crop((left, top, left + tw, top + th))


def rounded(img: Image.Image, radius: int) -> Image.Image:
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, img.width - 1, img.height - 1),
                                           radius=radius, fill=255)
    out = img.convert("RGBA")
    out.putalpha(mask)
    return out


def gradient(size: tuple[int, int], top: tuple[int, int, int],
             bottom: tuple[int, int, int]) -> Image.Image:
    w, h = size
    strip = Image.new("RGB", (1, h))
    for y in range(h):
        strip.putpixel((0, y), mix(top, bottom, y / max(1, h - 1)))
    return strip.resize((w, h), Image.BILINEAR)


def backdrop(image: Image.Image | None, accent: tuple[int, int, int]) -> Image.Image:
    """Фон кадра: мягкое размытое фото + глубина; если фото нет — градиент со свечением."""
    if image is not None:
        base = cover(image, (config.WIDTH, config.HEIGHT))
        base = base.filter(ImageFilter.GaussianBlur(30))
        base = Image.blend(base, Image.new("RGB", base.size, darken(accent, 0.55)), 0.35)
    else:
        base = gradient((config.WIDTH, config.HEIGHT), darken(accent, 0.55), config.BG_DARK)

    glow = Image.new("RGB", base.size, (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((-380, -520, config.WIDTH + 380, 900), fill=mix(accent, config.BG_DARK, 0.25))
    glow = glow.filter(ImageFilter.GaussianBlur(180))
    base = Image.blend(base, glow, 0.55)

    shade = Image.new("RGBA", base.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    for y in range(config.HEIGHT):
        k = 0.60 if y > config.HEIGHT * 0.45 else 0.22
        alpha = int(255 * k * (y / config.HEIGHT) ** 0.8)
        sd.line([(0, y), (config.WIDTH, y)], fill=(6, 8, 14, alpha))
    return Image.alpha_composite(base.convert("RGBA"), shade)


# ---------------------------------------------------------------- слой ---
def layer_of(base: Image.Image) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    """Прозрачный слой: полупрозрачные плашки нельзя рисовать прямо на основе."""
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    return layer, ImageDraw.Draw(layer)


def pill(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int],
         fill=None, outline=None, width: int = 3, radius: int = 40) -> None:
    r = min(radius, (box[3] - box[1]) // 2, (box[2] - box[0]) // 2)
    draw.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=width)


def text_block(target, text: str, box: tuple[int, int, int, int],
               size_max: int = 96, size_min: int = 34, weight: int = 900,
               fill: tuple[int, int, int] = config.TEXT, align: str = "left",
               stroke: int = 0, line_gap: float = 1.12) -> tuple[int, list[str]]:
    x, y, w, h = box
    font, lines, size = fonts.fit(text, w, h, size_max, size_min, weight, line_gap)
    draw = ImageDraw.Draw(target)
    line_h = int(size * line_gap)
    for i, line in enumerate(lines):
        line_w = font.getlength(line)
        if align == "center":
            px = x + (w - line_w) / 2
        elif align == "right":
            px = x + w - line_w
        else:
            px = x
        draw.text((px, y + i * line_h), line, font=font, fill=fill,
                  stroke_width=stroke, stroke_fill=darken(fill, 0.85))
    return size, lines


def chip(layer: ImageDraw.ImageDraw, x: int, y: int, text: str, size: int = 40,
         bg: tuple[int, int, int, int] = (255, 255, 255, 40),
         fg: tuple[int, int, int] = config.TEXT) -> int:
    font = fonts.get_font(size, 800)
    text = fonts.clean_text(text)
    w = int(font.getlength(text)) + 54
    pill(layer, (x, y, x + w, y + size + 34), bg, radius=RADIUS_PILL)
    layer.text((x + 27, y + 16), text, font=font, fill=fg)
    return w


def image_card(base: Image.Image, image: Image.Image | None, box: tuple[int, int, int, int],
               radius: int = RADIUS_BIG) -> None:
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    shadow = Image.new("RGBA", (w + 120, h + 120), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((60, 70, 60 + w, 70 + h), radius=radius + 10,
                                             fill=(0, 0, 0, 130))
    shadow = shadow.filter(ImageFilter.GaussianBlur(28))
    base.alpha_composite(shadow, (x0 - 60, y0 - 60))
    if image is None:
        placeholder = gradient((w, h), (48, 54, 78), (26, 30, 44))
        base.alpha_composite(rounded(placeholder, radius), (x0, y0))
        return
    base.alpha_composite(rounded(cover(image, (w, h)), radius), (x0, y0))


def qr_png(link: str, out: Path, box: int = 300) -> Path:
    import qrcode
    qr = qrcode.QRCode(border=1, box_size=12)
    qr.add_data(link)
    qr.make(fit=True)
    img = qr.make_image(fill_color=(12, 16, 26), back_color=(255, 255, 255)).convert("RGB")
    img = img.resize((box, box), Image.NEAREST)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out


# ---------------------------------------------------------------- кадры ---
def _accent(ctx: dict) -> tuple[int, int, int]:
    return hex_rgb(ctx.get("accent"))


def scene_hook(scene: dict, ctx: dict) -> Image.Image:
    accent = _accent(ctx)
    photo = load_image(scene.get("image"))
    base = backdrop(photo, accent)
    layer, draw = layer_of(base)

    title_line = ctx["title"] + (f" · {ctx['age']}" if ctx.get("age") else "")
    chip(draw, M, 92, title_line, size=38, bg=(*mix(accent, (255, 255, 255), 0.12), 150))

    size, lines = text_block(layer, scene["title"], (M, 190, config.WIDTH - 2 * M, 330),
                             size_max=104, size_min=56, weight=900, stroke=2)

    note = scene.get("note") or ""
    note_top = 190 + len(lines) * int(size * 1.12) + 30
    if note:
        text_block(layer, note, (M, note_top, config.WIDTH - 2 * M, 96),
                   size_max=56, size_min=34, weight=700, fill=config.TEXT_DIM)

    line_y = min(620, note_top + (96 if note else 130))
    draw.rounded_rectangle((M, line_y, M + 220, line_y + 10), radius=5,
                           fill=(*accent, 255))
    base.alpha_composite(layer)

    image_card(base, photo, (M, 664, config.WIDTH - M, 1336))
    return base


def scene_question(scene: dict, ctx: dict) -> Image.Image:
    accent = _accent(ctx)
    photo = load_image(scene.get("image"))
    base = backdrop(photo, accent)

    text_block(base, scene["title"], (M, 172, config.WIDTH - 2 * M, 224),
               size_max=68, size_min=38, weight=900, stroke=2)

    image_card(base, photo, (M, 418, config.WIDTH - M, 928), radius=44)

    layer, draw = layer_of(base)
    chip(draw, M, 96, scene.get("label") or "Вопрос", size=36,
         bg=(*accent, 245), fg=(12, 14, 22))

    letters = ctx.get("option_letters", "АБВ")
    y = 936
    for i, option in enumerate(scene.get("options", [])):
        state = option.get("state", "idle")
        if state == "correct":
            box_fill, border, border_w, fg = (*config.GREEN_DARK, 250), (*config.GREEN, 255), 6, config.TEXT
        elif state == "muted":
            box_fill, border, border_w, fg = (12, 14, 22, 170), (255, 255, 255, 46), 2, (156, 162, 178)
        else:
            box_fill, border, border_w, fg = (18, 20, 30, 205), (255, 255, 255, 70), 3, config.TEXT
        pill(draw, (M, y, config.WIDTH - M, y + 96), box_fill, border, border_w, radius=30)

        cx, cy = M + 58, y + 48
        draw.ellipse((cx - 30, cy - 30, cx + 30, cy + 30),
                     fill=(*accent, 255) if state != "muted" else (255, 255, 255, 60))
        letter_font = fonts.get_font(34, 900)
        draw.text((cx - letter_font.getlength(letters[i]) / 2, cy - 21), letters[i],
                  font=letter_font, fill=(14, 16, 24))

        text_font, lines, _ = fonts.fit(option.get("text", ""), config.WIDTH - 2 * M - 176, 72,
                                        40, 26, 700)
        ty = y + 48 - (len(lines) * 46) / 2
        for k, line in enumerate(lines[:2]):
            draw.text((M + 110, ty + k * 46), line, font=text_font, fill=fg)
        y += 102

    # дорожка таймера (саму анимацию накладывает ffmpeg)
    pill(draw, (M, TIMER_Y, config.WIDTH - M, TIMER_Y + TIMER_H),
         (255, 255, 255, 46), (255, 255, 255, 60), 2, radius=TIMER_H // 2)
    base.alpha_composite(layer)
    return base


def scene_answer(scene: dict, ctx: dict) -> Image.Image:
    accent = _accent(ctx)
    photo = load_image(scene.get("image"))
    base = backdrop(photo, accent)

    image_card(base, photo, (M, 880, config.WIDTH - M, 1310), radius=36)

    layer, draw = layer_of(base)
    chip(draw, M, 96, scene.get("label") or "Правильный ответ", size=36,
         bg=(*config.GREEN_DARK, 245), fg=config.TEXT)

    y = 182
    for option in scene.get("options", []):
        state = option.get("state", "correct" if option.get("correct") else "muted")
        if state == "correct":
            box_fill, border, border_w, fg = (*config.GREEN_DARK, 250), (*config.GREEN, 255), 6, config.TEXT
        else:
            box_fill, border, border_w, fg = (12, 14, 22, 175), (255, 255, 255, 40), 2, (152, 158, 174)
        pill(draw, (M, y, config.WIDTH - M, y + 100), box_fill, border, border_w, radius=30)
        text_font, lines, _ = fonts.fit(option.get("text", ""), config.WIDTH - 2 * M - 116, 76,
                                        40, 26, 800)
        ty = y + 50 - (len(lines) * 46) / 2
        for k, line in enumerate(lines[:2]):
            draw.text((M + 40, ty + k * 46), line, font=text_font, fill=fg)
        if state == "correct":
            draw.line((config.WIDTH - M - 76, y + 50, config.WIDTH - M - 54, y + 72,
                       config.WIDTH - M - 26, y + 28), fill=config.GREEN, width=9, joint="curve")
        y += 106

    card_top = y + 22
    card_h = 288
    pill(draw, (M, card_top, config.WIDTH - M, card_top + card_h),
         (255, 255, 255, 34), (255, 255, 255, 56), 2, radius=36)
    base.alpha_composite(layer)

    text_block(base, scene.get("explain", ""), (M + 34, card_top + 30, config.WIDTH - 2 * M - 68, card_h - 50),
               size_max=48, size_min=28, weight=700, fill=config.TEXT_DIM)
    return base


def scene_feature(scene: dict, ctx: dict) -> Image.Image:
    accent = _accent(ctx)
    photo = load_image(scene.get("image"))
    base = backdrop(photo, accent)
    image_card(base, photo, (M, 150, config.WIDTH - M, 1076), radius=RADIUS_BIG)

    layer, draw = layer_of(base)
    total = max(1, int(scene.get("total", 1)))
    index = int(scene.get("index", 0))
    dot_w, gap = 56, 14
    x = M
    for i in range(total):
        draw.rounded_rectangle((x, 1104, x + dot_w, 1116), radius=6,
                               fill=(*accent, 255) if i <= index else (255, 255, 255, 70))
        x += dot_w + gap
    base.alpha_composite(layer)

    text_block(base, scene["title"], (M, 1142, config.WIDTH - 2 * M, 196),
               size_max=72, size_min=40, weight=900, stroke=2)
    return base


def scene_cta(scene: dict, ctx: dict) -> Image.Image:
    accent = _accent(ctx)
    base = backdrop(None, accent)

    text_block(base, ctx["title"], (M, 250, config.WIDTH - 2 * M, 300),
               size_max=118, size_min=62, weight=900, align="center", stroke=3)

    layer, draw = layer_of(base)
    y = 570
    if ctx.get("age"):
        label = ctx.get("age_line") or str(ctx["age"])
        font = fonts.get_font(44, 800)
        w = int(font.getlength(label)) + 78
        pill(draw, ((config.WIDTH - w) // 2, y, (config.WIDTH + w) // 2, y + 80),
             (*accent, 250), radius=RADIUS_PILL)
        draw.text(((config.WIDTH - font.getlength(label)) / 2, y + 17), label,
                  font=font, fill=(12, 14, 22))
        y += 118
    base.alpha_composite(layer)

    text_block(base, scene.get("title", ""), (M, y, config.WIDTH - 2 * M, 330),
               size_max=64, size_min=36, weight=800, align="center")

    link = ctx.get("link") or ""
    if link:
        qr_path = scene.get("qr_path")
        box = 320
        qr_top = 1120
        if qr_path and Path(qr_path).exists():
            qr_img = Image.open(qr_path).convert("RGB").resize((box, box), Image.LANCZOS)
            frame = Image.new("RGBA", (box + 44, box + 44), (255, 255, 255, 255))
            base.alpha_composite(rounded(frame, 40), ((config.WIDTH - box - 44) // 2, qr_top))
            base.alpha_composite(rounded(qr_img, 24), ((config.WIDTH - box) // 2, qr_top + 22))
        text_block(base, link.replace("https://", "").replace("http://", ""),
                   (M, qr_top + box + 56, config.WIDTH - 2 * M, 70),
                   size_max=42, size_min=24, weight=700, align="center", fill=config.TEXT_DIM)
    return base


RENDERERS = {
    "hook": scene_hook,
    "question": scene_question,
    "answer": scene_answer,
    "feature": scene_feature,
    "cta": scene_cta,
}


def render_scene(scene: dict, ctx: dict, out_path: Path) -> Path:
    renderer = RENDERERS[scene["kind"]]
    base = renderer(scene, ctx)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    base.convert("RGB").save(out_path, quality=95)
    return out_path


# --------------------------------------------------------------- таймер ---
def timer_frames(folder: Path, accent: tuple[int, int, int], seconds: float,
                 width: int, height: int = TIMER_H, fps: int = config.FPS) -> int:
    """Прозрачные кадры бегущей полоски с цифрой отсчёта внутри неё."""
    folder.mkdir(parents=True, exist_ok=True)
    total = int(seconds * fps)
    digit_font = fonts.get_font(40, 900)
    fill_color = mix(accent, config.GOLD, 0.55)
    for frame in range(total):
        progress = (frame + 1) / total
        img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        fill_w = max(int(width * progress), height)
        pill(draw, (0, 0, fill_w, height), (*fill_color, 255), radius=height // 2)
        draw.rounded_rectangle((2, 2, max(fill_w - 2, 6), height // 2 - 2), radius=height // 4,
                               fill=(255, 255, 255, 70))
        left = max(1, math.ceil(seconds - frame / fps))
        digit = str(left)
        draw.text((width - 26 - digit_font.getlength(digit), (height - 46) / 2), digit,
                  font=digit_font, fill=(255, 255, 255, 245),
                  stroke_width=3, stroke_fill=(10, 12, 20, 230))
        img.save(folder / f"frame_{frame:04d}.png")
    return total
