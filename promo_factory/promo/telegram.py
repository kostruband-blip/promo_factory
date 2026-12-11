"""Отправка ролика в Telegram-канал черновиков через Bot API."""
from __future__ import annotations

import html
import os
import time
from pathlib import Path

VIDEO_LIMIT_MB = 50


class TelegramError(RuntimeError):
    """Ошибка отправки с понятным объяснением, что делать."""


def credentials() -> tuple[str, str]:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat:
        raise TelegramError(
            "Не заданы TELEGRAM_BOT_TOKEN и TELEGRAM_CHAT_ID.\n"
            "В GitHub: Settings → Secrets and variables → Actions → New repository secret.\n"
            "Локально: файл promo_factory/.env (он не попадает в git).\n"
            "Либо запустите с флагом --no-telegram, чтобы просто получить файл."
        )
    return token, chat


def send_video(path: Path, caption: str, token: str | None = None,
               chat_id: str | None = None, timeout: int = 300) -> dict:
    import requests

    if token is None or chat_id is None:
        token, chat_id = credentials()

    path = Path(path)
    size_mb = path.stat().st_size / 1024 / 1024
    if size_mb > VIDEO_LIMIT_MB:
        raise TelegramError(
            f"Файл {size_mb:.1f} МБ — больше лимита Telegram ({VIDEO_LIMIT_MB} МБ). "
            "Сократите длительность или сожмите битрейт."
        )

    url = f"https://api.telegram.org/bot{token}/sendVideo"
    # Экранируем разметку: «&», «<», «>» в текстах иначе ломают HTML-подпись.
    safe_caption = html.escape(caption[:1024], quote=False)
    data = {
        "chat_id": chat_id,
        "caption": safe_caption,
        "parse_mode": "HTML",
        "supports_streaming": "true",
    }

    last_error: Exception | None = None
    response = None
    for attempt in (1, 2):
        try:
            with path.open("rb") as handle:
                response = requests.post(
                    url, data=data,
                    files={"video": (path.name, handle, "video/mp4")},
                    timeout=timeout,
                )
            break
        except requests.RequestException as exc:
            last_error = exc
            if attempt == 1:
                time.sleep(5)
    if response is None:
        raise TelegramError(
            f"Не удалось связаться с Telegram после 2 попыток: {last_error}\n"
            "Проверьте интернет на машине, где идёт сборка."
        )

    try:
        payload = response.json()
    except ValueError:
        payload = {}

    # Если Telegram не принял HTML-подпись — повторяем обычным текстом.
    if response.status_code == 400 and "parse" in str(payload.get("description", "")).lower():
        data.pop("parse_mode", None)
        data["caption"] = caption[:1024]
        with path.open("rb") as handle:
            response = requests.post(
                url, data=data,
                files={"video": (path.name, handle, "video/mp4")},
                timeout=timeout,
            )
        try:
            payload = response.json()
        except ValueError:
            payload = {}

    if response.status_code != 200 or not payload.get("ok"):
        description = payload.get("description", response.text[:300])
        hints = {
            "chat not found": "Проверьте TELEGRAM_CHAT_ID: бот должен быть добавлен в канал.",
            "Unauthorized": "Токен неверный: возьмите его у @BotFather.",
            "Forbidden": "Бот не админ канала или канал закрытый.",
            "wrong file identifier": "Повторите отправку — файл не приняли.",
        }
        hint = next((v for k, v in hints.items() if k.lower() in description.lower()), "")
        raise TelegramError(
            f"Telegram ответил {response.status_code}: {description}"
            + (f"\nПодсказка: {hint}" if hint else "")
        )

    result = payload.get("result", {})
    return {
        "message_id": result.get("message_id"),
        "chat": (result.get("chat") or {}).get("title") or chat_id,
        "size_mb": round(size_mb, 1),
    }


def send_text(text: str, token: str | None = None, chat_id: str | None = None) -> dict:
    """Служебное сообщение (например, при ошибке сборки)."""
    import requests

    if token is None or chat_id is None:
        token, chat_id = credentials()
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    response = requests.post(url, data={"chat_id": chat_id, "text": text[:4000]}, timeout=60)
    return response.json()
