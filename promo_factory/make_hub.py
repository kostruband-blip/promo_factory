"""Собирает сайт-витрину из resources.json: главная (детям) + авторам + свадьбы.

В TikTok ссылка только одна — в профиле. Поэтому главная страница сразу показывает
то, за чем приходят с детских роликов, а «Авторам» и «Свадьбы» переключаются сверху.

Запуск:
    python3 promo_factory/make_hub.py             # собрать в promo_factory/hub
    python3 promo_factory/make_hub.py --out hub   # другая папка
"""
from __future__ import annotations

import argparse
import json
import posixpath
from datetime import datetime, timezone
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESOURCES = ROOT / "resources.json"

LANGS = ("ru", "uk", "en")

# Разделы сайта и имена файлов внутри языковой папки.
GROUPS = ("kids", "tools", "wedding")
FILES = {"kids": "index.html", "tools": "tools.html", "wedding": "wedding.html"}

KIDS_SLUGS = {
    "wonderpath", "little-quest-hero", "lunnye-skazki",
    "sonny-shepot", "talenook", "kiddolearn-online",
}
WEDDING_SLUGS = {"wedwonders"}
# Порядок внутри детского раздела: сначала готовые игры, потом каталоги.
KIDS_ORDER = [
    "wonderpath", "little-quest-hero", "lunnye-skazki", "sonny-shepot",
    "talenook", "kiddolearn-online",
]

UI = {
    "ru": {
        "tabs": {"kids": "Детям", "tools": "Авторам", "wedding": "Свадьбы"},
        "lang_name": "Русский",
        "pages": {
            "kids": {
                "title": "Игры и сказки для детей",
                "lead": "Открываются в браузере, ставить ничего не нужно. "
                        "Возраст указан на карточке.",
            },
            "tools": {
                "title": "Инструменты для авторов",
                "lead": "Публикация на YouTube и в Shorts, поиск свободной ниши, "
                        "каталоги авторов и контента.",
            },
            "wedding": {
                "title": "Свадебные проекты",
                "lead": "Каталог площадок и подрядчиков для подготовки к свадьбе.",
            },
        },
        "open": "Открыть",
        "soon": "Скоро",
        "ask": "По запросу",
        "age": "лет",
        "updated": "Обновлено",
        "footer": "Все проекты в одном месте.",
        "cross": {
            "kids": "Ищете инструменты для авторов?",
            "tools": "Ищете игры для детей?",
            "wedding": "Ищете игры для детей?",
        },
        "cross_target": {"kids": "tools", "tools": "kids", "wedding": "kids"},
    },
    "uk": {
        "tabs": {"kids": "Дітям", "tools": "Авторам", "wedding": "Весілля"},
        "lang_name": "Українська",
        "pages": {
            "kids": {
                "title": "Ігри та казки для дітей",
                "lead": "Відкриваються у браузері, ставити нічого не потрібно. "
                        "Вік вказано на картці.",
            },
            "tools": {
                "title": "Інструменти для авторів",
                "lead": "Публікація на YouTube і в Shorts, пошук вільної ніші, "
                        "каталоги авторів і контенту.",
            },
            "wedding": {
                "title": "Весільні проєкти",
                "lead": "Каталог майданчиків і підрядників для підготовки до весілля.",
            },
        },
        "open": "Відкрити",
        "soon": "Скоро",
        "ask": "За запитом",
        "age": "років",
        "updated": "Оновлено",
        "footer": "Усі проєкти в одному місці.",
        "cross": {
            "kids": "Шукаєте інструменти для авторів?",
            "tools": "Шукаєте ігри для дітей?",
            "wedding": "Шукаєте ігри для дітей?",
        },
        "cross_target": {"kids": "tools", "tools": "kids", "wedding": "kids"},
    },
    "en": {
        "tabs": {"kids": "Kids", "tools": "Creators", "wedding": "Weddings"},
        "lang_name": "English",
        "pages": {
            "kids": {
                "title": "Games and tales for kids",
                "lead": "They open in a browser, nothing to install. "
                        "The age is shown on every card.",
            },
            "tools": {
                "title": "Tools for creators",
                "lead": "Publishing to YouTube and Shorts, finding an open niche, "
                        "directories of creators and content.",
            },
            "wedding": {
                "title": "Wedding projects",
                "lead": "A catalogue of venues and vendors for wedding planning.",
            },
        },
        "open": "Open",
        "soon": "Soon",
        "ask": "On request",
        "age": "ages",
        "updated": "Updated",
        "footer": "Every project in one place.",
        "cross": {
            "kids": "Looking for creator tools?",
            "tools": "Looking for games for kids?",
            "wedding": "Looking for games for kids?",
        },
        "cross_target": {"kids": "tools", "tools": "kids", "wedding": "kids"},
    },
}

