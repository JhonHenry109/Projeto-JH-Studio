"""Inventário: categorias, atualização, FFprobe, hashes, links e jobs em segundo plano."""
from __future__ import annotations

import shutil
import struct
import time
import zlib

import pytest

from app.errors import AppError, ValidationError
from app.repositories import files_repo
from app.services import inventory_service
from app.services.media import ffprobe_available, inspect_media_file


def tiny_png() -> bytes:
    """PNG 1x1 válido, gerado sem dependências externas."""
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    idat = zlib.compress(b"\x00\xff\x00\x00")
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


def test_scan_categorizes_files_without_hashing_by_default(db, project_factory, tmp_path, write_file):
    folder = tmp_path / "categorias"
    project = project_factory(folder=folder)
    samples = {
        "midia/video.mp4": b"nao-e-video-valido",
        "midia/audio.wav": b"nao-e-audio-valido",
        "imagens/foto.png": tiny_png(),
        "docs/guia.pdf": b"%PDF-1.4",
        "legendas/cena.srt": b"1\n00:00:00,000 --> 00:00:01,000\nOi\n",
        "roteiro/script.md": b"# Roteiro",
        "roteiro/notas.txt": b"texto",
        "blender/cena.blend": b"BLENDER",
        "codigo/aux.py": b"print('x')",
        "diversos/arquivo.xyz": b"???",
    }
    for rel, content in samples.items():
        write_file(folder, rel, content)
    summary = inventory_service.scan_project(db, project["id"])
    assert summary["scanned"] == len(samples)
    assert summary["added"] == len(samples)
    assert summary["hashes_calculated"] == 0
    files = {item["rel_path"]: item for item in files_repo.list_files(db, project["id"])}
    assert len(files) == len(samples)
    expected = {
        "midia/video.mp4": "video", "midia/audio.wav": "audio", "imagens/foto.png": "image",
        "docs/guia.pdf": "document", "legendas/cena.srt": "subtitle", "roteiro/script.md": "script",
        "roteiro/notas.txt": "script", "blender/cena.blend": "blender", "codigo/aux.py": "code",
        "diversos/arquivo.xyz": "other",
    }
    for rel, category in expected.items():
        assert files[rel]["category"] == category
        assert files[rel]["available"] is True
        assert files[rel]["sha256"] is None  # hash não é calculado no inventário inicial
        assert files[rel]["size_bytes"] == (folder / rel).stat().st_size
    if ffprobe_available():
        image = files["imagens/foto.png"]
        assert image["width"] == 1 and image["height"] == 1
        assert image["media_checked_at"] is not None
        assert inspect_media_file(folder / "imagens" / "foto.png")["width"] == 1
    # Nada foi executado ou alterado no disco.
    assert (folder / "codigo" / "aux.py").read_bytes() == b"print('x')"
    assert (folder / "diversos" / "arquivo.xyz").read_bytes() == b"???"


