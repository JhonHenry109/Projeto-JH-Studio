"""Desenha o monograma JH nos formatos da interface e do Windows.

A mesma geometria alimenta o SVG, o PNG e os sete tamanhos do ICO.
As coordenadas usam uma grade de 128 unidades, sem fontes instaladas.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INK = "#191821"
WHITE = "#F4F0FF"
VIOLET = "#B49AFF"

# O terminal do J e a emenda do H seguem a mesma diagonal.
SHAPES = (
    ("j", WHITE, [(20, 29), (56, 29), (56, 76), (56, 94, 46, 103, 30, 103),
                  (15, 103, 7, 93, 7, 78), (25, 78), (25, 83, 27, 86, 31, 86),
                  (36, 86, 38, 83, 38, 77), (38, 46), (10, 46)]),
    ("play", WHITE, [(11, 53), (28, 62), (11, 71)]),
    ("in", VIOLET, [(64, 29), (81, 29), (81, 56), (96, 56), (86, 73), (81, 73),
                    (81, 101), (64, 101)]),
    ("out", VIOLET, [(102, 29), (119, 29), (119, 101), (102, 101), (102, 73),
                     (92, 73), (102, 56)]),
)


def svg(tile=False):
    attrs = 'role="img" aria-label="JH Studio"' if tile else 'aria-hidden="true"'
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" {attrs}>']
    if tile:
        parts.append(f'  <rect width="128" height="128" rx="28" fill="{INK}"/>')
        parts.append('  <g transform="translate(6.4 6.4) scale(.9)">')
    for label, color, points in SHAPES:
        path = ""
        for index, point in enumerate(points):
            command = "M" if index == 0 else "L" if len(point) == 2 else "C"
            path += command + " ".join(map(str, point))
        parts.append(f'  <path class="monogram-{label}" fill="{color}" d="{path}Z"/>')
    if tile:
        parts.append("  </g>")
    return "\n".join(parts + ["</svg>", ""])


def outline(points):
    """Amostra as curvas cúbicas do gancho do J para o raster do Windows."""
    x, y = points[0]
    yield x, y
    for point in points[1:]:
        if len(point) == 2:
            x, y = point
            yield x, y
            continue
        a, b, c, d, end_x, end_y = point
        for step in range(1, 65):
            t = step / 64
            u = 1 - t
            yield (u**3*x + 3*u*u*t*a + 3*u*t*t*c + t**3*end_x,
                   u**3*y + 3*u*u*t*b + 3*u*t*t*d + t**3*end_y)
        x, y = end_x, end_y


def main():
    from PIL import Image, ImageDraw

    assets = ROOT / "packaging" / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    (ROOT / "app/templates/monograma.svg").write_text(svg(), encoding="utf-8", newline="\n")
    (ROOT / "app/static/favicon.svg").write_text(svg(True), encoding="utf-8", newline="\n")
    size = 2048
    image = Image.new("RGBA", (size, size))
    pen = ImageDraw.Draw(image)
    pen.rounded_rectangle((0, 0, size-1, size-1), radius=28*16, fill=INK)
    for _, color, points in SHAPES:
        pen.polygon([(round(16*(6.4 + .9*x)), round(16*(6.4 + .9*y)))
                     for x, y in outline(points)], fill=color)
    icon = image.resize((640, 640), Image.Resampling.LANCZOS)
    icon.save(assets / "jh_studio.png")
    icon.save(assets / "jh_studio.ico", sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])


if __name__ == "__main__":
    main()
