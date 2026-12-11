#!/usr/bin/env python3
"""Контент-завод: вертикальные ролики 9:16 из контента приложений.

Примеры:
    python3 promo_factory/make_short.py --dry-run
    python3 promo_factory/make_short.py --lang ru --app wonderpath
    python3 promo_factory/make_short.py --lang uk --template app_promo --app lunnye-skazki
    python3 promo_factory/make_short.py --no-telegram --tts-fallback
"""
from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from promo import config, content, fonts, graphics, plan as plan_mod, publish, state as state_mod
from promo import subtitles, telegram, tts, video


# --------------------------------------------------------------- аргументы --
def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="make_short.py",
        description="Собирает вертикальный ролик 1080×1920 из контента приложений и отправляет в Telegram.",
    )
    p.add_argument("--lang", default=config.DEFAULT_LANG, choices=config.LANGS,
                   help="язык ролика: ru, uk или en (по умолчанию ru)")
    p.add_argument("--app", default=None, help="slug ресурса из resources.json")
    p.add_argument("--task", default=None, help="ID задания, например step_1 (по умолчанию — следующее по очереди)")
    p.add_argument("--template", default="quiz_short", choices=config.TEMPLATES,
                   help="шаблон: quiz_short (мини-тест) или app_promo (обзор)")
    p.add_argument("--no-telegram", action="store_true", help="не отправлять в Telegram, оставить файл в out/")
    p.add_argument("--dry-run", action="store_true", help="показать сценарий и тексты без рендера")
    p.add_argument("--tts-fallback", action="store_true",
                   help="если интернет недоступен — собрать без голоса (для проверки картинки)")
    p.add_argument("--voice", type=int, default=0, help="0 — основной голос, 1 — второй (мужской)")
    p.add_argument("--tts-retries", type=int, default=config.TTS_ATTEMPTS,
                   help=f"сколько попыток озвучки на одну реплику (по умолчанию {config.TTS_ATTEMPTS})")
    p.add_argument("--music", default=None, help="путь к своей мелодии (иначе первый файл из assets/music/)")
    p.add_argument("--keep-temp", action="store_true", help="не удалять промежуточные файлы")
    p.add_argument("--out-dir", default=None, help="куда положить готовый ролик")
    return p.parse_args(argv)


# ------------------------------------------------------------------- утилиты --
def human(seconds: float) -> str:
    return f"{seconds:.1f} с"


def pick_music(explicit: str | None) -> Path | None:
    if explicit:
        path = Path(explicit)
        return path if path.exists() else None
    if config.MUSIC_DIR.exists():
        for ext in ("*.mp3", "*.m4a", "*.wav", "*.ogg"):
            found = sorted(config.MUSIC_DIR.glob(ext))
            if found:
                return found[0]
    return None


# Порядок сжатия: сначала паузы, таймер трогаем в последнюю очередь —
# ребёнку нужно время на размышление.
_SCHEDULE_STEPS = [
    {"hook_pad": 0.7, "q_lead": 0.4, "q_tail": 0.5, "answer_pad": 1.2,
     "cta_pad": 1.0, "feature_pad": 0.5, "timer": config.TIMER_SECONDS},
    {"hook_pad": 0.5, "q_lead": 0.35, "q_tail": 0.35, "answer_pad": 0.9,
     "cta_pad": 0.8, "feature_pad": 0.45, "timer": config.TIMER_SECONDS},
    {"hook_pad": 0.4, "q_lead": 0.3, "q_tail": 0.25, "answer_pad": 0.6,
     "cta_pad": 0.6, "feature_pad": 0.35, "timer": config.TIMER_SECONDS},
    {"hook_pad": 0.3, "q_lead": 0.25, "q_tail": 0.2, "answer_pad": 0.4,
     "cta_pad": 0.4, "feature_pad": 0.3, "timer": 4.5},
    {"hook_pad": 0.3, "q_lead": 0.2, "q_tail": 0.15, "answer_pad": 0.3,
     "cta_pad": 0.3, "feature_pad": 0.25, "timer": 3.5},
    {"hook_pad": 0.25, "q_lead": 0.15, "q_tail": 0.1, "answer_pad": 0.25,
     "cta_pad": 0.25, "feature_pad": 0.2, "timer": 3.0},
]


