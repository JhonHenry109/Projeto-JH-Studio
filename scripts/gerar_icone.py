"""Gera a claquete do Studio sem ler imagens externas."""
from pathlib import Path

from PIL import Image, ImageDraw

if __name__ == "__main__":
    path = Path(__file__).resolve().parents[1] / "packaging" / "assets"
    path.mkdir(parents=True, exist_ok=True)
    art = Image.new("RGBA", (640, 640))
    pen = ImageDraw.Draw(art)
    pen.rounded_rectangle((6, 6, 634, 634), radius=142, fill="#1d1b27")
    pen.polygon([(72, 142), (536, 62), (558, 170), (94, 244)], fill="#b49aff")
    for i in (0, 1, 2):
        x, y = 132 + i * 127, 132 - i * 22
        pen.line([(x,y),(x+69,y+95)],fill="#29243a",width=44)
    pen.rounded_rectangle((92, 272, 558, 578), radius=54, fill="#eee9ff")
    pen.polygon([(253,328),(253,520),(428,424)],fill="#262132")
    art.save(path / "jh_studio.png")
    art.save(path / "jh_studio.ico", sizes=[(n,n) for n in (16,24,32,48,64,128,256)])
