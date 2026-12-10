# Контент-завод: запуск и расписание

Инструкция для владельца. Короткие шаги, всё бесплатно.

Главный путь на сегодня — **GitHub Actions** (ничего не нужно держать на своём сервере).
Второй путь — **свой сервер Oracle** (если понадобится, см. раздел 6).

---

## 1. Что нужно один раз

1. **Канал черновиков** в Telegram, куда будут приходить ролики. Закрытый или открытый — не важно.
2. **Бот**: напишите [@BotFather](https://t.me/BotFather) → `/newbot` → получите токен вида `1234567890:AA...`.
3. **Добавьте бота в канал администратором** (право «публиковать сообщения»). Без этого Telegram ответит `chat not found`.
4. **Узнайте ID канала**:
   - публичный канал: подойдёт `@имя_канала`;
   - закрытый: перешлите любое сообщение из канала боту [@userinfobot](https://t.me/userinfobot) — он покажет ID вида `-1001234567890`.
5. **Секреты в GitHub**: репозиторий `promo_factory` → Settings → Secrets and variables → **Actions** → New repository secret:

| Имя секрета | Значение |
|---|---|
| `TELEGRAM_BOT_TOKEN` | токен из @BotFather |
| `TELEGRAM_CHAT_ID` | `@имя_канала` или `-100...` |

Секреты в код и в git не попадают — конвейер читает их только из окружения.

---

## 2. Первый запуск вручную

1. Откройте вкладку **Actions** → слева **«Промо-ролик 9:16»** → кнопка **Run workflow**.
2. Выберите:
   - `lang` — `ru`, `uk` или `en`;
   - `template` — `quiz_short` (мини-тест) или `app_promo` (обзор);
   - `app` — можно оставить пустым, тогда ресурс выберется сам по очереди;
   - `no_telegram` — включите, если хотите просто посмотреть файл;
   - `dry_run` — включите, чтобы увидеть сценарий и тексты без рендера.
3. Через 3–6 минут в канале появится ролик с подписью, а в разделе **Artifacts** — файлы `*.mp4` и `*.txt`.

Проверка без Telegram (безопасный первый прогон): `no_telegram = true`, `dry_run = true`.

---

## 3. Расписание через cron-job.org

Встроенное расписание GitHub (`schedule:`) намеренно **не используем** — оно задерживает и пропускает запуски.
Вместо него — cron-job.org, который дёргает workflow по API в нужную минуту.

### 3.1 Создать токен GitHub

1. GitHub → Settings → Developer settings → **Personal access tokens** → **Fine-grained tokens** → Generate new token.
2. Repository access: **Only select repositories** → `promo_factory`.
3. Permissions → **Actions: Read and write**. Больше ничего не нужно.
4. Скопируйте токен (`github_pat_...`) — он показывается один раз.

### 3.2 Задание «утро» (09:00 по Киеву)

1. Зарегистрируйтесь на [cron-job.org](https://cron-job.org) (бесплатно).
2. **Create cronjob**:
   - Title: `promo ru утро`
   - URL: `https://api.github.com/repos/kostruband-blip/promo_factory/actions/workflows/promo_short.yml/dispatches`
   - Request method: **POST**
   - Schedule: каждый день, **09:00**, часовой пояс `Europe/Kyiv`
   - Headers:
     ```
     Authorization: Bearer github_pat_ВАШ_ТОКЕН
     Accept: application/vnd.github+json
     ```
   - Request body:
     ```json
     {"ref":"main","inputs":{"lang":"ru","template":"quiz_short"}}
     ```
3. Нажмите **Test run** — в GitHub на вкладке Actions должен появиться новый запуск.

### 3.3 Задание «вечер» (19:00 по Киеву)

То же самое, но:
- Title: `promo uk вечер`
- Schedule: **19:00**
- Request body:
  ```json
  {"ref":"main","inputs":{"lang":"uk","template":"quiz_short"}}
  ```

Третий поток (английский) — добавьте такое же задание на 14:00 с `"lang":"en"`.

> Если ветка ещё не влита в `main`, в поле `ref` укажите имя рабочей ветки
> (например `arena/a77f5fe9-promo-factory`). После вливания PR верните `"ref":"main"`.

### 3.4 Проверить, что расписание работает

- cron-job.org → у задания видна **история выполнений** (Execution history) с кодами ответа. Успех — `204`.
- GitHub → Actions → список запусков: должно быть по два в день.

---

## 4. Флаг «что уже снято» (state.json)

Файл `promo_factory/state.json` хранит список снятых заданий: `wonderpath:keeper:ru` и т. п.

- При запуске без `--app` конвейер сам берёт следующее **неснятое** задание и чередует ресурсы, чтобы не шло пять роликов подряд про одно приложение.
- После успешной сборки workflow **сам коммитит** `state.json` обратно в репозиторий (коммит с пометкой `[skip ci]`) — так память не теряется между запусками.
- Если нужно снять задание заново: просто укажите его явно (`--task <id>` вручную или поле `task` через API) — ролик пересоберётся, файл перезапишется.
- Полный сброс очереди: замените содержимое `state.json` на `{"generated": [], "used": {}, "updated": null}`.

---

## 5. Запуск на своём компьютере (проверка перед сервером)

```bash
cd путь/к/репозиторию

# 1. системные пакеты (Ubuntu/Debian)
sudo apt install -y ffmpeg libcairo2 fonts-dejavu-core

# 2. виртуальное окружение
python3 -m venv .venv
source .venv/bin/activate
pip install -r promo_factory/requirements.txt

# 3. секреты — только локально, файл в git не попадает
cp promo_factory/.env.example promo_factory/.env
# откройте promo_factory/.env и вставьте токен и ID канала

# 4. пробы
python3 promo_factory/make_short.py --dry-run
python3 promo_factory/make_short.py --no-telegram --lang ru --app wonderpath

# 5. полный запуск с отправкой в Telegram
python3 promo_factory/make_short.py --lang uk --app lunnye-skazki --template app_promo
```

Полезные флаги:

| Флаг | Что делает |
|---|---|
| `--lang ru\|uk\|en` | язык ролика |
| `--app <slug>` | конкретный ресурс из `resources.json` |
| `--task <id>` | конкретное задание (например `keeper`) |
| `--template quiz_short\|app_promo` | мини-тест или обзор |
| `--no-telegram` | собрать файл, никуда не отправлять |
| `--dry-run` | показать сценарий, тексты и хештеги без рендера |
| `--tts-fallback` | собрать без голоса, если сервис озвучки недоступен |
| `--tts-retries N` | сколько попыток озвучки на реплику (по умолчанию 4) |
| `--music путь.mp3` | своя мелодия (иначе первый файл из `assets/music/`) |
| `--keep-temp` | не удалять промежуточные PNG и аудио (для отладки) |

---

## 6. Свой сервер Oracle Cloud (если понадобится)

Работает так же, просто вызов идёт не из GitHub, а по crontab.

```bash
# 1. пакеты
sudo apt update
sudo apt install -y python3 python3-venv ffmpeg libcairo2 fonts-dejavu-core git

# 2. код
git clone https://github.com/kostruband-blip/promo_factory.git ~/promo_factory
cd ~/promo_factory

# 3. окружение
python3 -m venv .venv
source .venv/bin/activate
pip install -r promo_factory/requirements.txt

# 4. секреты
cp promo_factory/.env.example promo_factory/.env
nano promo_factory/.env       # вставьте TELEGRAM_BOT_TOKEN и TELEGRAM_CHAT_ID
chmod 600 promo_factory/.env

# 5. проверка
python3 promo_factory/make_short.py --dry-run
python3 promo_factory/make_short.py --no-telegram --tts-fallback   # голос появится, т.к. сеть открыта
python3 promo_factory/make_short.py --lang ru                        # полный запуск с Telegram
```

Расписание (две задачи — утро и вечер):

```bash
crontab -e
```

```cron
# Контент-завод: утренний русский ролик
0 9 * * * cd /home/ubuntu/promo_factory && .venv/bin/python promo_factory/make_short.py --lang ru >> logs/promo.log 2>&1
# Контент-завод: вечерний украинский ролик
0 19 * * * cd /home/ubuntu/promo_factory && .venv/bin/python promo_factory/make_short.py --lang uk >> logs/promo.log 2>&1
```

Не забудьте создать папку для логов: `mkdir -p ~/promo_factory/logs`.
Часовой пояс сервера проверьте командой `timedatectl` — cron считает время по нему.

---

## 7. Если что-то не так

| Сообщение | Что делать |
|---|---|
| `Не заданы TELEGRAM_BOT_TOKEN и TELEGRAM_CHAT_ID` | Добавьте секреты в GitHub или заполните `promo_factory/.env` |
| `chat not found` | Бот не добавлен в канал или ID указан без `-100`/`@` |
| `Forbidden: bot is not a member` | Сделайте бота администратором канала |
| `Ролик получился ... с — длиннее 25 с` | Сократите текст вопроса или объяснения в `app.json` |
| `Сервис озвучки Microsoft не ответил после N попыток` | Временное ограничение по IP. Конвейер уже повторил 4 раза и менял голос; запустите позже, попробуйте `--voice 1` или `--tts-fallback` |
| `Все задания на языке ... уже сняты` | Добавьте новые задания в `content/<slug>/app.json` |
| `ffmpeg не найден` | `sudo apt install -y ffmpeg` |
| `Не удалось перевести SVG в PNG` | `sudo apt install -y libcairo2` |
