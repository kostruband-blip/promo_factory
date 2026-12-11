"""Сценарий ролика: какие кадры, какие тексты, что читает голос."""
from __future__ import annotations

import json
import random
from pathlib import Path

from . import config, content, fonts


def templates(lang: str) -> dict:
    path = config.TEMPLATES_DIR / f"{lang}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data.setdefault("option_letters", "АБВ")
    data.setdefault("label_question", "Вопрос")
    data.setdefault("label_answer", "Правильный ответ")
    data.setdefault("hooks", [])
    data.setdefault("cta", "Ссылка в профиле!")
    data.setdefault("hashtags", [])
    return data


def _own_hook(cnt: dict, lang: str, seed: str) -> str:
    """Хук из контента ресурса; список вариантов выбирается по seed (стабильно для задания)."""
    hooks = (cnt.get("promo") or {}).get("hooks") or {}
    if not isinstance(hooks, dict):
        return ""
    raw = hooks.get(lang)
    if isinstance(raw, list) and raw:
        return fonts.clean_text(random.Random(seed).choice(raw))
    if isinstance(raw, str):
        return fonts.clean_text(raw)
    return ""


def _hook_text(res: dict, cnt: dict, lang: str, tpl: dict, seed: str,
               key: str = "hooks") -> str:
    own = _own_hook(cnt, lang, seed)
    if own:
        return own
    options = tpl.get(key) or tpl.get("hooks") or ["Проверь себя за 5 секунд!"]
    rnd = random.Random(seed)
    text = rnd.choice(options)
    age = res.get("age") or ""
    return fonts.clean_text(text.replace("{age}", str(age)).replace("{title}", res.get("title", {}).get(lang, "")))


def _hook_note(cnt: dict, tpl: dict, lang: str) -> str:
    """Вторая строка хука — короткое пояснение, для кого и что за challenge."""
    own = content.pick_lang((cnt.get("promo") or {}).get("hook_note") or {}, lang)
    if own:
        return fonts.clean_text(own)
    return fonts.clean_text(tpl.get("hook_note") or "")


def _hook_note_voice(cnt: dict, tpl: dict, lang: str, note: str) -> str:
    """Как звучит подпись хука. На экране «Пять секунд на ответ», голосом — короче."""
    own = content.pick_lang((cnt.get("promo") or {}).get("hook_note_voice") or {}, lang)
    if own:
        return fonts.clean_text(own)
    return fonts.clean_text(tpl.get("hook_note_voice") or note)


def _answer_voice(correct: str, explain: str) -> str:
    """Голос ответа. Если вариант уже звучит в объяснении — не повторяем его дважды."""
    correct, explain = fonts.clean_text(correct), fonts.clean_text(explain)
    if not explain:
        return correct
    if correct and correct.rstrip(".!").lower() in explain.lower():
        return explain
    return f"{correct}. {explain}" if correct else explain


def _hook_voice(title: str, note: str) -> str:
    title, note = fonts.clean_text(title), fonts.clean_text(note)
    if not note:
        return title
    # не повторяем одно и то же дважды: «Загадка на пять секунд. Пять секунд.»
    if note.rstrip(".!").lower() in title.lower():
        return title
    return f"{title}. {note}."


def cta_text(res: dict, cnt: dict, tpl: dict, lang: str) -> str:
    own = content.pick_lang((cnt.get("promo") or {}).get("cta"), lang)
    if own:
        return fonts.clean_text(own)
    key = "cta_kids" if res.get("age") else "cta_adult"
    return fonts.clean_text(tpl.get(key) or tpl.get("cta") or "Ссылка в профиле!")


def cta_voice(res: dict, cnt: dict, tpl: dict, lang: str) -> str:
    own = content.pick_lang((cnt.get("promo") or {}).get("cta_voice"), lang)
    if own:
        return fonts.clean_text(own)
    key = "cta_voice_kids" if res.get("age") else "cta_voice_adult"
    return fonts.clean_text(tpl.get(key) or tpl.get("cta_voice") or "")


