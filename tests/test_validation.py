"""Motor de validação determinístico: todas as regras e os estados de saída."""
from __future__ import annotations

import time

import pytest

from app.repositories import checkpoints_repo, files_repo, scenes_repo, versions_repo
from app.services import checkpoint_service, inventory_service, scene_service, validation_engine, version_service
from app.services.media import ffprobe_available


def _issues_by_rule(validation: dict) -> dict[str, list[dict]]:
    result: dict[str, list[dict]] = {}
    for issue in validation["issues"]:
        result.setdefault(issue["rule_code"], []).append(issue)
    return result


def _scene(code: str, start: float, end: float, chapter: str = "Capítulo", status: str = "planejada", **extra) -> dict:
    data = {"code": code, "title": "Cena " + code, "chapter": chapter, "start_seconds": start, "end_seconds": end, "status": status}
    data.update(extra)
    return data


def test_missing_file_hash_mismatch_and_duplicates(db, project_factory, tmp_path, write_file):
    folder = tmp_path / "arquivos_validacao"
    project = project_factory(folder=folder)
    pid = project["id"]
    write_file(folder, "bom.txt", b"bom")
    write_file(folder, "dup_a.txt", b"conteudo identico")
    write_file(folder, "dup_b.txt", b"conteudo identico")
    write_file(folder, "muda.txt", b"versao original")
    write_file(folder, "some.txt", b"vai sumir")
    inventory_service.scan_project(db, pid, calculate_hashes=True)
    time.sleep(0.02)
    write_file(folder, "muda.txt", b"versao modificada depois do hash")
    (folder / "some.txt").unlink()
    validation = validation_engine.validate_project(db, pid)
    issues = _issues_by_rule(validation)
    assert validation["status"] == "erro"
    assert [i["entity_label"] for i in issues["missing_file"]] == ["some.txt"]
    assert len(issues["file_hash_mismatch"]) == 1
    assert issues["file_hash_mismatch"][0]["entity_label"] == "muda.txt"
    assert "SHA-256 registrado" in issues["file_hash_mismatch"][0]["evidence"]
    assert issues["file_hash_mismatch"][0]["severity"] == "erro"
    assert len(issues["duplicate_files"]) == 1
    assert issues["duplicate_files"][0]["severity"] == "aviso"
    assert "dup_a.txt" in issues["duplicate_files"][0]["evidence"] and "dup_b.txt" in issues["duplicate_files"][0]["evidence"]
    assert validation["summary"]["errors"] == 2
    assert validation["summary"]["warnings"] == 1
    checks = {item["key"]: item for item in validation["checks"]}
    assert checks["arquivos_ausentes"]["state"] == "verificado"
    assert checks["hashes"]["state"] == "verificado"
    assert checks["duplicatas"]["state"] == "verificado"
    assert checks["midia"]["state"] == "sem_dados"
    # A validação não corrige o arquivo nem o banco.
    assert (folder / "muda.txt").read_bytes() == b"versao modificada depois do hash"
    assert files_repo.get_file_by_rel(db, pid, "some.txt")["available"] is True  # inventário só muda quando solicitado
    assert len(validation_engine.list_validations(db, pid)) == 1
    # Rodar de novo cria nova execução, sem sobrescrever a anterior.
    second = validation_engine.validate_project(db, pid)
    assert second["id"] != validation["id"]
    assert len(validation_engine.list_validations(db, pid)) == 2


def test_hash_mismatch_uses_real_content_not_only_dates(db, project_factory, tmp_path, write_file):
    folder = tmp_path / "hash_conteudo"
    project = project_factory(folder=folder)
    pid = project["id"]
    write_file(folder, "a.txt", b"abc")
    inventory_service.scan_project(db, pid, calculate_hashes=True)
    path = folder / "a.txt"
    stat = path.stat()
    write_file(folder, "a.txt", b"xyz")  # mesmo tamanho
    import os

    os.utime(path, (stat.st_atime, stat.st_mtime))  # mesma data de modificação
    validation = validation_engine.validate_project(db, pid)
    issues = _issues_by_rule(validation)
    assert len(issues["file_hash_mismatch"]) == 1


