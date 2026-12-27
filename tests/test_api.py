"""Fluxo completo pela API, segurança HTTP, sessão ativa, exportação e persistência após reinício."""
from __future__ import annotations

import io
import time

from app import create_app
from app.services.media import ffprobe_available
from tests.test_renders import make_wav


def _wait_job(client, project_id: int, kind: str | None = None, timeout: float = 8.0) -> dict:
    deadline = time.time() + timeout
    latest = None
    while time.time() < deadline:
        latest = client.get(f"/api/projects/{project_id}/inventory/status").get_json()["job"]
        if latest and latest["state"] in {"done", "error"} and (kind is None or latest["kind"] == kind):
            return latest
        time.sleep(0.05)
    raise AssertionError(f"Job não terminou a tempo: {latest}")


def test_security_headers_health_and_csrf(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.get_json()["status"] == "ok"
    assert health.get_json()["aplicacao"] == "JH Studio"
    headers = health.headers
    assert "default-src 'self'" in headers["Content-Security-Policy"]
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["X-Frame-Options"] == "DENY"
    assert headers["Cache-Control"] == "no-store"
    # Escritas sem token são bloqueadas em diferentes métodos e rotas.
    assert client.post("/api/demo/load", json={}).status_code == 403
    assert client.post("/api/projects", json={"name": "Sem token"}).status_code == 403
    assert client.patch("/api/projects/1", json={"name": "Sem token"}).status_code == 403
    assert client.delete("/api/demo").status_code == 403


def test_api_404_405_and_json_errors(api):
    client = api["client"]
    response = client.get("/api/projects/12345")
    assert response.status_code == 404
    assert response.get_json()["codigo"] == "nao_encontrado"
    response = client.delete("/api/health", headers=api["headers"])
    assert response.status_code == 405
    assert response.get_json()["codigo"] == "metodo_nao_permitido"
    # JSON inválido / campos inválidos retornam 400 com mensagem clara.
    response = client.post("/api/projects", data="{invalido", content_type="application/json", headers=api["headers"])
    assert response.status_code == 400
    response = client.post("/api/projects", json={"name": "X", "status": "hacker"}, headers=api["headers"])
    assert response.status_code == 400
    assert "inválido" in response.get_json()["erro"].lower() or "inválido" in response.get_json()["erro"]
    page404 = client.get("/pagina-que-nao-existe")
    assert page404.status_code == 404
    assert "Página não encontrada" in page404.get_data(as_text=True)


def test_html_escapes_project_names_against_xss(api, tmp_path):
    client = api["client"]
    folder = tmp_path / "xss_page"
    folder.mkdir()
    name = '<script>window.__xss=1</script> Projeto'
    created = client.post("/api/projects", json={"name": name, "folder_path": str(folder)}, headers=api["headers"])
    assert created.status_code == 201
    pid = created.get_json()["id"]
    for path in ["/projetos", f"/projetos/{pid}/cenas"]:
        html = client.get(path).get_data(as_text=True)
        assert "<script>window.__xss=1</script>" not in html
        assert "&lt;script&gt;window.__xss=1&lt;/script&gt;" in html


def test_active_project_session_rejects_archived_and_is_used_by_dashboard(api, tmp_path):
    client = api["client"]
    headers = api["headers"]
    folders = []
    ids = []
    for index in range(2):
        folder = tmp_path / f"ativo_{index}"
        folder.mkdir()
        folders.append(folder)
        response = client.post("/api/projects", json={"name": f"Projeto Ativo {index}", "folder_path": str(folder)}, headers=headers)
        ids.append(response.get_json()["id"])
    response = client.post("/api/active-project", json={"project_id": ids[0]}, headers=headers)
    assert response.status_code == 200
    dash = client.get("/api/dashboard").get_json()
    assert dash["projeto_ativo"]["id"] == ids[0]
    client.post(f"/api/projects/{ids[0]}/archive", json={}, headers=headers)
    rejected = client.post("/api/active-project", json={"project_id": ids[0]}, headers=headers)
    assert rejected.status_code == 409
    # Dashboard ignora sessão arquivada e escolhe um projeto ativo real.
    dash = client.get("/api/dashboard").get_json()
    assert dash["projeto_ativo"]["id"] == ids[1]
    assert dash["totais"]["projetos_ativos"] == 1
    assert dash["totais"]["projetos_arquivados"] == 1


def test_full_api_workflow_and_persistence_after_restart(api, tmp_path, write_file):
    client = api["client"]
    headers = api["headers"]
    folder = tmp_path / "fluxo_completo"
    folder.mkdir()
    project = client.post(
        "/api/projects",
        json={"name": "Fluxo Completo API", "folder_path": str(folder), "status": "producao", "fps": 30, "planned_duration_seconds": 120, "description": "Fluxo de ponta a ponta."},
        headers=headers,
    )
    assert project.status_code == 201
    pid = project.get_json()["id"]
    make_wav(folder / "midia" / "cena.wav", 1.0)
    write_file(folder, "roteiro/base.txt", "Roteiro de teste")

    # 1) Inventário em segundo plano, com hash
    started = client.post(f"/api/projects/{pid}/inventory/scan", json={"calculate_hashes": True}, headers=headers)
    assert started.status_code == 202
    job = _wait_job(client, pid, "inventory_scan")
    assert job["state"] == "done", job
    assert job["result"]["added"] == 2 and job["result"]["hashes_calculated"] == 2
    listed = client.get(f"/api/projects/{pid}/files").get_json()
    files = {item["rel_path"]: item for item in listed["files"]}
    assert files["midia/cena.wav"]["sha256"]
    assert files["midia/cena.wav"]["duration_seconds"] is None or files["midia/cena.wav"]["duration_seconds"] > 0

    # 2) Cena com arquivo associado
    scene_resp = client.post(
        f"/api/projects/{pid}/scenes",
        json={"code": "C01", "title": "Cena do fluxo", "chapter": "Capítulo Único", "start_seconds": 0, "end_seconds": 10,
              "status": "planejada", "file_ids": [files["midia/cena.wav"]["id"]]},
        headers=headers,
    )
    assert scene_resp.status_code == 201
    scene = scene_resp.get_json()
    assert scene["file_count"] == 1 and scene["duration_seconds"] == 10
    # Estado alterado manualmente
    changed = client.patch(f"/api/projects/{pid}/scenes/{scene['id']}/status", json={"status": "concluida"}, headers=headers)
    assert changed.status_code == 200 and changed.get_json()["status"] == "concluida"

    # 3) Importação de SRT como referência (não cria cena)
    srt = b"1\n00:00:00,000 --> 00:00:02,000\nLegenda de teste\n"
    imported = client.post(
        f"/api/projects/{pid}/scripts/import",
        data={"file": (io.BytesIO(srt), "legenda.srt")},
        headers=headers, content_type="multipart/form-data",
    )
    assert imported.status_code == 201
    assert imported.get_json()["blocks"][0]["start_seconds"] == 0.0
    assert len(client.get(f"/api/projects/{pid}/scenes").get_json()["scenes"]) == 1

    # 4) Versão com arquivos e hashes
    version_resp = client.post(
        f"/api/projects/{pid}/versions",
        json={"name": "v0.1 — Fluxo", "version_date": "2026-12-22", "status": "em_revisao", "description": "Versão do fluxo",
              "changes": "Cria base", "notes": "", "file_ids": [files["midia/cena.wav"]["id"], files["roteiro/base.txt"]["id"]]},
        headers=headers,
    )
    assert version_resp.status_code == 201
    version = version_resp.get_json()
    assert version["hashed_count"] == 2 and version["file_count"] == 2

    # 5) Checkpoint com manifesto herdado da versão + verificação
    cp_resp = client.post(
        f"/api/projects/{pid}/checkpoints",
        json={"name": "CP-001 — Fluxo", "version_id": version["id"], "notes": "Checkpoint do fluxo"},
        headers=headers,
    )
    assert cp_resp.status_code == 201
    checkpoint = cp_resp.get_json()
    assert checkpoint["file_count"] == 2 and checkpoint["hashed_count"] == 2
    verified = client.post(f"/api/projects/{pid}/checkpoints/{checkpoint['id']}/verify", json={}, headers=headers)
    assert verified.status_code == 200
    assert verified.get_json()["verification"]["overall"] == "integro"

    # 6) Renderização com inspeção FFprobe
    render_resp = client.post(
        f"/api/projects/{pid}/renders",
        json={"scene_id": scene["id"], "output_rel_path": "midia/cena.wav", "tool": "FFmpeg (teste)",
              "status": "concluida", "started_at": "2026-12-22T10:00:00Z", "finished_at": "2026-12-22T10:02:00Z",
              "reported_duration_seconds": 1.0, "notes": "Render do fluxo"},
        headers=headers,
    )
    assert render_resp.status_code == 201
    render = render_resp.get_json()
    if ffprobe_available():
        assert render["inspection_status"] == "aprovado"
    else:
        assert render["inspection_status"] == "nao_verificado"
    updated_render = client.patch(f"/api/projects/{pid}/renders/{render['id']}/status", json={"status": "em_andamento"}, headers=headers)
    assert updated_render.status_code == 200 and updated_render.get_json()["status"] == "em_andamento"

    # 7) Validação e relatórios
    validation_resp = client.post(f"/api/projects/{pid}/validations/run", json={}, headers=headers)
    assert validation_resp.status_code == 201
    validation = validation_resp.get_json()
    assert validation["status"] == "aprovado", validation["issues"]
    latest = client.get(f"/api/projects/{pid}/validations/latest").get_json()["validation"]
    assert latest["id"] == validation["id"]
    history = client.get(f"/api/projects/{pid}/validations").get_json()["validations"]
    assert len(history) == 1

    preview_md = client.get(f"/api/projects/{pid}/reports/preview?format=md").get_json()
    assert preview_md["format"] == "markdown"
    assert "Fluxo Completo API" in preview_md["content"]
    assert str(folder) not in preview_md["content"]
    preview_json = client.get(f"/api/projects/{pid}/reports/preview?format=json&include_paths=1").get_json()
    import json as jsonlib

    parsed = jsonlib.loads(preview_json["content"])
    assert parsed["projeto"]["pasta_local"] == str(folder)
    preview_context = client.get(f"/api/projects/{pid}/reports/preview?format=context").get_json()
    assert preview_context["format"] == "context"
    assert "CONTEXTO PARA IA" in preview_context["content"]
    assert "C01" in preview_context["content"]
    export = client.get(f"/api/projects/{pid}/reports/export?format=md")
    assert export.status_code == 200
    assert "attachment" in export.headers["Content-Disposition"]
    assert "relatorio_fluxo-completo-api.md" in export.headers["Content-Disposition"]
    assert client.get(f"/api/projects/{pid}/reports/preview?format=pdf").status_code == 400
    # CSRF também é exigido nesta rota de escrita.
    assert client.post(f"/api/projects/{pid}/validations/run", json={}).status_code == 403

    # 8) Reinício: nova instância da aplicação com o mesmo SQLite mantém tudo.
    database = client.application.config["DATABASE"]
    restarted = create_app({"TESTING": True, "DATABASE": database, "SECRET_KEY": "outra-chave-de-teste"})
    restarted_client = restarted.test_client()
    project_after = restarted_client.get(f"/api/projects/{pid}")
    assert project_after.status_code == 200
    assert project_after.get_json()["name"] == "Fluxo Completo API"
    scenes_after = restarted_client.get(f"/api/projects/{pid}/scenes").get_json()["scenes"]
    assert len(scenes_after) == 1 and scenes_after[0]["status"] == "concluida"
    assert len(restarted_client.get(f"/api/projects/{pid}/versions").get_json()["versions"]) == 1
    assert len(restarted_client.get(f"/api/projects/{pid}/checkpoints").get_json()["checkpoints"]) == 1
    assert len(restarted_client.get(f"/api/projects/{pid}/renders").get_json()["renders"]) == 1
    assert len(restarted_client.get(f"/api/projects/{pid}/validations").get_json()["validations"]) == 1
    assert len(restarted_client.get(f"/api/projects/{pid}/scripts").get_json()["scripts"]) == 1
    assert restarted_client.get(f"/api/projects/{pid}/reports/preview?format=context").get_json()["content"]
    # A nova instância mantém o schema versionado.
    health = restarted_client.get("/api/health").get_json()
    assert health["schema"] == 1
