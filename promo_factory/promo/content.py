"""Чтение реестра ресурсов и контента приложений."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from . import config


class ContentError(RuntimeError):
    """Понятная ошибка в данных: чего не хватает и где искать."""


def _read_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ContentError(f"Не найден файл {path}") from None
    except json.JSONDecodeError as exc:
        raise ContentError(f"Файл {path} сломан: {exc}") from None


def resources() -> list[dict]:
    data = _read_json(config.RESOURCES_FILE)
    return data.get("resources", [])


def enabled_resources() -> list[dict]:
    return [r for r in resources() if r.get("enabled")]


def get_resource(slug: str) -> dict:
    for res in resources():
        if res["slug"] == slug:
            return res
    names = ", ".join(r["slug"] for r in resources())
    raise ContentError(f"Ресурс «{slug}» не найден в resources.json. Есть: {names}")


def pick_lang(value: Any, lang: str) -> str:
    """Достаёт строку нужного языка из {ru,uk,en}-словаря."""
    if isinstance(value, str):
        return value
    if not isinstance(value, dict):
        return ""
    text = value.get(lang) or value.get(config.DEFAULT_LANG) or ""
    return str(text).strip()


def media_path(rel: str | None) -> Path | None:
    if not rel:
        return None
    path = Path(rel)
    if not path.is_absolute():
        path = config.ROOT / path
    return path if path.exists() else None


def content_path(res: dict) -> Path:
    """Ищет app.json ресурса: сначала apps/<slug>/, затем content/<slug>/."""
    rel = res.get("content")
    if rel:
        path = config.ROOT / rel
        if path.exists():
            return path
    for root in config.APPS_ROOTS:
        for name in ("app.json", "content.json"):
            cand = root / res["slug"] / name
            if cand.exists():
                return cand
    expected = config.ROOT / (rel or f"content/{res['slug']}/app.json")
    raise ContentError(
        f"Для ресурса «{res['slug']}» нет файла контента.\n"
        f"Ожидался: {expected}\n"
        "или apps/<slug>/app.json в корне репозитория."
    )


def load_content(res: dict) -> dict:
    data = _read_json(content_path(res))
    data.setdefault("slug", res["slug"])
    data.setdefault("tasks", [])
    data.setdefault("promo", {})
    return data


def check_langs(content: dict, lang: str) -> list[str]:
    """Проверяет, что у заданий и вариантов есть все три языка. Возвращает замечания."""
    problems: list[str] = []
    for task in content.get("tasks", []):
        tid = task.get("id", "?")
        if not pick_lang(task.get("question"), lang):
            problems.append(f"задание {tid}: нет вопроса на «{lang}»")
        if not pick_lang(task.get("explain"), lang):
            problems.append(f"задание {tid}: нет объяснения на «{lang}»")
        opts = task.get("options") or []
        if len(opts) < 2:
            problems.append(f"задание {tid}: меньше двух вариантов ответа")
        if opts and not any(o.get("correct") for o in opts):
            problems.append(f"задание {tid}: не отмечен правильный вариант")
    return problems


def task_by_id(content: dict, task_id: str) -> dict:
    for task in content.get("tasks", []):
        if task.get("id") == task_id:
            return task
    ids = ", ".join(t.get("id", "?") for t in content.get("tasks", []))
    raise ContentError(f"Задание «{task_id}» не найдено. Есть: {ids}")
