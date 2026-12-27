"""Gera o ícone do aplicativo (packaging/assets/jh_studio.ico) a partir da marca JH.

Uso (ambiente de build): .venv\\Scripts\\python.exe scripts\\gerar_icone.py
A marca segue as cores do favicon da interface: grafite, azul e branco.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "packaging" / "assets"
OUT_ICO = OUT_DIR / "jh_studio.ico"
OUT_PNG = OUT_DIR / "jh_studio.png"

BACKGROUND = "#161b22"
BORDER = "#5b8def"
WHITE = "#e6edf3"
ACCENT = "#5b8def"


def _font(size: int) -> ImageFont.FreeTypeFont:
    candidates = [
        Path("C:/Windows/Fonts/segoeuib.ttf"),
        Path("C:/Windows/Fonts/segoeui.ttf"),
        Path("C:/Windows/Fonts/arialbd.ttf"),
    ]
    for candidate in candidates:
        if candidate.is_file():
            return ImageFont.truetype(str(candidate), size)
    return ImageFont.load_default()


def render(size: int = 1024) -> Image.Image:
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    scale = size / 64
    draw.rounded_rectangle(
        [0, 0, size - 1, size - 1], radius=int(14 * scale), fill=BACKGROUND
    )
    inset = int(6 * scale)
    draw.rounded_rectangle(
        [inset, inset, size - 1 - inset, size - 1 - inset],
        radius=int(10 * scale),
        outline=BORDER,
        width=max(2, int(3 * scale)),
    )
    font = _font(int(30 * scale))
    text_j, text_h = "J", "H"
    box_j = draw.textbbox((0, 0), text_j, font=font)
    box_h = draw.textbbox((0, 0), text_h, font=font)
    gap = int(1.5 * scale)
    total_w = (box_j[2] - box_j[0]) + gap + (box_h[2] - box_h[0])
    top = min(box_j[1], box_h[1])
    bottom = max(box_j[3], box_h[3])
    text_h_total = bottom - top
    x = (size - total_w) / 2 - box_j[0]
    y = (size - text_h_total) / 2 - top
    draw.text((x, y), text_j, font=font, fill=WHITE)
    draw.text((x + (box_j[2] - box_j[0]) + gap - box_h[0], y), text_h, font=font, fill=ACCENT)
    return image


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    base = render()
    base.resize((512, 512), Image.Resampling.LANCZOS).save(OUT_PNG, format="PNG")
    sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (24, 24), (16, 16)]
    base.save(OUT_ICO, format="ICO", sizes=sizes)
    print(f"Ícone gerado: {OUT_ICO}")
    print(f"Prévia PNG: {OUT_PNG}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