def test_scene_rules_gap_overlap_invalid_beyond_and_completed(db, project_factory):
    project = project_factory("Regras de Cenas", planned_duration_seconds=120)
    pid = project["id"]
    for scene in [
        _scene("C01", 0, 30, "Contínuo"),
        _scene("C02", 35, 60, "Contínuo"),
        _scene("C03", 55, 80, "Contínuo"),
        _scene("C04", 80, 90, "Contínuo", status="concluida"),
        _scene("C05", 100, 130, "Contínuo"),
        # Sequência sem cobertura contínua: lacunas e sobreposições são intencionais e não geram alertas.
        _scene("L01", 0, 10, "Livre"),
        _scene("L02", 30, 40, "Livre"),
        _scene("L03", 35, 50, "Livre"),
        # Cobertura contínua com sobreposição explicitamente permitida.
        _scene("S01", 0, 10, "Sobreposto"),
        _scene("S02", 5, 15, "Sobreposto"),
    ]:
        scene_service.create_scene(db, pid, scene)
    # Cena com intervalo inválido inserida diretamente para simular um registro legado corrompido.
    scenes_repo.create_scene(
        db, pid,
        {"code": "X01", "title": "Intervalo inválido", "chapter": "Livre", "start_seconds": 40, "end_seconds": 40,
         "technique": "", "narrative_excerpt": "", "status": "planejada", "notes": ""},
    )
    db.commit()
    scene_service.update_sequences(
        db, pid,
        {"sequences": [
            {"name": "Contínuo", "continuous": True, "allow_overlaps": False},
            {"name": "Livre", "continuous": False, "allow_overlaps": False},
            {"name": "Sobreposto", "continuous": True, "allow_overlaps": True},
        ]},
    )
    validation = validation_engine.validate_project(db, pid)
    issues = _issues_by_rule(validation)
    assert validation["status"] == "erro"
    assert [i["entity_label"] for i in issues["invalid_scene_interval"]] == ["X01"]
    assert [i["entity_label"] for i in issues["scene_overlap"]] == ["C03"]
    assert sorted(i["entity_label"] for i in issues["sequence_gap"]) == ["C02", "C05"]
    assert [i["entity_label"] for i in issues["scene_beyond_planned"]] == ["C05"]
    assert [i["entity_label"] for i in issues["completed_scene_without_files"]] == ["C04"]
    # Sequência "Livre" e sobreposição permitida não aparecem como defeito.
    for rule in ("invalid_scene_interval", "scene_overlap", "sequence_gap", "scene_beyond_planned", "completed_scene_without_files"):
        labels = {issue["entity_label"] for issue in issues.get(rule, [])}
        assert not ({"L02", "L03", "S01", "S02"} & labels), (rule, labels)
    overlap = issues["scene_overlap"][0]
    assert overlap["severity"] == "erro"
    assert "5.000s" in overlap["description"]
    assert "C02" in overlap["evidence"] and "C03" in overlap["evidence"]
    assert overlap["suggested_action"]
    gap = issues["sequence_gap"][0]
    assert gap["severity"] == "aviso"
    assert "5.000s" in gap["description"]
    beyond = issues["scene_beyond_planned"][0]
    assert "10.000s" in beyond["description"]
    checks = {item["key"]: item for item in validation["checks"]}
    assert checks["sobreposicoes_lacunas"]["state"] == "verificado"
    assert "2 sequência(s)" in checks["sobreposicoes_lacunas"]["note"]
    assert checks["duracao_prevista"]["state"] == "verificado"
    assert validation["summary"]["errors"] == 4
    assert validation["summary"]["warnings"] == 2


def test_completed_scene_with_missing_linked_file_is_not_also_no_file(db, project_factory, tmp_path, write_file):
    folder = tmp_path / "concluida"
    project = project_factory(folder=folder)
    pid = project["id"]
    write_file(folder, "final.txt", b"final")
    inventory_service.scan_project(db, pid)
    file = files_repo.list_files(db, pid)[0]
    scene_service.create_scene(db, pid, _scene("C01", 0, 10, status="concluida", file_ids=[file["id"]]))
    (folder / "final.txt").unlink()
    issues = _issues_by_rule(validation_engine.validate_project(db, pid))
    assert len(issues["missing_file"]) == 1
    assert "completed_scene_without_files" not in issues


