# Контент-завод: вертикальные видео 9:16 — план (Шаг 1)

Дата: 10.12.2026. Ветка: `arena/a77f5fe9-promo-factory`. Статус: план, код ещё не писан.

## 1. Что реально есть в репозиториях (проверено командами)

| Что искали | Результат | Чем проверено |
|---|---|---|
| `apps/<slug>/app.json` | **нет ни одного** | `gh api .../git/trees/main` → `app.json` = 0 |
| папки `apps/`, `appkit/` | **нет** | фильтр по `^(apps|appkit)/` → 0 путей |
| `site.json` | есть 4: `web/`, `lullaby/`, `questkids/`, `wonderpath/` | `find . -name site.json` |
| шрифты .ttf/.woff2/.otf | **нет** | фильтр по расширениям → 0 |
| SVG | 7 файлов, все — иконки/логотипы (`web/favicon.svg`, `*/icon.svg`, 3 значка действий wonderpath) | `find . -name "*.svg"` |
| иллюстрации | JPG/PNG: `web/images` 25 шт, `wonderpath/public/images/scenes` 9 шт, `wonderpath/public/images/actions` 12 SVG, `lullaby/public/series` 5 шт, `questkids/public` 3 шт | `ls` + `du` |
| музыка | нет | — |
| сам репозиторий `promo_factory` | пустой: только `README.md` (16 байт) | `git ls-files` |

Вывод: задание написано «на будущее» — фабрика детских приложений (`appkit/`, `apps/<slug>/app.json`) в Skazki ещё не создана, там сейчас 4 живых проекта на своих данных. Значит модуль надо строить так, чтобы он **сегодня** работал на реальном контенте Skazki и **завтра** без правок подхватил `apps/<slug>/app.json`.

### 1.1. Что доступно в остальных репозиториях владельца (прочитано 10.12)

Доступ есть ко всем 6 репозиториям `kostruband-blip`. Промо-ресурсы нашлись такие:

| Ресурс | Тип | Публичная ссылка | Где лежит |
|---|---|---|---|
| **YouTube Scheduler — комбайн (главный продукт)** | сервис: Диск → YouTube → Shorts → посты в TikTok/Facebook/Telegram | ссылка уточняется | youtube-scheduler (**закрыт для агента, 403**) |
| Тропа Чудес / WonderPath | приложение, 4–9 лет | https://wonderpath-quest.vercel.app | Skazki/`wonderpath` |
| Маленький Герой | приложение, 5–9 лет | https://little-quest-hero.vercel.app | Skazki/`questkids` |
| Лунные сказки | приложение, 3–7 лет | https://lunnye-skazki.vercel.app | Skazki/`web` |
| Сонный Шёпот | приложение, 2–7 лет | https://sonny-shepot.vercel.app | Skazki/`lullaby` |
| KoShorts (веб-приложение → Telegram-бот) | продукт для авторов | https://koshorts.vercel.app + https://t.me/remtex_shorts_ai_bot | koshorts |
| NicheRadar + Thumbnail Lab + Repurposer | сайт-инструменты для авторов | https://creator-studio-ai-psi.vercel.app | creator-studio-ai |
| CreatorDirectory | каталог | https://creator-directory-chi.vercel.app | creator-directory |
| ContentFactory Hub | каталог | https://contentfactoryhub.vercel.app | creator-directory/`contentfactory-hub` |
| TaleNook | каталог, детский | https://talenook.vercel.app | creator-directory/`kids-directory` |
| KiddoLearn Online | каталог, детский | https://kiddolearn-online.vercel.app | creator-directory/`kids-online-classes` |
| WedWonders | каталог, свадебный | https://wedwonders.vercel.app | creator-directory/`wedding-directory` |

Все 12 внесены в `promo_factory/resources.json`. Включены 7: комбайн YouTube Scheduler (стоит первым), WonderPath, Маленький Герой, Лунные сказки, Сонный Шёпот, KoShorts, NicheRadar. Пять каталогов выключены — включаются флагом `"enabled": true`.

Порядок очереди по умолчанию: главный продукт → детские приложения → KoShorts и NicheRadar → каталоги.

**Правило про «AI/ИИ»:** в детских материалах (сказки, задания, подписи к детским роликам) слова «ИИ» и «AI» не используем вообще. Для инструментов для взрослых авторов (NicheRadar, комбайн) название пишем как есть, без приставки «на базе ИИ».

Никаких `.ru`/`.by` ни в одном ресурсе нет — все адреса `*.vercel.app`, `t.me` и `github.com`.

## 2. Три источника контента (важная часть архитектуры)

Продвигаем **не только Skazki**: все ресурсы владельца, включая Telegram-бота (основной комбайн), который живёт в другом репозитории. Поэтому конвейер строится вокруг **реестра ресурсов**, а не вокруг одной папки.

