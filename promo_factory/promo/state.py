"""Память конвейера: что уже снято, чтобы не было дублей и повторов подряд."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from . import config, content


def empty() -> dict:
    return {"generated": [], "used": {}, "updated": None}


def load() -> dict:
    path = config.STATE_FILE
    if not path.exists():
        return empty()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return empty()
    data.setdefault("generated", [])
    data.setdefault("used", {})
    return data


def save(state: dict) -> None:
    state["updated"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    config.STATE_FILE.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n",
                                 encoding="utf-8")


def key(resource: dict, task_id: str, lang: str) -> str:
    return f"{resource['slug']}:{task_id}:{lang}"


def next_task(resource: dict, cnt: dict, lang: str, state: dict) -> dict | None:
    """Первое задание ресурса, которое ещё не снимали на этом языке."""
    done = set(state.get("generated", []))
    for task in cnt.get("tasks", []):
        if key(resource, task.get("id", "?"), lang) not in done:
            return task
    return None


def has_work(resource: dict, cnt: dict, lang: str, state: dict) -> bool:
    if not resource.get("age"):
        return True                    # промо-ролики про продукты вне возраста не заканчиваются
    return next_task(resource, cnt, lang, state) is not None


def pick_resource(state: dict, lang: str) -> dict:
    """Выбирает следующий ресурс: меньше всего снято, при равенстве — выше приоритет."""
    used = state.get("used", {})
    candidates = []
    for res in content.enabled_resources():
        try:
            cnt = content.load_content(res)
        except content.ContentError:
            continue
        if not has_work(res, cnt, lang, state):
            continue
        candidates.append(res)
    if not candidates:
        raise content.ContentError(
            f"Все задания на языке «{lang}» уже сняты. Добавьте новые задания "
            f"в content/<slug>/app.json или запустите с другим --lang."
        )
    candidates.sort(key=lambda r: (used.get(r["slug"], 0), r.get("priority", 99), r["slug"]))
    return candidates[0]


def record(state: dict, resource: dict, task_id: str, lang: str, out_file: Path) -> None:
    k = key(resource, task_id, lang)
    if k not in state["generated"]:
        state["generated"].append(k)
    state.setdefault("used", {})
    state["used"][resource["slug"]] = state["used"].get(resource["slug"], 0) + 1
    history = state.setdefault("history", {})
    history[k] = {
        "file": str(Path(out_file).relative_to(config.ROOT)) if Path(out_file).is_relative_to(config.ROOT) else str(out_file),
        "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