def test_scan_detects_added_modified_missing_and_reappeared(db, project_factory, tmp_path, write_file):
    folder = tmp_path / "alteracoes"
    project = project_factory(folder=folder)
    write_file(folder, "a.txt", b"versao 1")
    write_file(folder, "b.txt", b"sera removido")
    first = inventory_service.scan_project(db, project["id"], calculate_hashes=True)
    assert first["added"] == 2 and first["hashes_calculated"] == 2
    old_a = files_repo.get_file_by_rel(db, project["id"], "a.txt")
    time.sleep(0.02)
    write_file(folder, "a.txt", b"versao 2 modificada")
    (folder / "b.txt").unlink()
    write_file(folder, "sub/c.txt", b"novo arquivo")
    second = inventory_service.scan_project(db, project["id"])
    assert second["added"] == 1
    assert second["modified"] == 1
    assert second["missing"] == 1
    assert second["unchanged"] == 0
    a = files_repo.get_file_by_rel(db, project["id"], "a.txt")
    b = files_repo.get_file_by_rel(db, project["id"], "b.txt")
    c = files_repo.get_file_by_rel(db, project["id"], "sub/c.txt")
    assert a["sha256"] == old_a["sha256"]  # atualizar inventário não sobrescreve o hash registrado
    assert a["hash_size_bytes"] == len(b"versao 1")
    assert b["available"] is False  # registro preservado como ausente
    assert c["available"] is True
    # Arquivo restaurado com mesmo conteúdo volta a ficar disponível sem contar como novo.
    write_file(folder, "b.txt", b"sera removido")
    third = inventory_service.scan_project(db, project["id"])
    assert third["added"] == 0
    assert third["missing"] == 0
    assert files_repo.get_file_by_rel(db, project["id"], "b.txt")["available"] is True
    # Inventário vazio/arquivo inexistente não quebra: pasta vazia marca todos como ausentes.
    (folder / "a.txt").unlink()
    (folder / "sub" / "c.txt").unlink()
    (folder / "b.txt").unlink()
    fourth = inventory_service.scan_project(db, project["id"])
    assert fourth["missing"] == 3
    assert fourth["scanned"] == 0


def test_hash_selected_and_only_missing(db, project_factory, tmp_path, write_file):
    folder = tmp_path / "hashes"
    project = project_factory(folder=folder)
    write_file(folder, "um.bin", b"um")
    write_file(folder, "dois.bin", b"dois")
    inventory_service.scan_project(db, project["id"])
    files = files_repo.list_files(db, project["id"])
    first = inventory_service.hash_project_files(db, project["id"], file_ids=[files[0]["id"]])
    assert first["hashed"] == 1 and first["selected"] == 1
    assert files_repo.get_file(db, project["id"], files[0]["id"])["sha256"]
    assert files_repo.get_file(db, project["id"], files[1]["id"])["sha256"] is None
    rest = inventory_service.hash_project_files(db, project["id"], only_missing=True)
    assert rest["hashed"] == 1
    with pytest.raises(ValidationError):
        inventory_service.hash_project_files(db, project["id"], file_ids=[99999])
    with pytest.raises(ValidationError):
        inventory_service.hash_project_files(db, project["id"], file_ids=[files[0]["id"], 0])


def test_inventory_basic_works_without_ffprobe(app, db, project_factory, tmp_path, write_file, monkeypatch):
    folder = tmp_path / "sem_ffprobe"
    project = project_factory(folder=folder)
    write_file(folder, "imagem.png", tiny_png())
    write_file(folder, "texto.md", b"# Ola")
    monkeypatch.setitem(app.config, "FFPROBE_BINARY", "ffprobe-inexistente-jh-studio")
    assert ffprobe_available() is False
    summary = inventory_service.scan_project(db, project["id"], calculate_hashes=True)
    assert summary["ffprobe_available"] is False
    assert summary["added"] == 2
    files = {item["rel_path"]: item for item in files_repo.list_files(db, project["id"])}
    assert files["imagem.png"]["width"] is None
    assert files["imagem.png"]["sha256"]
    assert files["texto.md"]["sha256"]


def test_scan_skips_symlinks_and_ignored_dirs(db, project_factory, tmp_path, write_file):
    folder = tmp_path / "links"
    project = project_factory(folder=folder)
    write_file(folder, "normal.txt", b"ok")
    write_file(folder, ".git/config", b"ignorado")
    write_file(folder, "__pycache__/x.pyc", b"ignorado")
    write_file(folder, ".oculto.txt", b"ignorado")
    outside = tmp_path / "fora"
    write_file(outside, "segredo.txt", b"segredo")
    made_link = False
    try:
        (folder / "atalho_arquivo.txt").symlink_to(outside / "segredo.txt")
        (folder / "atalho_pasta").symlink_to(outside, target_is_directory=True)
        made_link = True
    except (OSError, NotImplementedError):
        pass
    summary = inventory_service.scan_project(db, project["id"])
    names = [item["rel_path"] for item in files_repo.list_files(db, project["id"])]
    assert names == ["normal.txt"]
    assert summary["scanned"] == 1
    if made_link:
        assert summary["skipped_links"] >= 2
    # O segredo fora da pasta nunca entra no inventário.
    assert "segredo.txt" not in names