def test_checkpoint_missing_reference_and_integrity_after_removal(db, project_factory, tmp_path, write_file):
    folder = tmp_path / "checkpoint_validacao"
    project = project_factory(folder=folder)
    pid = project["id"]
    write_file(folder, "base.txt", b"arquivo base")
    inventory_service.scan_project(db, pid, calculate_hashes=True)
    file = files_repo.list_files(db, pid)[0]
    version = version_service.create_version(db, pid, {"name": "v1", "file_ids": [file["id"]]})
    checkpoint = checkpoint_service.create_checkpoint(db, pid, {"name": "CP1", "version_id": version["id"]})
    intact = validation_engine.validate_project(db, pid)
    assert "checkpoint_missing_file" not in _issues_by_rule(intact)
    (folder / "base.txt").unlink()
    validation = validation_engine.validate_project(db, pid)
    issues = _issues_by_rule(validation)
    assert len(issues["checkpoint_missing_file"]) == 1
    assert issues["checkpoint_missing_file"][0]["entity_label"] == "CP1"
    assert issues["checkpoint_missing_file"][0]["severity"] == "erro"
    assert len(issues["missing_file"]) == 1
    checks = {item["key"]: item for item in validation["checks"]}
    assert checks["checkpoints"]["state"] == "verificado"
    assert checks["checkpoints"]["findings"] == 1
    # Checkpoint pode ser verificado diretamente e relata o ausente.
    verification = checkpoint_service.verify_checkpoint(db, pid, checkpoint["id"])["verification"]
    assert verification["overall"] == "falha"
    assert verification["counts"]["ausente"] == 1


def test_media_fps_mismatch_and_no_false_positive(db, project_factory, tmp_path, write_file):
    if not ffprobe_available():
        pytest.skip("FFprobe indisponível neste ambiente.")
    folder = tmp_path / "midia"
    project = project_factory(folder=folder, fps=30, planned_duration_seconds=60)
    pid = project["id"]
    write_file(folder, "video.mp4", b"arquivo cenico")
    inventory_service.scan_project(db, pid)
    file = files_repo.list_files(db, pid)[0]
    scene_service.create_scene(db, pid, _scene("C01", 0, 10, status="concluida", file_ids=[file["id"]]))
    # Sem fps medido, a regra fica sem dados (não inventa alerta).
    no_meta = validation_engine.validate_project(db, pid)
    assert "media_fps_mismatch" not in _issues_by_rule(no_meta)
    assert {c["key"]: c["state"] for c in no_meta["checks"]}["midia"] == "sem_dados"
    db.execute("UPDATE files SET fps = ? WHERE id = ?", (24.0, file["id"]))
    db.commit()
    validation = validation_engine.validate_project(db, pid)
    issues = _issues_by_rule(validation)
    assert len(issues["media_fps_mismatch"]) == 1
    assert issues["media_fps_mismatch"][0]["severity"] == "aviso"
    assert "24 fps" in issues["media_fps_mismatch"][0]["description"]
    assert validation["status"] == "aviso"
    assert {c["key"]: c["state"] for c in validation["checks"]}["midia"] == "verificado"
    # Ajustando o FPS do arquivo para o esperado, o aviso desaparece.
    db.execute("UPDATE files SET fps = 30.0 WHERE id = ?", (file["id"],))
    db.commit()
    clean = validation_engine.validate_project(db, pid)
    assert "media_fps_mismatch" not in _issues_by_rule(clean)
    assert clean["status"] == "aprovado"


def test_empty_project_is_not_verified_and_clean_project_is_approved(db, project_factory):
    empty_project = project_factory("Vazio", folder=None)
    # project_factory cria uma pasta vazia; removemos a pasta para representar projeto sem dados.
    db.execute("UPDATE projects SET folder_path = NULL WHERE id = ?", (empty_project["id"],))
    db.commit()
    validation = validation_engine.validate_project(db, empty_project["id"])
    assert validation["status"] == "nao_verificado"
    assert validation["issues"] == []
    assert all(item["state"] == "sem_dados" for item in validation["checks"])

    clean_project = project_factory("Limpo")
    scene_service.create_scene(db, clean_project["id"], _scene("C01", 0, 10))
    approved = validation_engine.validate_project(db, clean_project["id"])
    assert approved["status"] == "aprovado"
    assert approved["issues"] == []
    assert approved["summary"]["checks_verified"] >= 1


def test_missing_project_folder_is_reported_as_error_when_files_exist(db, project_factory, tmp_path, write_file):
    folder = tmp_path / "pasta_que_some"
    project = project_factory(folder=folder)
    pid = project["id"]
    write_file(folder, "a.txt", b"a")
    inventory_service.scan_project(db, pid)
    folder.rename(tmp_path / "pasta_renomeada")
    validation = validation_engine.validate_project(db, pid)
    issues = _issues_by_rule(validation)
    assert len(issues["project_folder_unavailable"]) == 1
    checks = {item["key"]: item["state"] for item in validation["checks"]}
    assert checks["arquivos_ausentes"] == "nao_verificado"
    assert validation["summary"]["checks_not_verified"] >= 1