def synth_scene(scene: dict, index: int, work: Path, lang: str, args) -> tuple[float, dict]:
    """Озвучивает один кадр и печатает, что получилось."""
    audio = work / f"voice_{index}.mp3"
    result = tts.synthesize(scene.get("voice", ""), lang, audio,
                            voice_index=args.voice, allow_fallback=args.tts_fallback,
                            attempts=args.tts_retries)
    voice_name = result.get("voice", "")
    tries_note = f", попыток: {result['attempts']}" if result.get("attempts", 1) > 1 else ""
    tag = " (без голоса — запасной режим)" if result["fallback"] else f" [{voice_name}{tries_note}]"
    print(f"   кадр {index + 1}: {human(result['duration'])}{tag}")
    return result["duration"], {"path": audio, "words": result["words"], "fallback": result["fallback"]}


def synthesize_all(scenes: list[dict], lang: str, work: Path, args) -> tuple[list[float], list[dict]]:
    durations: list[float] = []
    tracks: list[dict] = []
    for i, scene in enumerate(scenes):
        if i:
            time.sleep(config.TTS_SCENE_PAUSE)      # мягче для сервиса, меньше обрывов
        duration, track = synth_scene(scene, i, work, lang, args)
        durations.append(duration)
        tracks.append(track)
    return durations, tracks


def fit_speech(scenes: list[dict], durations: list[float], tracks: list[dict],
               lang: str, work: Path, args) -> None:
    """Второй проход: если по ФАКТИЧЕСКИМ секундам не влезаем в лимит — подрезаем озвучку.

    Подрезаем только то, что читает голос; тексты на экране не меняются.
    Пересинтезируем лишь изменённые кадры, а не все.
    """
    for step in ("hook_note", "cta_short"):
        if planned_total(scenes, durations) <= config.VIDEO_MAX:
            return
        index, note = plan_mod.trim_step(scenes, step, lang)
        if index is None:
            continue
        print(f"   не влезли в {config.VIDEO_MAX:.0f} с — {note}, озвучиваю кадр {index + 1} заново")
        time.sleep(config.TTS_SCENE_PAUSE)
        durations[index], tracks[index] = synth_scene(scenes[index], index, work, lang, args)


def planned_total(scenes: list[dict], voice_durations: list[float]) -> float:
    """Длительность при самых щедрых паузах и таймере 5 с — без всякого сжатия."""
    gaps = _SCHEDULE_STEPS[0]
    total = 0.0
    for scene, voice in zip(scenes, voice_durations):
        kind = scene["kind"]
        if kind == "hook":
            total += max(2.6, voice + gaps["hook_pad"])
        elif kind == "question":
            total += voice + gaps["q_lead"] + gaps["timer"] + gaps["q_tail"]
        elif kind == "answer":
            total += voice + gaps["answer_pad"]
        elif kind == "feature":
            total += max(2.4, voice + gaps["feature_pad"])
        else:
            total += max(2.6, voice + gaps["cta_pad"])
    return total


def schedule(scenes: list[dict], voice_durations: list[float]) -> tuple[list[float], dict]:
    """Раскладывает кадры по времени и укладывает ролик в 15–25 секунд.

    Речь не трогаем — поджимаем только паузы и полоску-таймер.
    """
    def calc(gaps: dict) -> tuple[list[float], dict]:
        durations: list[float] = []
        timer = {"start": 0.0, "len": gaps["timer"], "scene": -1}
        for i, scene in enumerate(scenes):
            voice = voice_durations[i]
            kind = scene["kind"]
            if kind == "hook":
                duration = max(2.6, voice + gaps["hook_pad"])
            elif kind == "question":
                lead = voice + gaps["q_lead"]
                duration = lead + gaps["timer"] + gaps["q_tail"]
                timer = {"start": lead, "len": gaps["timer"], "scene": i}
            elif kind == "answer":
                duration = voice + gaps["answer_pad"]
            elif kind == "feature":
                duration = max(2.4, voice + gaps["feature_pad"])
            else:  # cta
                duration = max(2.6, voice + gaps["cta_pad"])
            durations.append(round(duration, 3))
        return durations, timer

    steps = _SCHEDULE_STEPS

    durations, timer = calc(steps[0])
    total = sum(durations)
    for gaps in steps[1:]:
        if total <= config.VIDEO_MAX:
            break
        durations, timer = calc(gaps)
        total = sum(durations)

    if total < config.VIDEO_MIN:
        durations[-1] = round(durations[-1] + (config.VIDEO_MIN - total) + 0.2, 3)
        total = sum(durations)

    warning = None
    if total > config.VIDEO_MAX:
        warning = (f"Ролик получился {total:.1f} с — длиннее {config.VIDEO_MAX:.0f} с. "
                   "Сократите текст задания или объяснения.")
    return durations, {"timer": timer, "total": sum(durations), "warning": warning}


