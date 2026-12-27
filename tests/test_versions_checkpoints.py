"""Versões, hashes por versão e checkpoints com verificação posterior."""
from __future__ import annotations

import time

import pytest

from app.errors import ConflictError, ValidationError
from app.repositories import checkpoints_repo, files_repo, versions_repo
from app.services import checkpoint_service, inventory_service, scene_service, validation_engine, version_service


def _setup_version(db, project_factory, tmp_path, write_file, *, hashes: bool = True):
    folder = tmp_path / "versao_projeto"
    project = project_factory(folder=folder)
    pid = project["id"]
    write_file(folder, "a.txt", b"arquivo a")
    write_file(folder, "b.txt", b"arquivo b")
    write_file(folder, "sem_hash.txt", b"arquivo c")
    inventory_service.scan_project(db, pid)
    files = {item["rel_path"]: item for item in files_repo.list_files(db, pid)}
    if hashes:
        inventory_service.hash_project_files(db, pid, file_ids=[files["a.txt"]["id"], files["b.txt"]["id"]])
    files = {item["rel_path"]: item for item in files_repo.list_files(db, pid)}
    return project, folder, files


def test_version_registers_files_and_hashes_and_is_not_overwritten(db, project_factory, tmp_path, write_file):
    project, _folder, files = _setup_version(db, project_factory, tmp_path, write_file)
    pid = project["id"]
    version = version_service.create_version(
        db, pid,
        {"name": "v0.1 — Base", "version_date": "2026-12-01", "status": "em_revisao",
         "description": "Primeira base", "changes": "Adiciona A e B", "notes": "Nota",
         "file_ids": [files["a.txt"]["id"], files["b.txt"]["id"], files["sem_hash.txt"]["id"]]},
    )
    assert version["name"] == "v0.1 — Base"
    assert version["file_count"] == 3
    assert version["hashed_count"] == 2
    by_path = {item["rel_path"]: item for item in version["files"]}
    assert by_path["a.txt"]["sha256"] == files["a.txt"]["sha256"]
    assert by_path["sem_hash.txt"]["sha256"] is None
    assert by_path["a.txt"]["size_bytes"] == len(b"arquivo a")
    # Versões com o mesmo nome não podem sobrescrever a existente.
    with pytest.raises(ConflictError):
        version_service.create_version(db, pid, {"name": "v0.1 — Base", "file_ids": []})
    with pytest.raises(ConflictError):
        version_service.update_version(db, pid, version["id"], {"name": "v0.1 — Outro nome"})
    # Metadados podem ser atualizados, mas os arquivos/hashes da versão permanecem.
    updated = version_service.update_version(db, pid, version["id"], {"status": "aprovada", "notes": "Revisada"})
    assert updated["status"] == "aprovada"
    assert updated["notes"] == "Revisada"
    assert updated["hashed_count"] == 2
    assert len(versions_repo.get_version_files(db, version["id"])) == 3
    # O hash da versão continua sendo o snapshot, mesmo que o inventário mude depois.
    time.sleep(0.02)
    (_folder / "a.txt").write_bytes(b"arquivo a alterado")
    inventory_service.hash_project_files(db, pid, file_ids=[files["a.txt"]["id"]])
    new_hash = files_repo.get_file_by_rel(db, pid, "a.txt")["sha256"]
    assert new_hash != files["a.txt"]["sha256"]
    snapshot = {item["rel_path"]: item for item in version_service.get_version_detail(db, pid, version["id"])["files"]}
    assert snapshot["a.txt"]["sha256"] == files["a.txt"]["sha256"]
    # Validação detecta que o arquivo mudou em relação ao hash registrado na versão.
    validation = validation_engine.validate_project(db, pid)
    version_issue = [
        issue for issue in validation["issues"]
        if issue["rule_code"] == "file_hash_mismatch" and issue["entity_type"] == "version"
    ]
    assert len(version_issue) == 1
    assert "v0.1 — Base" in version_issue[0]["entity_label"]


