"""Настройки конвейера: пути, языки, голоса, тайминги, цвета кадра."""
from __future__ import annotations

import os
from pathlib import Path

# --- пути ---------------------------------------------------------------
PKG_DIR = Path(__file__).resolve().parent
ROOT = PKG_DIR.parent                      # promo_factory/
REPO_ROOT = ROOT.parent                    # корень репозитория

RESOURCES_FILE = ROOT / "resources.json"
STATE_FILE = ROOT / "state.json"
OUT_DIR = ROOT / "out"
ASSETS_DIR = ROOT / "assets"
FONTS_DIR = ASSETS_DIR / "fonts"
MUSIC_DIR = ASSETS_DIR / "music"
TEMPLATES_DIR = ROOT / "templates"
CONTENT_DIR = ROOT / "content"
MEDIA_DIR = ROOT / "media"

# где искать app.json детских приложений (когда заработает фабрика приложений)
APPS_ROOTS = [REPO_ROOT / "apps", CONTENT_DIR]

# --- кадр ---------------------------------------------------------------
WIDTH = 1080
HEIGHT = 1920
FPS = 30
SAFE_TOP = 90
SAFE_BOTTOM = 1600        # ниже — интерфейс TikTok/Reels, туда текст не кладём

# --- языки и голоса edge-tts -------------------------------------------
LANGS = ("ru", "uk", "en")
DEFAULT_LANG = "ru"

VOICES = {
    "ru": ["ru-RU-SvetlanaNeural", "ru-RU-DmitryNeural"],
    "uk": ["uk-UA-PolinaNeural", "uk-UA-OstapNeural"],
    "en": ["en-US-JennyNeural", "en-US-GuyNeural"],
}
VOICE_GENDER = {"ru": "female", "uk": "female", "en": "female"}
SPEECH_RATE = "+10%"        # чуть быстрее обычного — так держит внимание
TTS_TIMEOUT = 60
TTS_ATTEMPTS = 4           # попыток на одну реплику (сервис иногда рвёт соединение)
TTS_RETRY_DELAYS = (2.0, 5.0, 10.0)   # паузы между попытками, секунды
TTS_SCENE_PAUSE = 0.8      # пауза между кадрами, чтобы не злить сервис

# --- шаблоны и длительности (секунды) ----------------------------------
TEMPLATES = ("quiz_short", "app_promo")

QUIZ_SCENES = ("hook", "question", "answer", "cta")
PROMO_SCENES = ("hook", "feature", "cta")

TIMER_SECONDS = 5.0
ANSWER_BEAT = 0.55      # тишина перед разгадкой: держит интригу
# Ограничений по длительности нет: ролик длится столько, сколько нужно тексту.
# Платформы допускают Shorts до 3 минут, Reels до 20 минут, TikTok до 60 минут.
VIDEO_NOTICE = 60.0      # не ограничение, а подсказка в логе (лимит Shorts с чужой музыкой)        # полоска обратного отсчёта на этапе вопроса
QUIZ_TIMING = {
    "hook_min": 3.0,
    "question_voice_gap": 0.8,
    "answer_gap": 1.2,
    "cta_gap": 1.0,
}
PROMO_TIMING = {
    "hook_min": 3.0,
    "feature_dur": 2.6,
    "cta_min": 3.0,
}

# --- оформление ---------------------------------------------------------
BG_DARK = (11, 14, 23)
TEXT = (255, 255, 255)
TEXT_DIM = (214, 220, 235)
GREEN = (46, 204, 113)
GREEN_DARK = (23, 128, 74)
GOLD = (255, 214, 74)
PANEL = (255, 255, 255, 26)
PANEL_SOLID = (22, 26, 38)

# --- ffmpeg -------------------------------------------------------------
def ffmpeg_bin() -> str:
    """Системный ffmpeg, если есть; иначе встроенный из imageio-ffmpeg."""
    env = os.environ.get("FFMPEG_BIN")
    if env and Path(env).exists():
        return env
    for cand in ("/usr/bin/ffmpeg", "/usr/local/bin/ffmpeg"):
        if Path(cand).exists():
            return cand
    from shutil import which
    found = which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as exc:  # pragma: no cover
        raise RuntimeError(
            "ffmpeg не найден. Установите его: sudo apt install -y ffmpeg "
            "или pip install imageio-ffmpeg"
        ) from exc


def ffprobe_bin() -> str:
    env = os.environ.get("FFPROBE_BIN")
    if env and Path(env).exists():
        return env
    from shutil import which
    found = which("ffprobe")
    if found:
        return found
    ff = Path(ffmpeg_bin())
    cand = ff.with_name(ff.name.replace("ffmpeg", "ffprobe"))
    return str(cand) if cand.exists() else ""
