"""Renderizações: registro manual, estados, inspeção técnica e segurança de caminhos."""
from __future__ import annotations

import math
import struct
import wave

import pytest

from app.errors import ValidationError
from app.services import render_service, scene_service
from app.services.media import ffprobe_available


def make_wav(path, seconds: float = 1.0, frequency: int = 440) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rate = 8000
    frames = int(rate * seconds)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        data = b"".join(
            struct.pack("<h", int(8000 * math.sin(2 * math.pi * frequency * i / rate)))
            for i in range(frames)
        )
        handle.writeframes(data)


def _render_payload(scene_id=None, **overrides):
    data = {
        "scene_id": scene_id,
        "output_rel_path": "saida/render.wav",
        "tool": "FFmpeg (teste)",
        "status": "concluida",
        "started_at": "2026-12-20T10:00:00Z",
        "finished_at": "2026-12-20T10:05:00Z",
        "reported_duration_seconds": 1.0,
        "notes": "Render de teste.",
    }
    data.update(overrides)
    return data


def test_render_lifecycle_inspection_and_manual_states(db, project_factory, tmp_path):
    if not ffprobe_available():
        pytest.skip("FFprobe indisponível neste ambiente.")
    folder = tmp_path / "renders"
    project = project_factory(folder=folder, planned_duration_seconds=60)
    pid = project["id"]
    make_wav(folder / "saida" / "render.wav", 1.0)
    scene = scene_service.create_scene(db, pid, {"code": "C01", "title": "Cena", "chapter": "Cap", "start_seconds": 0, "end_seconds": 10})
    render = render_service.create_render(db, pid, _render_payload(scene["id"]))
    assert render["status"] == "concluida"
    assert render["status_label"] == "Concluída"
    assert render["scene_code"] == "C01"
    assert render["inspection_status"] == "aprovado"
    assert render["inspection_label"] == "Aprovado"
    assert render["inspection"]["duracao_medida_segundos"] == pytest.approx(1.0, abs=0.05)
    assert render["inspection"]["diferenca_segundos"] <= 0.5
    assert render["inspected_at"]
    assert render["inspection"]["media"]["has_audio"] is True
    # Atualização manual de estado; a inspeção é refeita.
    updated = render_service.update_render_status(db, pid, render["id"], {"status": "em_andamento"})
    assert updated["status"] == "em_andamento"
    assert updated["inspection_status"] == "aprovado"
    # Duração informada muito diferente → divergente.
    divergent = render_service.update_render(db, pid, render["id"], {"reported_duration_seconds": 5.0, "status": "concluida"})
    assert divergent["inspection_status"] == "divergente"
    assert divergent["inspection"]["diferenca_segundos"] == pytest.approx(4.0, abs=0.05)
    # Reinspeção explícita funciona e persiste.
    reinspected = render_service.inspect_render(db, pid, render["id"])
    assert reinspected["inspection_status"] == "divergente"
    # Arquivo ausente → ausente.
    missing = render_service.create_render(db, pid, _render_payload(None, output_rel_path="saida/nao_existe.mp4", status="falhou"))
    assert missing["inspection_status"] == "ausente"
    assert "não encontrado" in missing["inspection"]["mensagem"]
    # Sem arquivo de saída → não verificado.
    planned = render_service.create_render(db, pid, _render_payload(None, output_rel_path="", status="planejada", started_at=None, finished_at=None, reported_duration_seconds=None))
    assert planned["inspection_status"] == "nao_verificado"
    assert "Nenhum arquivo de saída" in planned["inspection"]["mensagem"]
    all_renders = render_service.list_renders(db, pid)
    assert len(all_renders) == 3
    render_service.delete_render(db, pid, planned["id"])
    assert len(render_service.list_renders(db, pid)) == 2


def test_render_validation_and_security(db, project_factory, tmp_path):
    folder = tmp_path / "renders_seguranca"
    project = project_factory(folder=folder)
    other = project_factory("Outro", folder=tmp_path / "outro_render")
    pid = project["id"]
    other_scene = scene_service.create_scene(db, other["id"], {"code": "X01", "title": "Outra", "start_seconds": 0, "end_seconds": 5})
    with pytest.raises(ValidationError):
        render_service.create_render(db, pid, _render_payload(None, output_rel_path="../fora.wav"))
    with pytest.raises(ValidationError):
        render_service.create_render(db, pid, _render_payload(None, output_rel_path="C:\\Windows\\system32\\x.mp4"))
    with pytest.raises(ValidationError):
        render_service.create_render(db, pid, _render_payload(None, output_rel_path="/etc/passwd"))
    with pytest.raises(ValidationError):
        render_service.create_render(db, pid, _render_payload(other_scene["id"]))
    with pytest.raises(ValidationError):
        render_service.create_render(db, pid, _render_payload(None, started_at="2026-12-20T11:00:00Z", finished_at="2026-12-20T10:00:00Z"))
    with pytest.raises(ValidationError):
        render_service.create_render(db, pid, _render_payload(None, status="renderizando"))
    with pytest.raises(ValidationError):
        render_service.create_render(db, pid, _render_payload(None, started_at="data-ruim"))
    with pytest.raises(ValidationError):
        render_service.create_render(db, pid, _render_payload(None, reported_duration_seconds=-1))
    # Caminho com ".." interno também é rejeitado.
    with pytest.raises(ValidationError):
        render_service.create_render(db, pid, _render_payload(None, output_rel_path="saida/../segredo.wav"))


def test_render_without_ffprobe_reports_not_verified(app, db, project_factory, tmp_path, monkeypatch):
    folder = tmp_path / "renders_sem_ffprobe"
    project = project_factory(folder=folder)
    (folder / "saida").mkdir()
    (folder / "saida" / "render.bin").write_bytes(b"nao e midia")
    monkeypatch.setitem(app.config, "FFPROBE_BINARY", "ffprobe-inexistente-jh-studio")
    render = render_service.create_render(db, project["id"], _render_payload(None, output_rel_path="saida/render.bin", status="concluida"))
    assert render["inspection_status"] == "nao_verificado"
    assert "FFprobe indisponível" in render["inspection"]["mensagem"]
