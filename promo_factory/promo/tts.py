"""Озвучка через edge-tts (бесплатные голоса Microsoft) + запасной тихий вариант."""
from __future__ import annotations

import asyncio
import random
import re
import subprocess
import time
from pathlib import Path

from . import config

TMP_WORD_RE = re.compile(r"\S+")


def ffmpeg(*args: str, timeout: int = 120) -> subprocess.CompletedProcess:
    cmd = [config.ffmpeg_bin(), "-hide_banner", "-loglevel", "error", "-y", *args]
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def probe_duration(path: Path) -> float:
    """Длительность файла без ffprobe: читаем вывод ffmpeg."""
    cmd = [config.ffmpeg_bin(), "-hide_banner", "-i", str(path), "-f", "null", "-"]
    res = subprocess.run(cmd, capture_output=True, text=True)
    matches = re.findall(r"time=(\d+):(\d+):(\d+\.\d+)", res.stderr)
    if matches:
        h, m, s = matches[-1]
        return int(h) * 3600 + int(m) * 60 + float(s)
    return 0.0


def _estimate_duration(text: str, lang: str) -> float:
    words = len(TMP_WORD_RE.findall(text))
    per_word = 0.36 if lang == "en" else 0.44
    return max(1.2, words * per_word + 0.5)


def _even_words(text: str, duration: float) -> list[tuple[str, float, float]]:
    words = TMP_WORD_RE.findall(text)
    if not words:
        return []
    weights = [max(2, len(w)) for w in words]
    total = sum(weights)
    out, t = [], 0.0
    for word, weight in zip(words, weights):
        d = duration * weight / total
        out.append((word, t, t + d))
        t += d
    return out


def _silence(out_mp3: Path, duration: float) -> Path:
    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg("-f", "lavfi", "-i", f"anullsrc=r=44100:cl=mono", "-t", f"{duration:.2f}",
           "-c:a", "libmp3lame", "-q:a", "6", str(out_mp3))
    return out_mp3


async def _edge_stream(text: str, voice: str, out_mp3: Path) -> list[tuple[str, float, float]]:
    import edge_tts

    communicate = edge_tts.Communicate(text, voice, rate=config.SPEECH_RATE)
    audio = bytearray()
    words: list[tuple[str, float, float]] = []
    async with asyncio.timeout(config.TTS_TIMEOUT):
        async for chunk in communicate.stream():
            kind = chunk.get("type")
            if kind == "audio":
                audio += chunk["data"]
            elif kind == "WordBoundary":
                start = chunk["offset"] / 10_000_000
                end = (chunk["offset"] + chunk["duration"]) / 10_000_000
                words.append((chunk["text"], start, end))
    if not audio:
        raise RuntimeError("edge-tts вернул пустой звук")
    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    out_mp3.write_bytes(bytes(audio))
    return words


def synthesize(text: str, lang: str, out_mp3: Path, voice_index: int = 0,
               allow_fallback: bool = False, attempts: int | None = None) -> dict:
    """Озвучивает текст, повторяя попытку при обрыве связи и меняя голос.

    Сервис Microsoft иногда рвёт соединение (код 1006) — особенно с адресов
    GitHub-раннеров. Поэтому: несколько попыток, паузы, смена голоса.
    """
    text = text.strip()
    voices = config.VOICES.get(lang) or config.VOICES[config.DEFAULT_LANG]
    tries = max(1, int(attempts if attempts is not None else config.TTS_ATTEMPTS))

    if not text:
        _silence(out_mp3, 1.0)
        return {"path": out_mp3, "duration": 1.0, "words": [], "fallback": True,
                "voice": voices[0], "attempts": 0}

    last_error: Exception | None = None
    for attempt in range(tries):
        voice = voices[(voice_index + attempt) % len(voices)]
        try:
            words = asyncio.run(_edge_stream(text, voice, out_mp3))
            duration = probe_duration(out_mp3)
            if duration <= 0.2:
                raise RuntimeError("пустая длительность")
            if not words:
                words = _even_words(text, duration)
            return {"path": out_mp3, "duration": duration, "words": words,
                    "fallback": False, "voice": voice, "attempts": attempt + 1}
        except Exception as exc:
            last_error = exc
            if attempt < tries - 1:
                delay = config.TTS_RETRY_DELAYS[min(attempt, len(config.TTS_RETRY_DELAYS) - 1)]
                delay += random.uniform(0, 1.5)
                print(f"   озвучка: попытка {attempt + 1} не удалась ({type(exc).__name__}), "
                      f"жду {delay:.1f} с и пробую голосом {voices[(voice_index + attempt + 1) % len(voices)]}")
                time.sleep(delay)

    message = (
        f"Сервис озвучки Microsoft не ответил после {tries} попыток. "
        f"Последняя ошибка: {last_error}\n"
        "Обычно это временное ограничение по IP (адреса GitHub-раннеров общие). "
        "Что можно сделать: запустить позже, выбрать другой голос (--voice 1) "
        "или собрать без голоса (--tts-fallback)."
    )
    if not allow_fallback:
        raise RuntimeError(message) from last_error
    if True:
        print("   ! озвучка недоступна — этот кадр пойдёт без голоса")
        duration = _estimate_duration(text, lang)
        _silence(out_mp3, duration)
        return {"path": out_mp3, "duration": duration,
                "words": _even_words(text, duration), "fallback": True,
                "voice": voices[voice_index % len(voices)], "attempts": tries}
