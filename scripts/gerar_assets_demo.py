"""Gera os arquivos de mídia fictícios do projeto demonstrativo usando FFmpeg.

Uso: python scripts/gerar_assets_demo.py
Os arquivos são pequenos e ficam em demo/projeto_demonstracao.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "demo" / "projeto_demonstracao"


def run(args: list[str]) -> None:
    completed = subprocess.run(args, capture_output=True, text=True, check=False)
    if completed.returncode != 0:
        raise SystemExit(f"FFmpeg falhou: {' '.join(args)}\n{completed.stderr[-500:]}")


def make_video(rel_path: str, color: str, fps: int, seconds: float = 2.0, with_audio: bool = True) -> None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise SystemExit("FFmpeg não encontrado no PATH.")
    target = DEMO / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    args = [
        ffmpeg, "-y", "-loglevel", "error",
        "-f", "lavfi", "-i", f"color=c={color}:s=640x360:r={fps}:d={seconds}",
    ]
    if with_audio:
        args += ["-f", "lavfi", "-i", f"sine=frequency={220 + fps * 7}:duration={seconds}"]
    args += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "34", "-pix_fmt", "yuv420p"]
    if with_audio:
        args += ["-c:a", "aac", "-b:a", "48k", "-shortest"]
    args += ["-movflags", "+faststart", str(target)]
    run(args)


def make_audio(rel_path: str, frequency: int) -> None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise SystemExit("FFmpeg não encontrado no PATH.")
    target = DEMO / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    run([
        ffmpeg, "-y", "-loglevel", "error",
        "-f", "lavfi", "-i", f"sine=frequency={frequency}:duration=1.2",
        "-ac", "1", "-ar", "22050", str(target),
    ])


def make_image(rel_path: str, color: str, size: str = "320x180") -> None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise SystemExit("FFmpeg não encontrado no PATH.")
    target = DEMO / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    run([
        ffmpeg, "-y", "-loglevel", "error",
        "-f", "lavfi", "-i", f"color=c={color}:s={size}:d=1",
        "-frames:v", "1", str(target),
    ])


def main() -> None:
    if not shutil.which("ffmpeg"):
        raise SystemExit("FFmpeg não encontrado no PATH.")
    make_video("02_video/cap01/cena_01_animatic.mp4", "0x1f3a5f", 30)
    make_video("02_video/cap01/cena_02_animatic.mp4", "0x2f4858", 30)
    make_video("02_video/cap02/cena_07_animatic.mp4", "0x5b3a29", 30)
    make_video("02_video/cap02/cena_08_animatic_24fps.mp4", "0x6b2d3c", 24)
    make_video("08_render/cap01/cena_01_render.mp4", "0x334155", 30)
    make_video("08_render/cap01/cena_02_render.mp4", "0x3f4f5f", 30)
    make_video("08_render/cap02/cena_07_render.mp4", "0x6b4f3a", 30)
    make_audio("03_audio/trilha_tema.wav", 440)
    make_audio("03_audio/narracao_cena_01.wav", 220)
    make_image("04_imagens/logo_jh.png", "0x2b6cb0")
    make_image("04_imagens/logo_jh_copia.png", "0x2b6cb0")
    make_image("04_imagens/storyboard_cena_01.png", "0x4a5568")
    make_image("04_imagens/storyboard_cena_02.png", "0x5a6578")
    print("Arquivos demonstrativos gerados em", DEMO)


if __name__ == "__main__":
    main()
