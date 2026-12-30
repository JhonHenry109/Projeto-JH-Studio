"""Inspeção de mídia com FFprobe, sem shell e com timeout."""
from __future__ import annotations

import json
import logging
import math
import os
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
    names = {"ffprobe.exe"} if os.name == "nt" else {"ffprobe"}
    if path.is_absolute():
        return str(path) if path.name.lower() in names and path.is_file() and not path.is_symlink() else None
    if text.lower() not in ("ffprobe", "ffprobe.exe"):
        return None
    # Ignora diretório corrente, caminhos relativos e scripts de comandos.
    for folder in os.get_exec_path():
        base = Path(folder)
        if not base.is_absolute() or base.as_posix().startswith("//") or base == Path.cwd():
            continue
        candidate = base / ("ffprobe.exe" if os.name == "nt" else "ffprobe")
        if candidate.is_file():
            return str(candidate.resolve())
    return None


def editing_tools() -> tuple[str, str]:
    """Usa FFmpeg somente da mesma instalação local do FFprobe."""
    from ..errors import AppError

    probe = _resolve_binary(_config("FFPROBE_BINARY", "ffprobe"))
    if probe:
        encoder = Path(probe).with_name("ffmpeg.exe" if os.name == "nt" else "ffmpeg")
        if encoder.is_file() and not encoder.is_symlink():
            return probe, str(encoder)
    raise AppError("Para cortar, disponibilize FFmpeg e FFprobe juntos no PATH do Windows e reabra o Studio.")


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
    except (ValueError, ZeroDivisionError, OverflowError):
        return None
    if value <= 0 or value > 1000:
        return None
    return round(value, 3)


def _to_float(raw) -> float | None:
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    if value <= 0 or not math.isfinite(value):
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
    if not file_path.is_file() or file_path.is_symlink() or file_path.stat().st_nlink > 1:
        return None
    command = [
        binary,
        "-v", "error",
        "-print_format", "json",
        "-protocol_whitelist", "fd",
        "-probesize", "10000000", "-analyzeduration", "8000000",
        "-show_entries", "format=duration:stream=codec_type,codec_name,duration,width,height,avg_frame_rate,r_frame_rate:stream_disposition=attached_pic",
        "-i", "fd:",
    ]
    creationflags = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW
    try:
        # A entrada é o arquivo aberto. O analisador não recebe um caminho nem permissão de rede.
        with file_path.open("rb") as handle:
            completed = subprocess.run(
                command, stdin=handle, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                timeout=timeout, shell=False, check=False, creationflags=creationflags,
                env={k:v for k,v in os.environ.items() if k.upper() in {
                    "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "LANG", "SYSTEMDRIVE"
                }},
            )
        if completed.returncode or len(completed.stdout) > 1048576:
            return None
        payload = json.loads(completed.stdout)
    except (OSError, subprocess.TimeoutExpired, ValueError, RecursionError):
        return None
    if not isinstance(payload, dict) or not isinstance(payload.get("streams"), list):
        return None
    if not isinstance(payload.get("format", {}), dict):
        return None
    streams = [s for s in payload["streams"] if isinstance(s, dict) and isinstance(s.get("disposition", {}), dict)]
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
