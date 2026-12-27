"""Cenas, sequências, filtros, estados e importação de roteiros/SRT."""
from __future__ import annotations

import pytest

from app.errors import ConflictError, ValidationError
from app.repositories import scenes_repo
from app.services import scene_service, script_service
from app.services.progress import calculate_progress


def _scene(code: str, **overrides) -> dict:
    data = {
        "code": code,
        "title": "Cena " + code,
        "chapter": "Capítulo 1",
        "start_seconds": 0,
        "end_seconds": 10,
        "status": "planejada",
    }
    data.update(overrides)
    return data


def test_scene_crud_status_and_duration(db, project_factory):
    project = project_factory()
    created = scene_service.create_scene(
        db, project["id"],
        _scene("c01", title="Abertura", chapter="Capítulo 1", start_seconds=0, end_seconds=12.5,
               description="Descrição", technique="Animação 2D", narrative_excerpt="Era uma vez.", notes="Nota"),
    )
    assert created["code"] == "C01"  # normalizado para maiúsculas
    assert created["duration_seconds"] == 12.5
    assert created["status"] == "planejada"
    updated = scene_service.update_scene(
        db, project["id"], created["id"],
        {"title": "Abertura revisada", "status": "em_producao", "end_seconds": 20},
    )
    assert updated["title"] == "Abertura revisada"
    assert updated["status"] == "em_producao"
    assert updated["duration_seconds"] == 20
    changed = scene_service.update_scene_status(db, project["id"], created["id"], {"status": "concluida"})
    assert changed["status"] == "concluida"
    scene_service.delete_scene(db, project["id"], created["id"])
    with pytest.raises(Exception):
        scene_service.get_scene_detail(db, project["id"], created["id"])


def test_scene_validation_rules(db, project_factory):
    project = project_factory()
    pid = project["id"]
    for bad in [
        _scene("C01", end_seconds=0),
        _scene("C01", start_seconds=10, end_seconds=5),
        _scene("C01", start_seconds=-1, end_seconds=5),
        _scene("C01", start_seconds="abc"),
        _scene("C01", end_seconds=float("nan")),
        _scene("C01", status="inexistente"),
        _scene("!!", title="Código inválido"),
        _scene("C01", title=""),
    ]:
        with pytest.raises(ValidationError):
            scene_service.create_scene(db, pid, bad)
    scene_service.create_scene(db, pid, _scene("C01", end_seconds=5))
    with pytest.raises(ConflictError):
        scene_service.create_scene(db, pid, _scene("C01", start_seconds=10, end_seconds=20))
    with pytest.raises(ValidationError):
        scene_service.update_sequences(db, pid, {"sequences": [{"name": "Não existe", "continuous": True, "allow_overlaps": False}]})
    with pytest.raises(ValidationError):
        scene_service.update_sequences(db, pid, {"sequences": [{"name": "Capítulo 1", "continuous": False, "allow_overlaps": True}]})


def test_scene_filters_search_and_sort(db, project_factory):
    project = project_factory()
    pid = project["id"]
    scene_service.create_scene(db, pid, _scene("C03", title="Corredor", chapter="Capítulo 2", start_seconds=30, end_seconds=40, status="concluida", narrative_excerpt="poeira"))
    scene_service.create_scene(db, pid, _scene("C01", title="Sótão", chapter="Capítulo 1", start_seconds=0, end_seconds=10, status="planejada"))
    scene_service.create_scene(db, pid, _scene("C02", title="Projeção", chapter="Capítulo 1", start_seconds=10, end_seconds=20, status="em_producao", description="luz tremula"))
    assert [s["code"] for s in scene_service.list_scenes(db, pid)] == ["C01", "C02", "C03"]
    assert [s["code"] for s in scene_service.list_scenes(db, pid, {"sort": "code", "order": "desc"})] == ["C03", "C02", "C01"]
    assert [s["code"] for s in scene_service.list_scenes(db, pid, {"status": "em_producao"})] == ["C02"]
    assert [s["code"] for s in scene_service.list_scenes(db, pid, {"chapter": "Capítulo 2"})] == ["C03"]
    assert [s["code"] for s in scene_service.list_scenes(db, pid, {"q": "luz"})] == ["C02"]
    assert [s["code"] for s in scene_service.list_scenes(db, pid, {"q": "poeira"})] == ["C03"]
    assert [s["code"] for s in scene_service.list_scenes(db, pid, {"q": "%"})] == []
    with pytest.raises(ValidationError):
        scene_service.list_scenes(db, pid, {"status": "hack"})


def test_scene_file_associations_can_be_added_and_removed(db, project_factory, tmp_path, write_file):
    folder = tmp_path / "associacoes"
    project = project_factory(folder=folder)
    write_file(folder, "cena.mp4", b"video")
    from app.services import inventory_service

    inventory_service.scan_project(db, project["id"], calculate_hashes=True)
    file = inventory_service.files_repo.list_files(db, project["id"])[0]
    scene = scene_service.create_scene(db, project["id"], _scene("C01", file_ids=[file["id"]]))
    assert scene["file_ids"] == [file["id"]]
    assert scene["file_count"] == 1
    updated = scene_service.update_scene(db, project["id"], scene["id"], {"file_ids": []})
    assert updated["file_ids"] == []
    with pytest.raises(ValidationError):
        scene_service.update_scene(db, project["id"], scene["id"], {"file_ids": [99999]})