1. **Реестр** — `promo_factory/resources.json`: карточка на каждый ресурс (приложение, бот, каталог). Добавить новый ресурс = добавить карточку + папку с картинками, код не трогаем.
2. **Контракт контента** — `app.json` на ресурс (задания, вопросы, ответы, объяснения на ru/uk/en). Источники:
   - `apps/<slug>/app.json` — когда заработает фабрика детских приложений (как в задании);
   - `promo_factory/content/<slug>/app.json` — стартовый набор из реальных текстов Skazki (wonderpath, questkids, «Лунные сказки») и карточки других ваших ресурсов, которые вы пришлёте.
3. **Медиа** — `promo_factory/media/<slug>/`: картинки, скриншоты бота, логотип.

Парсер один и тот же, отличается только корень поиска (`--content-root`). Карточка реестра задаёт тип ресурса и шаблон по умолчанию:

| Тип ресурса | Шаблон | CTA в последнем кадре |
|---|---|---|
| `app` (сайт-приложение) | `quiz_short` / `app_promo` | адрес сайта + QR |
| `telegram_bot` (комбайн) | `app_promo` (3–4 экрана возможностей) | `t.me/…` + QR, «Открыть бота» |
| `catalog` (каталоги, KiddoLearn и др.) | `app_promo` | адрес сайта + QR |

Карточка реестра (без секретов, только публичные данные):

```json
{
  "slug": "kombine",
  "type": "telegram_bot",
  "repo": "kostruband-blip/<другой-репозиторий>",
  "title": { "ru": "…", "uk": "…", "en": "…" },
  "link": "https://t.me/<бот>",
  "langs": ["ru", "uk", "en"],
  "age": null,
  "accent": "#4f8cff",
  "template": "app_promo",
  "hashtags_extra": ["#телеграмбот"]
}
```

Ссылки — только публичные адреса (`*.vercel.app`, `t.me`, GitHub), никаких `.ru/.by`.

Ссылки на сайты берём из `site.json` приложения (`.vercel.app`, без `.ru/.by`), сайт — `https://lunnye-skazki.vercel.app`, `https://sonny-shepot.vercel.app`, `https://little-quest-hero.vercel.app`, `https://wonderpath-quest.vercel.app`.

## 3. Контракт `app.json` (маппинг в кадры)

```json
{
  "slug": "wonderpath",
  "title":   { "ru": "Тропа Чудес", "uk": "Стежка Див", "en": "WonderPath" },
  "age":     "4-6",
  "engine":  "missions",
  "accent":  "#8b78d8",
  "site_url": "https://wonderpath-quest.vercel.app",
  "mascot":  { "image": "assets/mascot.png", "emoji": "🦉" },
  "tasks": [
    {
      "id": "level_2",
      "kind": "choice",
      "image": "assets/scene-level-2.jpg",
      "question": { "ru": "…", "uk": "…", "en": "…" },
      "options": [
        { "text": { "ru": "…", "uk": "…", "en": "…" }, "correct": true  },
        { "text": { "ru": "…", "uk": "…", "en": "…" }, "correct": false }
      ],
      "explain": { "ru": "…", "uk": "…", "en": "…" },
      "voice":   { "question": { "ru": "…" }, "explain": { "ru": "…" } }
    }
  ],
  "promo": {
    "hooks":    { "ru": ["…"], "uk": ["…"], "en": ["…"] },
    "features": [ { "text": { "ru": "…" }, "image": "assets/shot-1.jpg" } ]
  }
}
```

Маппинг полей в кадры (`--template quiz_short`):

| Кадр | Время | Что берём из app.json | Как рисуем |
|---|---|---|---|
| 1. Хук | 0–3.5 с | `mascot.image`, `title`, `promo.hooks[lang]` (или шаблонный хук) | маскот крупно + плашка с текстом-вызовом, лёгкий зум |
| 2. Вопрос | 3.5–6.5 с | `tasks[i].image`, `tasks[i].question[lang]` | иллюстрация 60% кадра, вопрос крупно, 2–3 плашки вариантов |
| 2b. Таймер | 6.5–11.5 с | — (5 секунд отсчёта) | бегущая полоса-таймер `drawbox` + обратный отсчёт 5→1 |
| 3. Ответ | 11.5–17.5 с | `options[].correct`, `tasks[i].explain[lang]`, `mascot` | зелёная рамка правильного варианта, маскот-эмоция, объяснение 1–2 фразы |
| 4. CTA | 17.5–21 с | `title`, `age`, `site_url` (+ QR из `qrcode`) | логотип/название, «4–6 лет», сайт, QR, текст CTA |

Для `engine: reader|trainer` (слоги/слова) вместо плашек вариантов — крупное слово/слог (`tasks[i].word`) тем же кадром 2.
Итого 21 с. (Требование «15–25 с» позже снято: длительность не ограничивается.)