CSS = """
:root { color-scheme: dark; }
* { box-sizing: border-box; }
body {
  margin: 0;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Nunito, Roboto, Arial, sans-serif;
  background: #0c0d18; color: #eef0ff;
  -webkit-font-smoothing: antialiased;
}
.wrap { max-width: 980px; margin: 0 auto; padding: 20px 18px 64px; }
.top {
  display: flex; flex-wrap: wrap; gap: 10px 16px;
  align-items: center; justify-content: space-between; margin-bottom: 26px;
}
.tabs { display: flex; gap: 6px; background: #14162a; padding: 5px; border-radius: 999px;
        border: 1px solid #23264a; }
.tabs a {
  font-size: 14.5px; font-weight: 700; padding: 8px 15px; border-radius: 999px;
  color: #a8adcf; text-decoration: none; white-space: nowrap;
}
.tabs a.on { background: #eef0ff; color: #14162a; }
.langs { display: flex; gap: 8px; }
.langs a {
  font-size: 13.5px; padding: 6px 11px; border-radius: 999px; text-decoration: none;
  color: #9aa0c4; border: 1px solid #2a2d4a;
}
.langs a.on { color: #eef0ff; border-color: #4b5080; }
h1 { font-size: clamp(24px, 5vw, 36px); line-height: 1.15; margin: 0 0 10px;
     letter-spacing: -0.02em; }
.lead { color: #a8adcf; font-size: clamp(15px, 2.3vw, 17px); margin: 0 0 24px;
        max-width: 44em; }
.grid { display: grid; gap: 14px; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); }
.card {
  position: relative; background: #14162a; border: 1px solid #23264a;
  border-radius: 18px; padding: 20px 20px 18px 22px; overflow: hidden;
  display: flex; flex-direction: column; gap: 10px; min-height: 176px;
}
.card::before {
  content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 5px;
  background: var(--accent, #6b7cff);
}
.card h3 { margin: 0; font-size: 19px; line-height: 1.25; }
.card p { margin: 0; color: #a8adcf; font-size: 15px; line-height: 1.45; }
.meta { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
.badge {
  font-size: 12.5px; font-weight: 700; padding: 4px 10px; border-radius: 999px;
  background: color-mix(in srgb, var(--accent, #6b7cff) 22%, transparent);
  color: color-mix(in srgb, var(--accent, #6b7cff) 55%, #ffffff);
  border: 1px solid color-mix(in srgb, var(--accent, #6b7cff) 40%, transparent);
}
.badge.soon { background: #23264a; color: #b9bde2; border-color: #33375c; }
.go {
  margin-top: auto; display: inline-flex; align-items: center; gap: 8px;
  font-weight: 800; font-size: 15px; text-decoration: none;
  color: #0c0d18; background: var(--accent, #6b7cff);
  padding: 10px 16px; border-radius: 12px; width: fit-content;
}
.go:hover { filter: brightness(1.08); }
.na { margin-top: auto; font-size: 14px; color: #7f85ab; }
.cross { margin-top: 30px; font-size: 15px; }
.cross a { color: #cfd3f5; }
footer { margin-top: 44px; padding-top: 18px; border-top: 1px solid #23264a;
         color: #757aa0; font-size: 13.5px; }
@media (max-width: 420px) {
  .card { padding: 17px 16px 16px 19px; }
  .tabs a { padding: 8px 12px; font-size: 13.5px; }
}
"""