def test_sequences_are_created_and_configured(db, project_factory):
    project = project_factory()
    pid = project["id"]
    scene_service.create_scene(db, pid, _scene("C01", chapter="Capítulo 1"))
    scene_service.create_scene(db, pid, _scene("C02", chapter="Capítulo 2", start_seconds=20, end_seconds=30))
    sequences = scene_service.list_sequences(db, pid)
    assert {item["name"]: item["continuous"] for item in sequences} == {"Capítulo 1": False, "Capítulo 2": False}
    updated = scene_service.update_sequences(
        db, pid,
        {"sequences": [
            {"name": "Capítulo 1", "continuous": True, "allow_overlaps": False},
            {"name": "Capítulo 2", "continuous": True, "allow_overlaps": True},
        ]},
    )
    by_name = {item["name"]: item for item in updated}
    assert by_name["Capítulo 1"]["continuous"] is True
    assert by_name["Capítulo 2"]["allow_overlaps"] is True


SRT_SAMPLE = """1
00:00:01,000 --> 00:00:03,500
Primeira fala

2
00:00:04,000 --> 00:00:06,250
Segunda fala
com duas linhas

bloco inválido sem tempo
"""


def test_parse_srt_extracts_blocks_with_times():
    blocks = script_service.parse_srt(SRT_SAMPLE)
    assert len(blocks) == 2
    assert blocks[0]["start_seconds"] == 1.0
    assert blocks[0]["end_seconds"] == 3.5
    assert blocks[0]["start_label"] == "00:00:01,000"
    assert blocks[0]["text"] == "Primeira fala"
    assert blocks[1]["text"] == "Segunda fala\ncom duas linhas"
    assert blocks[1]["index"] == 2


def test_import_srt_txt_md_does_not_create_scenes(db, project_factory):
    project = project_factory()
    pid = project["id"]
    srt = script_service.import_script(db, pid, "legenda.srt", SRT_SAMPLE.encode("utf-8"))
    assert srt["kind"] == "srt"
    assert len(srt["blocks"]) == 2
    txt = script_service.import_script(db, pid, "roteiro.txt", "Parágrafo um.\n\nParágrafo dois.".encode("utf-8"))
    assert txt["kind"] == "txt"
    assert len(txt["blocks"]) == 2
    assert txt["blocks"][0]["start_seconds"] is None
    md = script_service.import_script(db, pid, "roteiro.md", "# Título\n\nPrimeiro parágrafo.\n\n## Cena 2\n\nSegundo parágrafo.".encode("utf-8"))
    assert md["kind"] == "md"
    assert len(md["blocks"]) == 4  # cada parágrafo separado por linha em branco vira um bloco de referência
    # Importar é apenas referência: nenhuma cena foi criada.
    assert scenes_repo.all_scenes(db, pid) == []
    listed = script_service.list_scripts(db, pid)
    assert len(listed) == 3
    assert "content" not in listed[0]
    script_service.delete_script(db, pid, txt["id"])
    assert len(script_service.list_scripts(db, pid)) == 2


def test_import_rejects_bad_formats_empty_and_invalid_content(db, project_factory):
    project = project_factory()
    pid = project["id"]
    with pytest.raises(ValidationError):
        script_service.import_script(db, pid, "roteiro.exe", b"conteudo")
    with pytest.raises(ValidationError):
        script_service.import_script(db, pid, "vazio.txt", b"")
    with pytest.raises(ValidationError):
        script_service.import_script(db, pid, "sem_tempo.srt", b"bloco invalido sem nenhuma marcacao de tempo\n")
    with pytest.raises(ValidationError):
        script_service.import_script(db, pid, "grande.txt", b"a" * (70 * 1024))
    with pytest.raises(ValidationError):
        script_service.import_script(db, pid, "../fora.txt", b"texto")


def test_import_api_multipart_and_csrf(api, db, project_factory):
    project = project_factory()
    pid = project["id"]
    import io

    response = api["client"].post(
        f"/api/projects/{pid}/scripts/import",
        data={"file": (io.BytesIO(SRT_SAMPLE.encode("utf-8")), "legenda.srt")},
        headers=api["headers"],
        content_type="multipart/form-data",
    )
    assert response.status_code == 201
    data = response.get_json()
    assert len(data["blocks"]) == 2
    assert scenes_repo.all_scenes(db, pid) == []
    response = api["client"].post(
        f"/api/projects/{pid}/scripts/import",
        data={"file": (io.BytesIO(b"x"), "script.sh")},
        headers=api["headers"],
        content_type="multipart/form-data",
    )
    assert response.status_code == 400


def test_progress_by_scenes_and_temporal_union():
    scenes = [
        {"status": "concluida", "start_seconds": 0, "end_seconds": 10},
        {"status": "planejada", "start_seconds": 8, "end_seconds": 20},  # sobreposição não conta duas vezes
        {"status": "concluida", "start_seconds": 25, "end_seconds": 35},
        {"status": "planejada", "start_seconds": 40, "end_seconds": 40},  # inválida
        {"status": "em_producao", "start_seconds": 100, "end_seconds": 130},  # além do planejado
    ]
    progress = calculate_progress(scenes, 120)
    assert progress["total_scenes"] == 5
    assert progress["completed_scenes"] == 2
    assert progress["percent_by_scenes"] == 40.0
    assert progress["valid_interval_scenes"] == 4
    assert progress["invalid_interval_scenes"] == 1
    # União: [0,20] + [25,35] + [100,120] = 20 + 10 + 20 = 50 s
    assert progress["covered_seconds"] == 50
    assert progress["temporal_percent"] == 41.7
    no_plan = calculate_progress(scenes, None)
    assert no_plan["temporal_percent"] is None
    # Sem limite planejado: [0,20] + [25,35] + [100,130] = 60 s
    assert no_plan["covered_seconds"] == 60
    empty = calculate_progress([], 120)
    assert empty["percent_by_scenes"] is None
    assert empty["temporal_percent"] is None
    only_invalid = calculate_progress([{"status": "planejada", "start_seconds": 5, "end_seconds": 5}], 60)
    assert only_invalid["temporal_percent"] is None