`--template app_promo` (15–16 с): хук 3 с → 4 фишки по 2.5 с (`promo.features`) → CTA 3 с.

## 4. Дерево promo_factory/

```
promo_factory/
├── make_short.py               # единая точка входа, CLI
├── resources.json              # реестр: приложения Skazki, Telegram-бот, каталоги
├── promo/
│   ├── config.py               # пути, языки, голоса edge-tts, тайминги, безопасные зоны
│   ├── registry.py             # чтение resources.json, выбор ресурса по очереди
│   ├── apps.py                 # поиск app.json (apps/* и content/*), site.json, проверка 3 языков
│   ├── state.py                # state.json: очередь без дублей + чередование ресурсов
│   ├── fonts.py                # подбор шрифта, перенос строк, автоподбор кегля
│   ├── graphics.py             # SVG→PNG (CairoSVG), карточки 1080×1920, плашки, QR
│   ├── tts.py                  # edge-tts + тайминги слов (для субтитров)
│   ├── subtitles.py            # .ass-субтитры, вжигаются в кадр
│   ├── video.py                # ffmpeg: zoompan, xfade, таймер, голос+музыка, очистка
│   ├── publish.py              # заголовок ≤70, описание, хештеги → .txt
│   ├── telegram.py             # отправка в канал черновиков (sendVideo + подпись)
│   └── log.py                  # понятный лог по-русски
├── templates/{ru,uk,en}.json   # хуки, CTA, хештеги — тексты вручную, без машинного перевода
├── assets/
│   ├── fonts/                  # Nunito (OFL) + OFL.txt; резерв — DejaVu с сервера
│   └── music/                  # royalty-free .mp3 кладёт владелец (10–12% громкости)
├── content/<slug>/app.json     # контент: задания и тексты на ru/uk/en
├── media/<slug>/               # картинки, скриншоты бота, логотипы
├── state.json                  # история снятых роликов
├── requirements.txt
└── out/                        # готовые .mp4 + .txt (в git не попадает)
docs/promo-cron.md              # инструкция для Oracle Cloud + 2 задачи cron
```

## 5. Технические риски и как обходим (проверено в песочнице)

| Риск | Факт | Решение |
|---|---|---|
| Нет `apps/` и `app.json` | подтверждено | контракт + `apps_data/`, парсер один |
| Нет шрифтов в репо | подтверждено | кладём Nunito (лицензия OFL) в `assets/fonts`, резерв — DejaVu (`/usr/share/fonts/truetype/dejavu`) |
| Нет `libcairo2` в песочнице | `ImportError: cannot load libcairo.so.2` | CairoSVG — на сервере Oracle (`apt install libcairo2`); в песочнице SVG-путь проверяем с понятным предупреждением, все тесты — на JPG/PNG |
| Нет системного `ffmpeg` в песочнице | `which ffmpeg` пусто | код берёт `FFMPEG_BIN` → `shutil.which("ffmpeg")` → `imageio_ffmpeg`; на Oracle — системный ffmpeg |
| edge-tts требует сеть к Microsoft | в песочнице закрыто | флаг `--tts-fallback silent` для тестов; на Oracle — реальные голоса Svetlana/Polina/Jenny |
| Telegram | токенов в песочнице нет | тесты только `--no-telegram` и `--dry-run` |

## 6. Что нужно от владельца (по каждому ресурсу)

Чтобы продвигать все ресурсы, а не только Skazki, пришлите по каждому пункту (можно частями, по одному ресурсу за раз):

1. **Название** и что это: приложение / Telegram-бот / каталог.
2. **Публичная ссылка** — адрес сайта или `t.me/…`. Никаких `.ru/.by`.
3. **Логотип и 3–6 картинок**: скриншоты бота или иллюстрации, желательно от 720 px по короткой стороне.
4. **3 главных преимущества** — по одной строке (на русском, остальные языки сделаю сам и покажу на проверку).
5. **Для теста/квиза**: 3–5 заданий с правильным ответом и коротким добрым объяснением.
6. **Возраст и аудитория** (например, «4–6 лет» для детских, «родители» для бота-комбайна).
7. **Название репозитория**, где лежит ресурс (нужно, чтобы потом подключать контент напрямую, а не копированием).
8. **Хештеги или канал черновиков**, если нужны свои (иначе возьму шаблонные по языку).

Пока информации нет — работаю на стартовом наборе Skazki (wonderpath, questkids, «Лунные сказки») и добавляю в реестр заглушку карточки бота, чтобы шаблон `telegram_bot` был готов и проверен.

## 7. Что будет дальше (после «да»)

- Шаг 2: ядро рендера и монтажа + тестовая сборка `--no-telegram` + проверка `ffprobe` (1080×1920, видео+аудио).
- Шаг 3: `state.json`, генератор описаний/хештегов, Telegram, `requirements.txt`, `docs/promo-cron.md`, `--dry-run` и полный прогон с очисткой временных файлов.
