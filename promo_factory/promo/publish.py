"""Тексты для соцсетей: заголовок до 70 символов, описание и хештеги."""
from __future__ import annotations

import re

from . import content, fonts

TITLE_LIMIT = 70
CAPTION_LIMIT = 1024          # ограничение Telegram на подпись к видео

EMOJI_BY_KIND = {
    "quiz": "🧩",
    "reader": "📚",
    "missions": "🗺️",
    "trainer": "✏️",
    "promo": "🎬",
    "service": "🎬",
}


def _short(text: str, limit: int) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    cut = text[: limit - 1].rsplit(" ", 1)[0]
    return (cut or text[: limit - 1]).rstrip(" ,.;:—-") + "…"


def _emoji(res: dict, cnt: dict) -> str:
    if res.get("type") == "telegram_bot":
        return "🤖"
    if res.get("type") == "catalog":
        return "🗂️"
    engine = cnt.get("engine") or ("quiz" if cnt.get("tasks") else "promo")
    return EMOJI_BY_KIND.get(engine, "🎬")


def _hashtags(res: dict, tpl: dict, lang: str) -> list[str]:
    key = "hashtags_kids" if res.get("age") else "hashtags_adult"
    tags = list(tpl.get(key) or tpl.get("hashtags") or [])
    for extra in res.get("hashtags_extra") or []:
        if extra not in tags:
            tags.append(extra)
    return tags[:9]


def build(res: dict, cnt: dict, lang: str, task: dict | None, template: str,
          tpl: dict) -> dict:
    """Собирает заголовок, описание, хештеги и готовую подпись для Telegram."""
    title_src = ""
    if task is not None:
        title_src = content.pick_lang(task.get("question"), lang)
    if not title_src:
        title_src = content.pick_lang((cnt.get("promo") or {}).get("hooks"), lang)
    if not title_src:
        title_src = content.pick_lang(res.get("title"), lang)

    emoji = _emoji(res, cnt)
    title = f"{emoji} {_short(title_src, TITLE_LIMIT - 3)}"

    app_title = content.pick_lang(res.get("title"), lang)
    link = res.get("link") or res.get("site") or ""
    tags = _hashtags(res, tpl, lang)
    tag_line = " ".join(tags)

    kids = bool(res.get("age"))
    if task is not None:
        key = "desc_quiz" if kids else "desc_quiz_adult"
        body = tpl[key].format(app=app_title, question=_short(title_src, 90))
    else:
        key = "desc_promo" if kids else "desc_promo_adult"
        body = tpl[key].format(app=app_title)

    if link:
        body += "\n" + tpl["desc_link"].format(link=link.replace("https://", ""))

    description = f"{body}\n\n{tag_line}"
    mark = f"[{lang} | {res['slug']} | {(task or {}).get('id', 'promo')}]"

    caption = f"{title}\n\n{description}"
    if len(caption) + len(mark) + 2 > CAPTION_LIMIT:
        caption = f"{title}\n\n{_short(description, CAPTION_LIMIT - len(title) - len(mark) - 8)}"
    caption = f"{caption}\n\n{mark}"

    return {
        "title": title,
        "description": description,
        "hashtags": tags,
        "mark": mark,
        "caption": caption,
    }


def write_txt(info: dict, path) -> str:
    """Рядом с видео кладём .txt — чтобы можно было скопировать вручную."""
    text = (
        f"ЗАГОЛОВОК ({len(info['title'])} символов):\n{info['title']}\n\n"
        f"ОПИСАНИЕ:\n{info['description']}\n\n"
        f"МЕТКА: {info['mark']}\n"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return str(path)
