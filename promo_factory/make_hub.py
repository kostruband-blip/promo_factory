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
FILES = {"kids": "kids.html", "tools": "tools.html", "wedding": "wedding.html"}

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
        "back": "← Все направления",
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
        "back": "← Усі напрямки",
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
        "back": "← All sections",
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


# Главная — развилка на две половины: детское направление и инструменты для авторов.
SPLIT = {
    "ru": {
        "kicker": {"kids": "Для родителей", "tools": "Для авторов"},
        "title": {"kids": "Игры и сказки для детей",
                  "tools": "Инструменты для YouTube и Shorts"},
        "lead": {"kids": "Квесты, сказки на ночь и истории с заданиями. "
                         "Открываются в браузере — ставить ничего не нужно.",
                 "tools": "Публикация видео, нарезка Shorts, поиск свободной ниши "
                          "и каталоги для тех, кто делает контент."},
        "bullets": {
            "kids": ["Возраст от 2 до 12 лет", "Без установки и регистрации",
                     "Работает на телефоне"],
            "tools": ["Выкладка на YouTube и в Telegram", "Shorts из длинного видео",
                      "Поиск ниши и каталоги авторов"],
        },
        "cta": {"kids": "Смотреть игры", "tools": "Смотреть инструменты"},
        "count": "проектов",
        "weddings": "Свадебные проекты",
        "lang_name": "Русский",
    },
    "uk": {
        "kicker": {"kids": "Для батьків", "tools": "Для авторів"},
        "title": {"kids": "Ігри та казки для дітей",
                  "tools": "Інструменти для YouTube і Shorts"},
        "lead": {"kids": "Квести, казки на ніч та історії із завданнями. "
                         "Відкриваються у браузері — ставити нічого не потрібно.",
                 "tools": "Публікація відео, нарізка Shorts, пошук вільної ніші "
                          "й каталоги для тих, хто робить контент."},
        "bullets": {
            "kids": ["Вік від 2 до 12 років", "Без встановлення та реєстрації",
                     "Працює на телефоні"],
            "tools": ["Викладка на YouTube і в Telegram", "Shorts з довгого відео",
                      "Пошук ніші та каталоги авторів"],
        },
        "cta": {"kids": "Дивитися ігри", "tools": "Дивитися інструменти"},
        "count": "проєктів",
        "weddings": "Весільні проєкти",
        "lang_name": "Українська",
    },
    "en": {
        "kicker": {"kids": "For parents", "tools": "For creators"},
        "title": {"kids": "Games and tales for kids",
                  "tools": "Tools for YouTube and Shorts"},
        "lead": {"kids": "Quests, bedtime tales and stories with tasks. "
                         "They open in a browser — nothing to install.",
                 "tools": "Publishing, cutting Shorts, finding an open niche "
                          "and catalogues for people who make content."},
        "bullets": {
            "kids": ["Ages 2 to 12", "No install, no sign-up", "Works on a phone"],
            "tools": ["Publishing to YouTube and Telegram", "Shorts from long video",
                      "Niche research and creator catalogues"],
        },
        "cta": {"kids": "Browse games", "tools": "Browse tools"},
        "count": "projects",
        "weddings": "Wedding projects",
        "lang_name": "English",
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
.back { font-size: 13.5px; color: #8f95bb; text-decoration: none; padding: 8px 0; }
.back:hover { color: #eef0ff; }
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


SPLIT_CSS = """
body.home { overflow-x: hidden; }
.split { display: grid; grid-template-columns: 1fr 1fr; min-height: 100vh; }
.side {
  position: relative; display: flex; align-items: center; text-decoration: none;
  color: inherit; padding: clamp(28px, 5vw, 76px); transition: filter .18s ease;
  --accent: #8b78d8;
}
.side.kids { background: radial-gradient(130% 95% at 12% 0%, #2b2352 0%, #12121f 62%); }
.side.tools { background: radial-gradient(130% 95% at 88% 0%, #3c1b1c 0%, #12121f 62%);
              border-left: 1px solid #2a2d4a; --accent: #ff6b4a; }
.side:hover { filter: brightness(1.12); }
.side-inner { max-width: 30em; display: flex; flex-direction: column; gap: 18px; }
.kicker { font-size: 12.5px; letter-spacing: .16em; text-transform: uppercase;
          color: #959bbf; font-weight: 800; }
.side h2 { font-size: clamp(26px, 3.4vw, 46px); margin: 0; line-height: 1.08;
           letter-spacing: -0.02em; }
.side .side-lead { margin: 0; color: #a8adcf; font-size: clamp(15px, 1.35vw, 17px);
                   line-height: 1.5; }
.bullets { list-style: none; margin: 0; padding: 0; display: flex;
           flex-direction: column; gap: 9px; }
.bullets li { position: relative; padding-left: 22px; color: #cfd3f5; font-size: 15px; }
.bullets li::before { content: ""; position: absolute; left: 0; top: 7px; width: 9px;
                      height: 9px; border-radius: 50%; background: var(--accent); }
.chips { display: flex; flex-wrap: wrap; gap: 8px; }
.chips span { font-size: 13px; padding: 5px 10px; border-radius: 999px;
              border: 1px solid #33375c; color: #b9bde2; background: #171930; }
.split-cta { margin-top: 4px; font-weight: 800; font-size: 16px; color: #0c0d18;
             background: var(--accent); padding: 12px 20px; border-radius: 14px;
             width: fit-content; }
.home-top { position: fixed; top: 14px; right: 16px; z-index: 5;
            display: flex; gap: 8px; }
.home-top a { font-size: 13px; padding: 6px 11px; border-radius: 999px;
              text-decoration: none; color: #9aa0c4; border: 1px solid #2a2d4a;
              background: #12121f; }
.home-top a.on { color: #0c0d18; background: #eef0ff; border-color: #eef0ff; }
.home-foot { position: fixed; bottom: 14px; left: 50%; transform: translateX(-50%);
             font-size: 13px; z-index: 5; }
.home-foot a { color: #7f85ab; }
@media (max-width: 900px) {
  .split { grid-template-columns: 1fr; }
  .side { min-height: 50vh; padding: 58px 20px 34px; }
  .side.tools { border-left: 0; border-top: 1px solid #2a2d4a; }
  .home-foot { position: static; transform: none; text-align: center; padding: 18px; }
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


def home_path(lang: str) -> str:
    base = "" if lang == "ru" else f"{lang}/"
    return base + "index.html"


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
    <a class="back" href="{rel(self_path, home_path(lang))}">{ui["back"]}</a>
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


def short_names(items: list[dict], lang: str) -> list[str]:
    """Короткие названия для плашек: «YouTube Scheduler — комбайн» → «YouTube Scheduler»."""
    out = []
    for res in items:
        title = pick(res.get("title"), lang)
        out.append(title.split(" — ")[0].strip())
    return out


def render_home(lang: str, groups: dict[str, list[dict]], now: str) -> str:
    """Главная: экран, разделённый пополам. Клик по половине — вход в направление."""
    ui, sp = UI[lang], SPLIT[lang]
    self_path = home_path(lang)

    def side(group: str) -> str:
        items = groups[group]
        bullets = "".join(f"<li>{escape(b)}</li>" for b in sp["bullets"][group])
        chips = "".join(f"<span>{escape(n)}</span>" for n in short_names(items, lang))
        return (
            f'<a class="side {group}" href="{rel(self_path, page_path(lang, group))}" '
            f'aria-label="{escape(sp["title"][group])}">'
            '<div class="side-inner">'
            f'<div class="kicker">{escape(sp["kicker"][group])}</div>'
            f'<h2>{escape(sp["title"][group])}</h2>'
            f'<p class="side-lead">{escape(sp["lead"][group])}</p>'
            f'<ul class="bullets">{bullets}</ul>'
            f'<div class="chips">{chips}'
            f'<span>{len(items)} {escape(sp["count"])}</span></div>'
            f'<div class="split-cta">{escape(sp["cta"][group])} →</div>'
            "</div></a>"
        )

    langs = ""
    for code in LANGS:
        on = ' class="on"' if code == lang else ""
        langs += (f'<a href="{rel(self_path, home_path(code))}"{on} '
                  f'hreflang="{code}">{code.upper()}</a>')

    return f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(sp["title"]["kids"])} · {escape(sp["title"]["tools"])}</title>
<meta name="description" content="{escape(sp["lead"]["kids"])} {escape(sp["lead"]["tools"])}">
<meta property="og:type" content="website">
<meta property="og:title" content="{escape(sp["title"]["kids"])} / {escape(sp["title"]["tools"])}">
<meta property="og:description" content="{escape(sp["lead"]["kids"])}">
<meta name="theme-color" content="#0c0d18">
<style>{CSS}{SPLIT_CSS}</style>
</head>
<body class="home">
<div class="home-top">{langs}</div>
<div class="split">{side("kids")}{side("tools")}</div>
<div class="home-foot">
  <a href="{rel(self_path, page_path(lang, "wedding"))}">{escape(sp["weddings"])} →</a>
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
        path = out / home_path(lang)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render_home(lang, groups, now), encoding="utf-8")
        total += 1
        print(f"  {path}: главная-развилка")
        for group in GROUPS:
            path = out / page_path(lang, group)
            path.write_text(render_page(lang, group, groups, now), encoding="utf-8")
            total += 1
            print(f"  {path}: {len(groups[group])} карточек")

    live = sum(1 for r in items if r.get("link") and not is_soon(r))
    print(f"Готово: {total} файлов, {live} живых ссылок, "
          f"{len(items) - live} помечены «скоро»")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