def print_plan(res: dict, task: dict | None, scenes: list[dict], lang: str, template: str) -> None:
    print("=" * 66)
    print(f"Ресурс:    {res['slug']} — {content.pick_lang(res.get('title'), lang)}")
    print(f"Ссылка:    {res.get('link') or res.get('site') or '—'}")
    print(f"Шаблон:    {template}   Язык: {lang}")
    if task:
        print(f"Задание:   {task.get('id')}")
        print(f"Вопрос:    {content.pick_lang(task.get('question'), lang)}")
        for i, opt in enumerate(task.get("options", [])):
            mark = "✓" if opt.get("correct") else " "
            print(f"   {mark} {i + 1}. {content.pick_lang(opt.get('text'), lang)}")
        print(f"Пояснение: {content.pick_lang(task.get('explain'), lang)}")
    print("-" * 66)
    for i, scene in enumerate(scenes):
        print(f"Кадр {i + 1} [{scene['kind']}]: {fonts.clean_text(scene.get('title') or scene.get('explain') or '')}")
        print(f"   голос: {scene.get('voice', '')}")
        if scene.get("image"):
            print(f"   картинка: {scene['image']}")
    print("=" * 66)


# --------------------------------------------------------------------- сборка --
def load_env() -> None:
    """Читает promo_factory/.env, если он есть (секреты в git не попадают)."""
    env_file = config.ROOT / ".env"
    if not env_file.exists():
        return
    try:
        from dotenv import load_dotenv
        load_dotenv(env_file)
    except ImportError:
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            import os
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def build(args: argparse.Namespace) -> int:
    started = time.time()
    load_env()
    lang = args.lang

    state = state_mod.load()
    if args.app:
        res = content.get_resource(args.app)
    else:
        res = state_mod.pick_resource(state, lang, args.template)

    cnt = content.load_content(res)
    problems = content.check_langs(cnt, lang)
    for problem in problems:
        print(f"  ! {problem}", file=sys.stderr)

    task = None
    if args.template == "quiz_short":
        task = content.task_by_id(cnt, args.task) if args.task else state_mod.next_task(res, cnt, lang, state)
        if task is None:
            raise content.ContentError(
                f"У ресурса «{res['slug']}» не осталось неснятых заданий на «{lang}». "
                "Добавьте задания или запустите с другим --lang."
            )

    scenes = plan_mod.build(res, cnt, args.template, task, lang)
    ctx = plan_mod.ctx_for(res, lang)
    print_plan(res, task, scenes, lang, args.template)

    social = publish.build(res, cnt, lang, task, args.template, plan_mod.templates(lang))
    print("Текст для соцсетей:")
    print(f"  Заголовок ({len(social['title'])}): {social['title']}")
    for line in social["description"].splitlines():
        print(f"  {line}")
    print("-" * 66)

    if args.dry_run:
        print("Режим --dry-run: видео не собираем, в Telegram не отправляем.")
        return 0

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    task_id = (task or {}).get("id", "promo")
    out_dir = Path(args.out_dir) if args.out_dir else config.OUT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    final_path = out_dir / f"{res['slug']}-{task_id}-{lang}-{stamp}.mp4"

    work = out_dir / f".work-{res['slug']}-{task_id}-{lang}-{stamp}"
    work.mkdir(parents=True, exist_ok=True)

    print("1/6 Озвучка…")
    voice_durations, word_tracks = synthesize_all(scenes, lang, work, args)
    fit_speech(scenes, voice_durations, word_tracks, lang, work, args)
    if any(t["fallback"] for t in word_tracks):
        print("   ! Голос недоступен: собрано без озвучки. На сервере Oracle будет настоящий голос.")

    durations, meta = schedule(scenes, voice_durations)
    total = meta["total"]
    print(f"2/6 Длительность ролика: {human(total)} "
          f"(допустимо {config.VIDEO_MIN:.0f}–{config.VIDEO_MAX:.0f} с)")
    if meta.get("warning"):
        print(f"   ! {meta['warning']}", file=sys.stderr)

    print("3/6 Рисуем кадры 1080×1920…")
    pngs: list[Path] = []
    qr_path = None
    if ctx.get("link"):
        qr_path = graphics.qr_png(ctx["link"], work / "qr.png", 300)
    for i, scene in enumerate(scenes):
        if scene["kind"] == "cta":
            scene["qr_path"] = qr_path
        png = graphics.render_scene(scene, ctx, work / f"scene_{i}.png")
        pngs.append(png)
        print(f"   кадр {i + 1}: {png.name}")

    print("4/6 Монтаж с плавным зумом…")
    segments = []
    for i, (png, duration) in enumerate(zip(pngs, durations)):
        seg = f"seg_{i}.mp4"
        video.scene_segment(png.name, duration, seg, work, zoom_in=(i % 2 == 0))
        segments.append(seg)
    video.concat_video(segments, "body.mp4", work)

    print("5/6 Голос, субтитры и полоска-таймер…")
    video.voice_track([t["path"].name for t in word_tracks], durations, "voice.wav", work)

    offsets, cursor = [], 0.0
    for scene, duration, track in zip(scenes, durations, word_tracks):
        # на экране с призывом текст уже написан крупно — субтитры там только мешают
        words = [] if scene["kind"] == "cta" else track["words"]
        offsets.append({"offset": cursor, "words": words})
        cursor += duration
    ass_path = subtitles.write_ass(offsets, work / "subs.ass")

    timer_window = None
    timer_dir = None
    if meta["timer"]["scene"] >= 0:
        timer = meta["timer"]
        scene_start = sum(durations[:timer["scene"]])
        timer_window = (scene_start + timer["start"], scene_start + timer["start"] + timer["len"])
        timer_dir = work / "timer"
        graphics.timer_frames(timer_dir, graphics.hex_rgb(ctx["accent"]), timer["len"],
                              width=config.WIDTH - 2 * graphics.M)
        print(f"   таймер: {timer['len']:.0f} с, окно {timer_window[0]:.1f}–{timer_window[1]:.1f} с")

    fontsdir = video.prepare_fonts(work)
    music = pick_music(args.music)
    print(f"   музыка: {music.name if music else 'нет файла — собираю только с голосом'}")

    video.final_mux(
        "body.mp4", "voice.wav", final_path.name, work,
        ass_file=ass_path.name,
        timer_frames="timer/frame_%04d.png" if timer_dir else None,
        timer_window=timer_window,
        timer_xy=(graphics.M, graphics.TIMER_Y),
        music=music.name if music else None,
        music_volume=0.12,
        duration=total,
        fontsdir=fontsdir,
    )
    # финальный файл лежит внутри work — переносим на место
    produced = work / final_path.name
    final_path.parent.mkdir(parents=True, exist_ok=True)
    produced.replace(final_path)

    print("6/6 Проверка готового файла…")
    info = video.probe(str(final_path))
    if info.get("video"):
        v = info["video"]
        print(f"   кадр: {v['width']}×{v['height']}, кодек {v['codec']}, {v['fps']} к/с")
    if info.get("audio"):
        a = info["audio"]
        print(f"   звук: {a['codec']}, {a['rate']} Гц, каналов {a['channels']}")
    if info.get("duration"):
        print(f"   длительность: {human(info['duration'])}, размер {info['size'] / 1024 / 1024:.1f} МБ")

    ok = bool(info.get("video") and info.get("audio")
              and info["video"]["width"] == config.WIDTH
              and info["video"]["height"] == config.HEIGHT
              and config.VIDEO_MIN - 0.5 <= info["duration"] <= config.VIDEO_MAX + 0.5)
    if not ok:
        print("   ! Проверка не пройдена — смотрите параметры выше.", file=sys.stderr)

    txt_path = final_path.with_suffix(".txt")
    publish.write_txt(social, txt_path)
    print(f"   тексты для соцсетей: {txt_path.name}")

    state_mod.record(state, res, task_id, lang, final_path)
    state_mod.save(state)

    if args.keep_temp:
        print(f"   временные файлы оставлены в {work}")
    else:
        video.cleanup(work)

    print(f"\nГотово за {time.time() - started:.0f} с: {final_path}")
    if not ok:
        print("! Проверка файла не пройдена — в Telegram не отправляю.", file=sys.stderr)
        return 2

    if args.no_telegram:
        print("Флаг --no-telegram: ролик оставлен в out/, в Telegram не отправлен.")
        return 0

    print("Отправляю в Telegram-канал черновиков…")
    try:
        sent = telegram.send_video(final_path, social["caption"])
    except telegram.TelegramError as exc:
        print(f"! Telegram: {exc}", file=sys.stderr)
        print(f"  Ролик сохранён: {final_path}", file=sys.stderr)
        return 3
    print(f"   отправлено: «{sent['chat']}», сообщение #{sent['message_id']}, "
          f"{sent['size_mb']} МБ")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        return build(args)
    except content.ContentError as exc:
        print(f"Ошибка данных: {exc}", file=sys.stderr)
        return 1
    except RuntimeError as exc:
        print(f"Ошибка сборки: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
