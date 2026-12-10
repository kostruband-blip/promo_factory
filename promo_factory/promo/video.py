"""Сборка видео: слайд-кадры с плавным зумом, голос, музыка, субтитры, полоска-таймер."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from . import config

CRF = "20"


def prepare_fonts(workdir: Path) -> str:
    """Складывает нужные шрифты в одну папку рядом со сборкой (без двоеточий в пути)."""
    folder = workdir / "fonts"
    folder.mkdir(exist_ok=True)
    sources = list(config.FONTS_DIR.glob("*.ttf")) if config.FONTS_DIR.exists() else []
    sys_fonts = Path("/usr/share/fonts/truetype/dejavu")
    if sys_fonts.exists():
        sources += list(sys_fonts.glob("*.ttf"))
    for src in sources:
        target = folder / src.name
        if not target.exists():
            try:
                target.symlink_to(src)
            except OSError:
                shutil.copy2(src, target)
    return "fonts"
PRESET = "veryfast"


def run_ffmpeg(args: list[str], workdir: Path, step: str = "ffmpeg") -> None:
    cmd = [config.ffmpeg_bin(), "-hide_banner", "-loglevel", "error", "-y", *args]
    res = subprocess.run(cmd, cwd=str(workdir), capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(
            f"ffmpeg упал на шаге «{step}»:\n{res.stderr.strip()[-1500:]}\n"
            f"Команда: {' '.join(cmd)}"
        )


def scene_segment(png: str, duration: float, out: str, workdir: Path,
                  zoom_in: bool = True) -> None:
    """Один кадр → видео нужной длины с медленным зумом (кадр не статичен)."""
    if zoom_in:
        zoom = "min(1.0+0.00038*on,1.09)"
    else:
        zoom = "max(1.09-0.00038*on,1.0)"
    fade_out = max(0.0, duration - 0.20)
    vf = (
        "scale=1296:2304,"
        f"zoompan=z='{zoom}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1080x1920:fps=30,"
        f"fade=t=in:st=0:d=0.18,fade=t=out:st={fade_out:.2f}:d=0.20,"
        "format=yuv420p"
    )
    run_ffmpeg([
        "-loop", "1", "-framerate", "30", "-i", png,
        "-t", f"{duration:.3f}",
        "-vf", vf, "-r", "30",
        "-c:v", "libx264", "-preset", PRESET, "-crf", CRF, "-pix_fmt", "yuv420p",
        "-an", out,
    ], workdir, step=f"кадр {out}")


def concat_video(segments: list[str], out: str, workdir: Path) -> None:
    listing = workdir / "segments.txt"
    listing.write_text("".join(f"file '{s}'\n" for s in segments), encoding="utf-8")
    run_ffmpeg(["-f", "concat", "-safe", "0", "-i", listing.name,
                "-c", "copy", out], workdir, step="склейка кадров")


def voice_track(voices: list[str], durations: list[float], out: str, workdir: Path) -> None:
    """Каждую реплику подгоняем точно под длину её кадра и склеиваем в одну дорожку."""
    args: list[str] = []
    for path in voices:
        args += ["-i", path]
    filters = []
    for i, dur in enumerate(durations):
        filters.append(f"[{i}:a]apad,atrim=0:{dur:.3f},asetpts=N/SR/TB[a{i}]")
    joined = "".join(f"[a{i}]" for i in range(len(voices)))
    filters.append(f"{joined}concat=n={len(voices)}:v=0:a=1[out]")
    run_ffmpeg([
        *args, "-filter_complex", ";".join(filters), "-map", "[out]",
        "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", out,
    ], workdir, step="дорожка голоса")


def final_mux(video: str, voice: str, out: str, workdir: Path, *,
              ass_file: str | None = None,
              timer_frames: str | None = None,
              timer_window: tuple[float, float] | None = None,
              timer_xy: tuple[int, int] = (0, 0),
              music: str | None = None,
              duration: float = 0.0,
              music_volume: float = 0.12,
              fontsdir: str | None = None) -> None:
    args: list[str] = ["-i", video, "-i", voice]
    filter_parts: list[str] = []
    video_chain = "[0:v]"

    next_index = 2
    music_index = None
    if music:
        args += ["-stream_loop", "-1", "-i", music]
        music_index = next_index
        next_index += 1

    timer_index = None
    if timer_frames and timer_window:
        args += ["-framerate", "30", "-start_number", "0", "-i", timer_frames]
        timer_index = next_index
        next_index += 1

    if timer_index is not None and timer_window:
        start, end = timer_window
        filter_parts.append(f"[{timer_index}:v]setpts=PTS+{start:.3f}/TB[timer]")
        filter_parts.append(
            f"{video_chain}[timer]overlay={timer_xy[0]}:{timer_xy[1]}:"
            f"enable='between(t,{start:.3f},{end:.3f})'[v_timer]"
        )
        video_chain = "[v_timer]"

    if ass_file:
        if fontsdir:
            filter_parts.append(f"{video_chain}ass={ass_file}:fontsdir={fontsdir}[v_subs]")
        else:
            filter_parts.append(f"{video_chain}ass={ass_file}[v_subs]")
        video_chain = "[v_subs]"

    audio_filter = "[1:a]volume=1.0[a_voice]"
    filter_parts.append(audio_filter)

    if music_index is not None and duration > 0:
        fade_out = max(0.5, duration - 2.2)
        filter_parts.append(
            f"[{music_index}:a]volume={music_volume},afade=t=in:st=0:d=0.8,"
            f"afade=t=out:st={fade_out:.2f}:d=2.2,atrim=0:{duration:.3f}[a_music]"
        )
        filter_parts.append("[a_voice][a_music]amix=inputs=2:duration=first:normalize=0[a_out]")
    else:
        filter_parts.append("[a_voice]anull[a_out]")

    args += [
        "-filter_complex", ";".join(filter_parts),
        "-map", video_chain, "-map", "[a_out]",
        "-c:v", "libx264", "-preset", PRESET, "-crf", CRF, "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
        "-movflags", "+faststart", "-shortest", out,
    ]
    run_ffmpeg(args, workdir, step="финальный монтаж")


def _probe_with_ffmpeg(out: str) -> dict:
    """Запасная проверка, если ffprobe не установлен: разбираем вывод ffmpeg."""
    import re
    res = subprocess.run([config.ffmpeg_bin(), "-hide_banner", "-i", out],
                         capture_output=True, text=True)
    text = res.stderr
    info: dict = {"duration": 0.0, "video": None, "audio": None, "size": Path(out).stat().st_size}
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", text)
    if m:
        info["duration"] = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    mv = re.search(r"Video:\s*(\w+).*?,\s*(\d{2,5})x(\d{2,5})", text)
    if mv:
        fps = re.search(r"([\d.]+)\s*fps", text)
        info["video"] = {"width": int(mv.group(2)), "height": int(mv.group(3)),
                         "codec": mv.group(1), "fps": fps.group(1) if fps else "?"}
    ma = re.search(r"Audio:\s*(\w+).*?,\s*(\d+)\s*Hz,\s*(\w+)", text)
    if ma:
        channels = {"mono": 1, "stereo": 2}.get(ma.group(3), ma.group(3))
        info["audio"] = {"codec": ma.group(1), "rate": ma.group(2), "channels": channels}
    return info


def probe(out: str) -> dict:
    """Проверка готового файла: размер кадра, длительность, дорожки."""
    ffprobe = config.ffprobe_bin()
    if not ffprobe:
        return _probe_with_ffmpeg(out)
    res = subprocess.run(
        [ffprobe, "-v", "error", "-print_format", "json",
         "-show_format", "-show_streams", out],
        capture_output=True, text=True,
    )
    if res.returncode != 0:
        return {}
    import json
    data = json.loads(res.stdout or "{}")
    info = {"duration": float(data.get("format", {}).get("duration", 0) or 0),
            "video": None, "audio": None, "size": int(data.get("format", {}).get("size", 0) or 0)}
    for stream in data.get("streams", []):
        if stream.get("codec_type") == "video":
            info["video"] = {"width": stream.get("width"), "height": stream.get("height"),
                             "codec": stream.get("codec_name"), "fps": stream.get("r_frame_rate")}
        elif stream.get("codec_type") == "audio":
            info["audio"] = {"codec": stream.get("codec_name"),
                             "rate": stream.get("sample_rate"), "channels": stream.get("channels")}
    return info


def cleanup(*paths: Path) -> None:
    for path in paths:
        if path and Path(path).exists():
            if Path(path).is_dir():
                shutil.rmtree(path, ignore_errors=True)
            else:
                Path(path).unlink(missing_ok=True)
