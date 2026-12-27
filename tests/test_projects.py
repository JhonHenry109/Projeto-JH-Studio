"""Projetos: criação, persistência, isolamento, arquivamento e segurança de entrada."""
from __future__ import annotations

from pathlib import Path

import pytest

from app.errors import AppError, ConflictError, NotFoundError, ValidationError
from app.repositories import projects_repo, scenes_repo
from app.security import resolve_under_root, safe_rel_path, validate_project_folder
from app.services import project_service, scene_service


def test_create_project_persists_in_sqlite(db, project_factory):
    project = project_factory("Documentário Persistente", fps=24, planned_duration_seconds=600)
    assert project["id"] > 0
    assert project["name"] == "Documentário Persistente"
    assert project["fps"] == 24
    assert project["planned_duration_seconds"] == 600
    assert project["archived"] is False
    again = project_service.get_project_detail(db, project["id"])
    assert again["name"] == "Documentário Persistente"
    assert again["folder_exists"] is True


def test_project_validation_rejects_bad_inputs(db, tmp_path):
    with pytest.raises(ValidationError):
        project_service.create_project(db, {"name": ""})
    with pytest.raises(ValidationError):
        project_service.create_project(db, {"name": "X", "fps": 29.97})
    with pytest.raises(ValidationError):
        project_service.create_project(db, {"name": "X", "fps": 0})
    with pytest.raises(ValidationError):
        project_service.create_project(db, {"name": "X", "status": "inventado"})
    with pytest.raises(ValidationError):
        project_service.create_project(db, {"name": "X", "planned_duration_seconds": -10})
    with pytest.raises(ValidationError):
        project_service.create_project(db, {"name": "X", "folder_path": "pasta/relativa"})
    missing = tmp_path / "nao_existe"
    with pytest.raises(ValidationError):
        project_service.create_project(db, {"name": "X", "folder_path": str(missing)})
    file_path = tmp_path / "arquivo.txt"
    file_path.write_text("x", encoding="utf-8")
    with pytest.raises(ValidationError):
        validate_project_folder(str(file_path))


def test_project_can_be_created_empty_and_edited(db, tmp_path):
    project = project_service.create_project(db, {"name": "Projeto Vazio"})
    assert project["folder_path"] is None
    assert project["progress"]["total_scenes"] == 0
    assert project["progress"]["percent_by_scenes"] is None
    updated = project_service.update_project(
        db, project["id"], {"description": "Nova descrição", "status": "planejamento", "fps": 25}
    )
    assert updated["description"] == "Nova descrição"
    assert updated["fps"] == 25
    assert updated["name"] == "Projeto Vazio"


def test_isolation_between_projects(db, project_factory, tmp_path, write_file):
    folder_a = tmp_path / "projeto_a"
    folder_b = tmp_path / "projeto_b"
    a = project_factory("Projeto A", folder=folder_a)
    b = project_factory("Projeto B", folder=folder_b)
    write_file(folder_a, "a.mp4", b"video-a")
    write_file(folder_b, "b.mp4", b"video-b")
    from app.services import inventory_service

    inventory_service.scan_project(db, a["id"], calculate_hashes=True)
    inventory_service.scan_project(db, b["id"], calculate_hashes=True)
    scene_a = scene_service.create_scene(
        db, a["id"], {"code": "A01", "title": "Cena do A", "chapter": "Cap A", "start_seconds": 0, "end_seconds": 10}
    )
    scene_b = scene_service.create_scene(
        db, b["id"], {"code": "B01", "title": "Cena do B", "chapter": "Cap B", "start_seconds": 0, "end_seconds": 20}
    )
    assert [s["code"] for s in scene_service.list_scenes(db, a["id"])] == ["A01"]
    assert [s["code"] for s in scene_service.list_scenes(db, b["id"])] == ["B01"]
    assert [f["name"] for f in inventory_service.files_repo.list_files(db, a["id"])] == ["a.mp4"]
    assert [f["name"] for f in inventory_service.files_repo.list_files(db, b["id"])] == ["b.mp4"]
    # IDs de um projeto não podem ser operados por outro projeto.
    with pytest.raises(NotFoundError):
        scene_service.get_scene_detail(db, b["id"], scene_a["id"])
    with pytest.raises(NotFoundError):
        scene_service.update_scene(db, b["id"], scene_a["id"], {"title": "Invasão"})
    with pytest.raises(NotFoundError):
        scene_service.delete_scene(db, b["id"], scene_a["id"])
    with pytest.raises(ValidationError):
        scene_service.create_scene(
            db, a["id"],
            {"code": "A02", "title": "Cruzada", "start_seconds": 10, "end_seconds": 20,
             "file_ids": [inventory_service.files_repo.list_files(db, b["id"])[0]["id"]]},
        )
    # Mesmo código de cena é permitido em projetos diferentes, mas não no mesmo.
    scene_service.create_scene(
        db, b["id"], {"code": "A01", "title": "Código igual em outro projeto", "start_seconds": 30, "end_seconds": 40}
    )
    with pytest.raises(ConflictError):
        scene_service.create_scene(
            db, a["id"], {"code": "A01", "title": "Duplicada", "start_seconds": 20, "end_seconds": 30}
        )


