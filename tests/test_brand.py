"""Verifica a consistência da marca distribuída entre as superfícies."""
from pathlib import Path
from xml.etree import ElementTree as ET

from scripts.gerar_icone import svg


def test_monograma(client):
    root = Path(__file__).resolve().parents[1]
    mark = (root / "app/templates/monograma.svg").read_text(encoding="utf-8")
    assert mark == svg()
    favicon = client.get("/static/favicon.svg")
    assert favicon.status_code == 200 and favicon.get_data(as_text=True) == svg(True)
    assert len(ET.fromstring(mark).findall("{*}path")) == 4
    assert client.get("/?abertura=1").get_data(as_text=True).count("monogram-play") == 2
    assert "monogram-play" in client.get("/inexistente").get_data(as_text=True)
    header = (root / "packaging/assets/jh_studio.ico").read_bytes()
    assert header[:6] == bytes([0, 0, 1, 0, 7, 0])
    assert {header[6 + 16*i] or 256 for i in range(7)} == {16, 24, 32, 48, 64, 128, 256}