def load_resources(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    items = data["resources"] if isinstance(data, dict) else data
    return [r for r in items if r.get("enabled", True)]


def pick(value, lang: str) -> str:
    if isinstance(value, dict):
        return str(value.get(lang) or value.get("ru") or "")
    return str(value or "")


def is_soon(res: dict) -> bool:
    return res.get("status") in {"draft", "awaiting_access"} or not res.get("link")


def split_groups(items: list[dict]) -> dict[str, list[dict]]:
    groups: dict[str, list[dict]] = {"kids": [], "tools": [], "wedding": [], "other": []}
    for res in items:
        slug = res.get("slug")
        if slug in WEDDING_SLUGS:
            groups["wedding"].append(res)
        elif slug in KIDS_SLUGS:
            groups["kids"].append(res)
        elif res.get("age") and res.get("type") == "app":
            groups["kids"].append(res)
        else:
            groups["tools"].append(res)

    def kids_key(res: dict) -> tuple[int, int]:
        slug = res.get("slug")
        order = KIDS_ORDER.index(slug) if slug in KIDS_ORDER else len(KIDS_ORDER)
        return (order, res.get("priority") or 99)

    groups["kids"].sort(key=kids_key)
    groups["tools"].sort(key=lambda r: r.get("priority") or 99)
    groups["wedding"].sort(key=lambda r: r.get("priority") or 99)
    return groups


def card_html(res: dict, lang: str, ui: dict) -> str:
    accent = res.get("accent") or "#6b7cff"
    title = escape(pick(res.get("title"), lang))
    audience = pick(res.get("audience"), lang)
    features = [pick(f, lang) for f in (res.get("features") or [])]
    text = escape(audience or (features[0] if features else ""))
    badges = []
    if res.get("age"):
        badges.append(f'<span class="badge">{escape(str(res["age"]))} {ui["age"]}</span>')
    if is_soon(res):
        badges.append(f'<span class="badge soon">{ui["soon"]}</span>')
    meta = f'<div class="meta">{"".join(badges)}</div>' if badges else ""

    link = res.get("link") or ""
    if link and not is_soon(res):
        action = (f'<a class="go" href="{escape(link)}" target="_blank" '
                  f'rel="noopener">{ui["open"]} →</a>')
    elif res.get("status") == "awaiting_access":
        action = f'<div class="na">{ui["ask"]}</div>'
    else:
        action = f'<div class="na">{ui["soon"]}</div>'

    return (f'<article class="card" style="--accent:{escape(accent)}">'
            f"<h3>{title}</h3><p>{text}</p>{meta}{action}</article>")


def rel(from_path: str, to_path: str) -> str:
    return posixpath.relpath(to_path, posixpath.dirname(from_path) or ".")


def page_path(lang: str, group: str) -> str:
    """Путь файла относительно корня сайта."""
    base = "" if lang == "ru" else f"{lang}/"
    return base + FILES[group]


def render_page(lang: str, group: str, groups: dict[str, list[dict]], now: str) -> str:
    ui = UI[lang]
    page = ui["pages"][group]
    self_path = page_path(lang, group)

    tabs = ""
    for g in GROUPS:
        on = ' class="on"' if g == group else ""
        tabs += (f'<a href="{rel(self_path, page_path(lang, g))}"{on}>'
                 f'{ui["tabs"][g]}</a>')
    langs = ""
    for code in LANGS:
        on = ' class="on"' if code == lang else ""
        langs += (f'<a href="{rel(self_path, page_path(code, group))}"{on} '
                  f'hreflang="{code}">{code.upper()}</a>')

    cards = "".join(card_html(r, lang, ui) for r in groups[group])
    target = ui["cross_target"][group]
    cross = (f'<p class="cross">{ui["cross"][group]} '
             f'<a href="{rel(self_path, page_path(lang, target))}">'
             f'{ui["tabs"][target]} →</a></p>')

    return f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(page["title"])}</title>
<meta name="description" content="{escape(page["lead"])}">
<meta property="og:type" content="website">
<meta property="og:title" content="{escape(page["title"])}">
<meta property="og:description" content="{escape(page["lead"])}">
<meta name="theme-color" content="#0c0d18">
<style>{CSS}</style>
</head>
<body>
<div class="wrap">
  <nav class="top">
    <div class="tabs">{tabs}</div>
    <div class="langs">{langs}</div>
  </nav>
  <header>
    <h1>{escape(page["title"])}</h1>
    <p class="lead">{escape(page["lead"])}</p>
  </header>
  <div class="grid">{cards}</div>
  {cross}
  <footer>{escape(ui["footer"])} · {escape(ui["updated"])} {escape(now)}</footer>
</div>
</body>
</html>
"""


def main() -> int:
    parser = argparse.ArgumentParser(description="Собрать сайт-витрину продуктов")
    parser.add_argument("--out", default="promo_factory/hub", help="куда положить файлы")
    parser.add_argument("--resources", default=str(RESOURCES))
    args = parser.parse_args()

    items = load_resources(Path(args.resources))
    groups = split_groups(items)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).strftime("%d.%m.%Y")

    total = 0
    for lang in LANGS:
        for group in GROUPS:
            path = out / page_path(lang, group)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(render_page(lang, group, groups, now), encoding="utf-8")
            total += 1
            print(f"  {path}: {len(groups[group])} карточек")

    live = sum(1 for r in items if r.get("link") and not is_soon(r))
    print(f"Готово: {total} файлов, {live} живых ссылок, "
          f"{len(items) - live} помечены «скоро»")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