def test_version_validation_rejects_bad_inputs_and_foreign_files(db, project_factory, tmp_path, write_file):
    project, _folder, files = _setup_version(db, project_factory, tmp_path, write_file)
    other = project_factory("Outro Projeto", folder=tmp_path / "outro")
    with pytest.raises(ValidationError):
        version_service.create_version(db, project["id"], {"name": "", "file_ids": []})
    with pytest.raises(ValidationError):
        version_service.create_version(db, project["id"], {"name": "v1", "version_date": "data-invalida", "file_ids": []})
    with pytest.raises(ValidationError):
        version_service.create_version(db, project["id"], {"name": "v1", "file_ids": [99999]})
    with pytest.raises(ValidationError):
        version_service.create_version(db, other["id"], {"name": "v1", "file_ids": [files["a.txt"]["id"]]})
    empty = version_service.create_version(db, project["id"], {"name": "v1 sem arquivos"})
    assert empty["file_count"] == 0 and empty["hashed_count"] == 0


def test_checkpoint_snapshot_manifest_and_verification_lifecycle(db, project_factory, tmp_path, write_file):
    project, folder, files = _setup_version(db, project_factory, tmp_path, write_file)
    pid = project["id"]
    scene_a = scene_service.create_scene(db, pid, {"code": "C01", "title": "Planejada", "chapter": "Cap", "start_seconds": 0, "end_seconds": 10})
    scene_service.create_scene(db, pid, {"code": "C02", "title": "Em produção", "chapter": "Cap", "start_seconds": 10, "end_seconds": 20, "status": "em_producao"})
    version = version_service.create_version(
        db, pid, {"name": "v1", "status": "em_revisao", "file_ids": [files["a.txt"]["id"], files["b.txt"]["id"], files["sem_hash.txt"]["id"]]}
    )
    checkpoint = checkpoint_service.create_checkpoint(
        db, pid, {"name": "CP-001", "version_id": version["id"], "notes": "Marco de teste"}
    )
    assert checkpoint["version_id"] == version["id"]
    assert checkpoint["version_name"] == "v1"
    assert checkpoint["file_count"] == 3
    assert checkpoint["hashed_count"] == 2
    assert checkpoint["last_verification"] is None
    progress = checkpoint["progress"]
    assert progress["total_scenes"] == 2 and progress["completed_scenes"] == 0
    assert progress["percent_by_scenes"] == 0.0
    assert len(checkpoint["scene_snapshot"]) == 2
    snapshot_by_code = {item["code"]: item for item in checkpoint["scene_snapshot"]}
    assert snapshot_by_code["C02"]["status"] == "em_producao"
    assert any("C01" in item for item in checkpoint["pending"])
    assert any("C02" in item for item in checkpoint["pending"])
    manifest = {item["rel_path"]: item for item in checkpoint["files"]}
    assert manifest["a.txt"]["sha256"] == files["a.txt"]["sha256"]
    assert manifest["sem_hash.txt"]["sha256"] is None
    assert manifest["a.txt"]["file_id"] == files["a.txt"]["id"]
    # Versão não muda ao criar checkpoint.
    version_after = version_service.get_version_detail(db, pid, version["id"])
    assert version_after["file_count"] == 3

    # 1) Verificação inicial: A e B íntegros; C sem hash → resultado parcial.
    first = checkpoint_service.verify_checkpoint(db, pid, checkpoint["id"])["verification"]
    assert first["overall"] == "parcial"
    assert first["counts"]["integro"] == 2
    assert first["counts"]["sem_hash"] == 1
    statuses = {item["rel_path"]: item["status"] for item in first["files"]}
    assert statuses == {"a.txt": "integro", "b.txt": "integro", "sem_hash.txt": "sem_hash"}

    # 2) Alterar A e registrar hash novo no inventário: checkpoint continua detectando alteração.
    time.sleep(0.02)
    (folder / "a.txt").write_bytes(b"conteudo modificado")
    inventory_service.hash_project_files(db, pid, file_ids=[files["a.txt"]["id"]])
    second = checkpoint_service.verify_checkpoint(db, pid, checkpoint["id"])["verification"]
    assert second["overall"] == "falha"
    assert second["counts"]["alterado"] == 1
    assert second["counts"]["integro"] == 1
    assert second["counts"]["sem_hash"] == 1
    # 3) Remover B: passa a contar como ausente; manifesto original permanece intacto.
    (folder / "b.txt").unlink()
    third = checkpoint_service.verify_checkpoint(db, pid, checkpoint["id"])["verification"]
    assert third["overall"] == "falha"
    assert third["counts"]["ausente"] == 1
    assert third["counts"]["alterado"] == 1
    stored = checkpoint_service.get_checkpoint_detail(db, pid, checkpoint["id"])
    stored_manifest = {item["rel_path"]: item for item in stored["files"]}
    assert stored_manifest["b.txt"]["sha256"] == files["b.txt"]["sha256"]
    assert stored["last_verification"]["overall"] == "falha"
    assert stored["last_verified_at"]
    # A verificação não recria nem restaura arquivos.
    assert not (folder / "b.txt").exists()
    assert (folder / "a.txt").read_bytes() == b"conteudo modificado"


