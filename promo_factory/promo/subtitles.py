"""Крупные субтитры: собираем .ass и вжигаем в кадр через libass."""
from __future__ import annotations

from pathlib import Path

HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,Nunito,64,&H00FFFFFF,&H00FFFFFF,&H00101824,&H80000000,-1,0,0,0,100,100,0,0,1,5,0,2,90,90,470,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def stamp(seconds: float) -> str:
    seconds = max(0.0, seconds)
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def chunk_words(words: list[tuple[str, float, float]], max_words: int = 3,
                max_chars: int = 22) -> list[tuple[str, float, float]]:
    """Группирует слова в короткие «карточки» по 2–3 слова — так читается с телефона."""
    chunks: list[tuple[str, float, float]] = []
    current: list[tuple[str, float, float]] = []

    def flush() -> None:
        if current:
            text = " ".join(w[0] for w in current)
            chunks.append((text, current[0][1], current[-1][2] + 0.18))
            current.clear()

    for word in words:
        candidate = current + [word]
        text = " ".join(w[0] for w in candidate)
        if len(candidate) > max_words or len(text) > max_chars:
            flush()
            current.append(word)
        else:
            current.append(word)
    flush()
    return chunks


def write_ass(tracks: list[dict], path: Path) -> Path:
    """tracks: [{'offset': секунды начала кадра, 'words': [(word, start, end), ...]}]"""
    lines: list[str] = []
    for track in tracks:
        offset = float(track.get("offset", 0.0))
        words = track.get("words") or []
        if not words:
            continue
        for text, start, end in chunk_words(words):
            if end - start < 0.25:
                end = start + 0.25
            safe = text.replace("{", "(").replace("}", ")")
            lines.append(
                f"Dialogue: 0,{stamp(offset + start)},{stamp(offset + end)},Caption,,0,0,0,,{safe}"
            )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(HEADER + "\n".join(lines) + "\n", encoding="utf-8")
    return path