def test_archive_is_logical_and_preserves_data_and_files(db, project_factory, tmp_path, write_file):
    folder = tmp_path / "arquivar"
    project = project_factory("Projeto Arquivável", folder=folder)
    write_file(folder, "original.txt", b"nao apagar")
    archived = project_service.archive_project(db, project["id"])
    assert archived["archived"] is True
    assert archived["archived_at"]
    assert (folder / "original.txt").read_bytes() == b"nao apagar"
    assert project_service.get_project_detail(db, project["id"])["name"] == "Projeto Arquivável"
    assert all(item["id"] != project["id"] for item in project_service.list_projects(db, include_archived=False))
    assert any(item["id"] == project["id"] for item in project_service.list_projects(db, include_archived=True))
    with pytest.raises(ConflictError):
        scene_service.create_scene(
            db, project["id"], {"code": "X1", "title": "Não pode", "start_seconds": 0, "end_seconds": 5}
        )
    restored = project_service.restore_project(db, project["id"])
    assert restored["archived"] is False


def test_safe_paths_block_traversal_and_escape(tmp_path):
    root = tmp_path / "raiz"
    root.mkdir()
    (root / "sub").mkdir()
    (root / "sub" / "ok.txt").write_text("ok", encoding="utf-8")
    outside = tmp_path / "fora.txt"
    outside.write_text("segredo", encoding="utf-8")
    assert safe_rel_path("sub/ok.txt") == "sub/ok.txt"
    assert safe_rel_path(".\\sub\\ok.txt") == "sub/ok.txt"
    for bad in ["../fora.txt", "..\\fora.txt", "/etc/passwd", "C:\\Windows\\win.ini", "sub/../../fora.txt", "~/.ssh/id_rsa", ""]:
        with pytest.raises(AppError):
            safe_rel_path(bad)
    assert resolve_under_root(root, "sub/ok.txt").name == "ok.txt"
    # Link simbólico que aponta para fora da raiz precisa ser bloqueado.
    link = root / "atalho.txt"
    try:
        link.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("Sistema não permitiu criar link simbólico para o teste.")
    with pytest.raises(AppError):
        resolve_under_root(root, "atalho.txt")


def test_project_folder_rejects_system_roots_and_home(tmp_path):
    with pytest.raises(ValidationError):
        validate_project_folder("C:\\")
    with pytest.raises(ValidationError):
        validate_project_folder(str(Path.home()))


def test_api_projects_crud_requires_csrf(api, tmp_path):
    client = api["client"]
    headers = api["headers"]
    folder = tmp_path / "api_projects"
    folder.mkdir()
    # Sem token CSRF, escrita é recusada.
    response = client.post("/api/projects", json={"name": "Sem CSRF"})
    assert response.status_code == 403
    assert response.get_json()["codigo"] == "csrf_invalido"
    response = client.post("/api/projects", json={"name": "Projeto via API", "folder_path": str(folder)}, headers=headers)
    assert response.status_code == 201
    project = response.get_json()
    assert project["name"] == "Projeto via API"
    assert client.get(f"/api/projects/{project['id']}").status_code == 200
    response = client.patch(f"/api/projects/{project['id']}", json={"description": "Editado"}, headers=headers)
    assert response.status_code == 200
    assert response.get_json()["description"] == "Editado"
    response = client.post(f"/api/projects/{project['id']}/archive", json={}, headers=headers)
    assert response.get_json()["archived"] is True
    response = client.post(f"/api/projects/{project['id']}/restore", json={}, headers=headers)
    assert response.get_json()["archived"] is False
    assert client.get("/api/projects/99999").status_code == 404
    assert client.post("/api/projects", json={"name": "X", "fps": "abc"}, headers=headers).status_code == 400