def test_checkpoint_integro_with_all_hashes_and_custom_manifest(db, project_factory, tmp_path, write_file):
    project, folder, files = _setup_version(db, project_factory, tmp_path, write_file)
    pid = project["id"]
    version = version_service.create_version(db, pid, {"name": "v1", "file_ids": [files["a.txt"]["id"], files["b.txt"]["id"]]})
    checkpoint = checkpoint_service.create_checkpoint(db, pid, {"name": "CP íntegro", "version_id": version["id"]})
    verification = checkpoint_service.verify_checkpoint(db, pid, checkpoint["id"])["verification"]
    assert verification["overall"] == "integro"
    assert verification["counts"]["integro"] == 2 and verification["counts"]["ausente"] == 0
    # Manifesto explícito pode incluir outro arquivo do projeto, sem hash → parcial.
    custom = checkpoint_service.create_checkpoint(
        db, pid, {"name": "CP custom", "version_id": version["id"], "file_ids": [files["sem_hash.txt"]["id"]]}
    )
    assert custom["file_count"] == 1 and custom["hashed_count"] == 0
    custom_verification = checkpoint_service.verify_checkpoint(db, pid, custom["id"])["verification"]
    assert custom_verification["overall"] == "parcial"
    # Manifesto vazio é permitido, mas não garante nada.
    empty = checkpoint_service.create_checkpoint(db, pid, {"name": "CP vazio", "version_id": version["id"], "file_ids": []})
    empty_verification = checkpoint_service.verify_checkpoint(db, pid, empty["id"])["verification"]
    assert empty_verification["overall"] == "sem_arquivos"


def test_checkpoint_validation_errors_duplicates_and_project_isolation(db, project_factory, tmp_path, write_file):
    project, _folder, files = _setup_version(db, project_factory, tmp_path, write_file)
    other = project_factory("Outro Projeto CP", folder=tmp_path / "outro_cp")
    pid = project["id"]
    other_version = version_service.create_version(db, other["id"], {"name": "v1 outro"})
    version = version_service.create_version(db, pid, {"name": "v1", "file_ids": [files["a.txt"]["id"]]})
    with pytest.raises(ValidationError):
        checkpoint_service.create_checkpoint(db, pid, {"name": "CP", "version_id": other_version["id"]})
    with pytest.raises(ValidationError):
        checkpoint_service.create_checkpoint(db, pid, {"name": "CP", "version_id": 99999})
    with pytest.raises(ValidationError):
        checkpoint_service.create_checkpoint(db, pid, {"name": "", "version_id": version["id"]})
    with pytest.raises(ValidationError):
        checkpoint_service.create_checkpoint(
            db, pid, {"name": "CP", "version_id": version["id"], "file_ids": [files["b.txt"]["id"], 99999]}
        )
    checkpoint = checkpoint_service.create_checkpoint(db, pid, {"name": "CP único", "version_id": version["id"]})
    with pytest.raises(ConflictError):
        checkpoint_service.create_checkpoint(db, pid, {"name": "CP único", "version_id": version["id"]})
    # Não é possível acessar checkpoint de um projeto por outro.
    from app.errors import NotFoundError

    with pytest.raises(NotFoundError):
        checkpoint_service.get_checkpoint_detail(db, other["id"], checkpoint["id"])
    with pytest.raises(NotFoundError):
        checkpoint_service.verify_checkpoint(db, other["id"], checkpoint["id"])
    assert checkpoints_repo.all_checkpoint_files(db, other["id"]) == []