def build_quiz_plan(res: dict, cnt: dict, task: dict, lang: str) -> list[dict]:
    tpl = templates(lang)
    letters = tpl["option_letters"]
    seed = f"{res['slug']}:{task.get('id')}:{lang}"

    options = []
    for i, opt in enumerate(task.get("options", [])):
        options.append({
            "text": fonts.clean_text(content.pick_lang(opt.get("text"), lang)),
            "correct": bool(opt.get("correct")),
            "letter": letters[i] if i < len(letters) else str(i + 1),
        })

    correct_index = next((i for i, o in enumerate(options) if o["correct"]), 0)
    correct_text = options[correct_index]["text"] if options else ""

    return [
        {
            "kind": "hook",
            "image": content.media_path(task.get("image")) or content.media_path((cnt.get("promo") or {}).get("image")),
            "title": _hook_text(res, cnt, lang, tpl, seed),
            "note": _hook_note(cnt, tpl, lang),
            "voice": _hook_voice(_hook_text(res, cnt, lang, tpl, seed),
                                 _hook_note_voice(cnt, tpl, lang, _hook_note(cnt, tpl, lang))),
        },
        {
            "kind": "question",
            "image": content.media_path(task.get("image")),
            "label": tpl["label_question"],
            "title": fonts.clean_text(content.pick_lang(task.get("question"), lang)),
            "options": options,
            "timer": True,
            "voice": fonts.clean_text(content.pick_lang(task.get("voice_question") or task.get("question"), lang)),
        },
        {
            "kind": "answer",
            "image": content.media_path(task.get("image")),
            "label": tpl["label_answer"],
            "title": "",
            "options": [dict(o, state="correct" if o["correct"] else "muted") for o in options],
            "explain": fonts.clean_text(content.pick_lang(task.get("explain"), lang)),
            "voice": _answer_voice(correct_text, content.pick_lang(task.get("explain"), lang)),
        },
        {
            "kind": "cta",
            "title": cta_text(res, cnt, tpl, lang),
            "voice": cta_voice(res, cnt, tpl, lang),
            "cta": True,
        },
    ]


def build_promo_plan(res: dict, cnt: dict, lang: str) -> list[dict]:
    tpl = templates(lang)
    promo = cnt.get("promo") or {}
    seed = f"{res['slug']}:promo:{lang}"

    features = []
    for feat in promo.get("features", [])[:4]:
        text = fonts.clean_text(content.pick_lang(feat.get("text"), lang))
        if not text:
            continue
        features.append({
            "kind": "feature",
            "image": content.media_path(feat.get("image")) or content.media_path(promo.get("image")),
            "title": text,
            "voice": content.pick_lang(feat.get("voice"), lang) or text,
        })

    if not features:
        raise content.ContentError(
            f"Для промо-ролика ресурса «{res['slug']}» нет блока promo.features — "
            "добавьте 3–4 фишки с картинками."
        )

    scenes = [{
        "kind": "hook",
        "image": content.media_path(promo.get("image")) or content.media_path(features[0].get("image")),
        "title": _hook_text(res, cnt, lang, tpl, seed, key="promo_hooks"),
        "note": _hook_note(cnt, tpl, lang),
        "voice": _hook_voice(_hook_text(res, cnt, lang, tpl, seed, key="promo_hooks"),
                             _hook_note_voice(cnt, tpl, lang, _hook_note(cnt, tpl, lang))),
    }]
    for i, feat in enumerate(features):
        feat["index"] = i
        feat["total"] = len(features)
        scenes.append(feat)
    scenes.append({
        "kind": "cta",
        "title": cta_text(res, cnt, tpl, lang),
        "voice": cta_voice(res, cnt, tpl, lang),
        "cta": True,
    })
    return scenes


# Сколько слов речи влезает в ролик при таймере 5 секунд (замеры на реальных голосах).
WORD_BUDGET = {"ru": 22, "uk": 22, "en": 22}
CTA_SHORT = {"ru": "Ссылка в профиле.", "uk": "Посилання в профілі.", "en": "Link in bio."}


def slim(scenes: list[dict], lang: str) -> tuple[list[dict], list[str]]:
    """Подрезает озвучку до бюджета ДО синтеза, чтобы таймер не пришлось сжимать.

    Порядок: сначала убираем подпись хука из голоса (на экране она остаётся),
    затем сокращаем призыв. Тексты на экране не меняются.
    """
    notes: list[str] = []
    budget = WORD_BUDGET.get(lang, 23)

    def words() -> int:
        return sum(len(s.get("voice", "").split()) for s in scenes)

    if words() <= budget:
        return scenes, notes

    for scene in scenes:
        if scene["kind"] == "hook" and scene.get("note"):
            scene["voice"] = scene.get("title", "")
            notes.append("подпись хука звучит только на экране")
            break
    if words() <= budget:
        return scenes, notes

    for scene in scenes:
        if scene["kind"] == "cta" and len(scene.get("voice", "").split()) > 3:
            scene["voice"] = CTA_SHORT.get(lang, scene["voice"])
            notes.append("призыв озвучен коротко")
            break
    return scenes, notes


def build(res: dict, cnt: dict, template: str, task: dict | None, lang: str) -> list[dict]:
    if template == "quiz_short":
        if task is None:
            raise content.ContentError(
                f"У ресурса «{res['slug']}» нет заданий для викторины — "
                "переключитесь на шаблон app_promo (--template app_promo)."
            )
        return build_quiz_plan(res, cnt, task, lang)
    return build_promo_plan(res, cnt, lang)


def ctx_for(res: dict, lang: str) -> dict:
    tpl = templates(lang)
    return {
        "title": content.pick_lang(res.get("title"), lang),
        "age": res.get("age"),
        "age_line": (tpl.get("age_line") or "{age}").replace("{age}", str(res.get("age") or "")),
        "link": res.get("link") or res.get("site") or "",
        "accent": res.get("accent"),
        "option_letters": tpl["option_letters"],
        "lang": lang,
    }
