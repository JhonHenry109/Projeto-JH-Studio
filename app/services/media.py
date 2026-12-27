"""Inspeção de mídia com FFprobe, sem shell e com timeout."""
from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
from fractions import Fraction
from pathlib import Path

from flask import current_app, has_app_context

logger = logging.getLogger(__name__)


def _config(name: str, default):
    if has_app_context():
        return current_app.config.get(name, default)
    return os.environ.get("JH_STUDIO_FFPROBE", default) if name == "FFPROBE_BINARY" else default


def _resolve_binary(binary) -> str | None:
    if not binary:
        return None
    text = str(binary)
    path = Path(text)
    if path.is_absolute() or os.sep in text or "/" in text:
        return str(path) if path.is_file() else None
    return shutil.which(text)


def ffprobe_available() -> bool:
    return bool(_resolve_binary(_config("FFPROBE_BINARY", "ffprobe")))


def _parse_fraction(raw) -> float | None:
    if raw is None:
        return None
    text = str(raw).strip()
    if not text or text in {"0/0", "N/A"}:
        return None
    try:
        value = float(Fraction(text))
    except (ValueError, ZeroDivisionError):
        return None
    if value <= 0 or value > 1000:
        return None
    return round(value, 3)


def _to_float(raw) -> float | None:
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    if value <= 0 or value != value:
        return None
    return round(value, 3)


def inspect_media_file(path: str | Path) -> dict | None:
    """Executa FFprobe com lista de argumentos e retorna metadados normalizados.

    Retorna None quando o FFprobe não está disponível ou o arquivo não pode ser analisado.
    """
    binary = _resolve_binary(_config("FFPROBE_BINARY", "ffprobe"))
    if not binary:
        return None
    timeout = int(_config("FFPROBE_TIMEOUT", 15))
    file_path = Path(path)
    if not file_path.is_file():
        return None
    command = [
        binary,
        "-v", "error",
        "-print_format", "json",
        "-show_format",
        "-show_streams",
        str(file_path),
    ]
    creationflags = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            shell=False,
            check=False,
            creationflags=creationflags,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        logger.debug("FFprobe falhou para %s: %s", file_path.name, exc)
        return None
    if completed.returncode != 0:
        logger.debug("FFprobe retornou %s para %s: %s", completed.returncode, file_path.name, completed.stderr.strip()[:200])
        return None
    try:
        payload = json.loads(completed.stdout or "{}")
    except json.JSONDecodeError:
        return None

    streams = payload.get("streams") or []
    fmt = payload.get("format") or {}
    video_stream = None
    for stream in streams:
        if stream.get("codec_type") == "video" and not stream.get("disposition", {}).get("attached_pic"):
            video_stream = stream
            break
    audio_streams = [s for s in streams if s.get("codec_type") == "audio"]

    duration = _to_float(fmt.get("duration"))
    if duration is None and video_stream:
        duration = _to_float(video_stream.get("duration"))
    if duration is None and audio_streams:
        duration = _to_float(audio_streams[0].get("duration"))

    fps = None
    width = None
    height = None
    video_codec = None
    if video_stream:
        fps = _parse_fraction(video_stream.get("avg_frame_rate")) or _parse_fraction(video_stream.get("r_frame_rate"))
        width = int(video_stream["width"]) if isinstance(video_stream.get("width"), int) else None
        height = int(video_stream["height"]) if isinstance(video_stream.get("height"), int) else None
        video_codec = video_stream.get("codec_name")

    return {
        "duration_seconds": duration,
        "width": width,
        "height": height,
        "fps": fps,
        "video_codec": video_codec,
        "audio_codec": audio_streams[0].get("codec_name") if audio_streams else None,
        "has_audio": bool(audio_streams),
    }