def test_scan_rejects_folder_missing_and_too_many_files(app, db, project_factory, tmp_path, write_file, monkeypatch):
    folder = tmp_path / "limite"
    project = project_factory(folder=folder)
    for index in range(6):
        write_file(folder, f"f{index}.txt", b"x")
    monkeypatch.setitem(app.config, "SCAN_MAX_FILES", 3)
    with pytest.raises(ValidationError):
        inventory_service.scan_project(db, project["id"])
    folder.rename(tmp_path / "limite_renomeado")
    with pytest.raises(AppError):
        inventory_service.scan_project(db, project["id"])


def test_probe_file_updates_metadata_and_missing_state(db, project_factory, tmp_path, write_file):
    folder = tmp_path / "inspecao"
    project = project_factory(folder=folder)
    write_file(folder, "imagem.png", tiny_png())
    inventory_service.scan_project(db, project["id"])
    file = files_repo.list_files(db, project["id"])[0]
    (folder / "imagem.png").unlink()
    result = inventory_service.probe_project_file(db, project["id"], file["id"])
    assert result["inspecionado"] is False
    assert result["file"]["available"] is False
    if ffprobe_available():
        write_file(folder, "imagem.png", tiny_png())
        result = inventory_service.probe_project_file(db, project["id"], file["id"])
        assert result["file"]["available"] is True
        assert result["file"]["width"] == 1
        result = inventory_service.probe_project_file(db, project["id"], file["id"])  # idempotente
        assert result["file"]["width"] == 1


def test_inventory_api_starts_background_job_and_reports_progress(api, db, project_factory, tmp_path, write_file):
    folder = tmp_path / "job"
    project = project_factory(folder=folder)
    pid = project["id"]
    write_file(folder, "a.txt", b"a")
    write_file(folder, "b.txt", b"b")
    response = api["client"].post(f"/api/projects/{pid}/inventory/scan", json={}, headers=api["headers"])
    assert response.status_code == 202
    job = response.get_json()["job"]
    assert job["state"] in {"queued", "running", "done"}
    deadline = time.time() + 6
    latest = None
    while time.time() < deadline:
        latest = api["client"].get(f"/api/projects/{pid}/inventory/status").get_json()["job"]
        if latest and latest["state"] in {"done", "error"}:
            break
        time.sleep(0.05)
    assert latest is not None
    assert latest["state"] == "done", latest
    assert latest["result"]["scanned"] == 2
    assert latest["result"]["added"] == 2
    assert latest["processed"] == 2 and latest["total"] == 2
    listed = api["client"].get(f"/api/projects/{pid}/files").get_json()
    assert listed["total"] == 2
    assert "ffprobe_disponivel" in listed
    # Hash em segundo plano
    ids = [item["id"] for item in listed["files"]]
    response = api["client"].post(f"/api/projects/{pid}/inventory/hash", json={"file_ids": ids}, headers=api["headers"])
    assert response.status_code == 202
    deadline = time.time() + 6
    while time.time() < deadline:
        latest = api["client"].get(f"/api/projects/{pid}/inventory/status").get_json()["job"]
        if latest["kind"] == "inventory_hash" and latest["state"] in {"done", "error"}:
            break
        time.sleep(0.05)
    assert latest["kind"] == "inventory_hash" and latest["state"] == "done", latest
    assert latest["result"]["hashed"] == 2
    # Sem CSRF → 403; caminho relativo → 400
    assert api["client"].post(f"/api/projects/{pid}/inventory/scan", json={}).status_code == 403
    bad = api["client"].post(f"/api/projects/{pid}/inventory/scan", json={"folder_path": "relativo"}, headers=api["headers"])
    assert bad.status_code == 400
