"""Relatórios, contexto para IA, dashboard e projeto demonstrativo."""
from __future__ import annotations

import hashlib
import json

import pytest

from app.errors import ConflictError, NotFoundError
from app.services import (
    checkpoint_service,
    dashboard_service,
    demo_service,
    inventory_service,
    project_service,
    render_service,
    report_service,
    scene_service,
    validation_engine,
    version_service,
)


def _seed_basic(db, project_factory, tmp_path, write_file, *, name="Projeto Relatório"):
    folder = tmp_path / "projeto_relatorio"
    project = project_factory(name, folder=folder, planned_duration_seconds=60)
    pid = project["id"]
    write_file(folder, "midia/cena_01.txt", b"arquivo da cena 1")
    write_file(folder, "midia/cena_02.txt", b"arquivo da cena 2")
    inventory_service.scan_project(db, pid, calculate_hashes=True)
    files = {item["rel_path"]: item for item in inventory_service.files_repo.list_files(db, pid)}
    scene_a = scene_service.create_scene(
        db, pid,
        {"code": "C01", "title": "Abertura", "chapter": "Capítulo 1", "start_seconds": 0, "end_seconds": 10,
         "status": "concluida", "description": "Cena inicial.", "technique": "Animação",
         "narrative_excerpt": "Era uma vez.", "file_ids": [files["midia/cena_01.txt"]["id"]]},
    )
    scene_service.create_scene(
        db, pid,
        {"code": "C02", "title": "Desenvolvimento", "chapter": "Capítulo 1", "start_seconds": 10, "end_seconds": 20,
         "status": "em_producao", "description": "Cena em produção."},
    )
    version = version_service.create_version(
        db, pid, {"name": "v0.1 — Base", "version_date": "2026-12-01", "status": "em_revisao",
                  "description": "Base do projeto", "changes": "Cria cenas", "file_ids": [files["midia/cena_01.txt"]["id"]]}
    )
    checkpoint = checkpoint_service.create_checkpoint(
        db, pid, {"name": "CP-001", "version_id": version["id"], "notes": "Primeiro marco"}
    )
    render = render_service.create_render(
        db, pid,
        {"scene_id": scene_a["id"], "output_rel_path": "midia/cena_01.txt", "tool": "FFmpeg",
         "status": "planejada", "notes": "Registro de teste"},
    )
    validation = validation_engine.validate_project(db, pid)
    return {"project": project, "folder": folder, "files": files, "scene_a": scene_a, "version": version, "checkpoint": checkpoint, "render": render, "validation": validation}


def test_reports_markdown_json_and_context_from_real_data(db, project_factory, tmp_path, write_file):
    seeded = _seed_basic(db, project_factory, tmp_path, write_file)
    pid = seeded["project"]["id"]
    folder = str(seeded["folder"])

    markdown = report_service.generate_report(db, pid, "md")
    assert markdown["format"] == "markdown"
    assert markdown["filename"].endswith(".md")
    for text in [
        "Projeto Relatório", "C01", "Abertura", "C02", "Desenvolvimento", "v0.1 — Base", "CP-001",
        "FFmpeg", "midia/cena_01.txt", "Progresso por cenas", "Relatório gerado localmente",
    ]:
        assert text in markdown["content"]
    assert folder not in markdown["content"]  # caminho local omitido por padrão
    include = report_service.generate_report(db, pid, "md", include_paths=True)
    assert folder in include["content"]

    json_report = report_service.generate_report(db, pid, "json")
    data = json.loads(json_report["content"])
    assert data["projeto"]["nome"] == "Projeto Relatório"
    assert "pasta_local" not in data["projeto"]
    assert data["progresso"]["total_scenes"] == 2
    assert data["progresso"]["completed_scenes"] == 1
    assert data["progresso"]["percent_by_scenes"] == 50.0
    assert data["progresso"]["covered_seconds"] == 20
    assert data["progresso"]["temporal_percent"] == 33.3
    assert [s["codigo"] for s in data["cenas"]] == ["C01", "C02"]
    assert data["cenas"][0]["arquivos"][0]["caminho_relativo"] == "midia/cena_01.txt"
    assert data["arquivos"]["total_registros"] == 2
    assert data["arquivos"]["disponiveis"] == 2
    assert data["arquivos"]["com_hash"] == 2
    assert data["versoes"][0]["nome"] == "v0.1 — Base"
    assert data["versoes"][0]["arquivos"][0]["hash_sha256"] == seeded["files"]["midia/cena_01.txt"]["sha256"]
    assert data["checkpoints"][0]["nome"] == "CP-001"
    assert data["checkpoints"][0]["arquivos"][0]["caminho_relativo"] == "midia/cena_01.txt"
    assert data["renderizacoes"][0]["ferramenta"] == "FFmpeg"
    assert data["validacao"]["resultado"] == "aprovado"
    assert data["alertas"] == []
    assert data["projeto"]["demonstracao"] is False
    data_with_paths = json.loads(report_service.generate_report(db, pid, "json", include_paths=True)["content"])
    assert data_with_paths["projeto"]["pasta_local"] == folder

    context = report_service.generate_report(db, pid, "context")
    assert context["format"] == "context"
    text = context["content"]
    assert "CONTEXTO PARA IA" in text
    for section in [
        "## 1. Qual projeto está sendo desenvolvido", "## 2. Progresso e estado atual",
        "## 3. Cenas concluídas", "## 4. Tarefas pendentes", "## 5. Problemas identificados",
        "## 6. Última versão", "## 7. Checkpoint mais recente", "## 8. Arquivos pertinentes",
        "## 9. Próxima ação sugerida",
    ]:
        assert section in text
    assert "C01 — Abertura" in text and "C02 — Desenvolvimento" in text
    assert "v0.1 — Base" in text and "CP-001" in text
    assert "midia/cena_01.txt" in text
    assert "Nenhum dado foi enviado a serviços externos" in text
    assert "pasta_local" not in json_report["content"]


def test_context_and_markdown_escape_html_and_report_next_action(db, project_factory, tmp_path, write_file):
    folder = tmp_path / "xss_report"
    project = project_factory('<script>alert("x")</script> Projeto', folder=folder)
    pid = project["id"]
    scene_service.create_scene(db, pid, {"code": "C01", "title": "<img src=x onerror=alert(1)>", "start_seconds": 0, "end_seconds": 10})
    markdown = report_service.generate_report(db, pid, "md")["content"]
    assert "<script>" not in markdown
    assert "&lt;script&gt;" in markdown
    assert "<img" not in markdown
    # Próxima ação é determinística: sem validação, pede para validar.
    data = report_service.build_report_data(db, pid)
    assert data["proxima_acao"]["titulo"] == "Executar a validação"
    # Com erro real, a próxima ação aponta o primeiro erro.
    validation_engine.validate_project(db, pid)
    (folder / "x.txt").write_bytes(b"x")  # não inventariado, não gera erro
    scene_service.update_scene_status(db, pid, scene_service.list_scenes(db, pid)[0]["id"], {"status": "concluida"})
    validation_engine.validate_project(db, pid)
    data = report_service.build_report_data(db, pid)
    assert "Corrigir erro:" in data["proxima_acao"]["titulo"]
    assert "nenhum arquivo do inventário associado" in data["proxima_acao"]["detalhe"]
    # Formato inválido.
    from app.errors import ValidationError

    with pytest.raises(ValidationError):
        report_service.generate_report(db, pid, "pdf")


def test_dashboard_indicators_are_calculated_and_empty_state(db):
    empty = dashboard_service.get_dashboard(db, None)
    assert empty["projeto_ativo"] is None
    assert empty["totais"] == {"projetos_ativos": 0, "projetos_arquivados": 0, "projetos_total": 0}
    assert empty["indicadores"]["alertas"]["status"] == "nao_verificado"


def test_dashboard_uses_real_data_and_active_project(db, project_factory, tmp_path, write_file):
    seeded = _seed_basic(db, project_factory, tmp_path, write_file, name="Dashboard Real")
    project = seeded["project"]
    pid = project["id"]
    # Segundo projeto, arquivado, não deve virar ativo nem contar como ativo.
    archived = project_factory("Arquivado", folder=tmp_path / "arquivado")
    project_service.archive_project(db, archived["id"])
    dashboard = dashboard_service.get_dashboard(db, archived["id"])  # ID arquivado é ignorado
    assert dashboard["totais"]["projetos_ativos"] == 1
    assert dashboard["totais"]["projetos_arquivados"] == 1
    assert dashboard["projeto_ativo"]["id"] == pid
    assert dashboard["projeto_ativo"]["nome"] == "Dashboard Real"
    ind = dashboard["indicadores"]
    assert ind["cenas_total"] == 2
    assert ind["cenas_concluidas"] == 1
    assert ind["progresso_cenas_percent"] == 50.0
    assert ind["tempo_coberto_segundos"] == 20
    assert ind["progresso_temporal_percent"] == 33.3
    assert ind["arquivos_inventariados"] == 2
    assert ind["arquivos_registros"] == 2
    assert ind["arquivos_com_hash"] == 2
    expected_storage = len(b"arquivo da cena 1") + len(b"arquivo da cena 2")
    assert ind["armazenamento_bytes"] == expected_storage
    assert ind["ultima_versao"]["nome"] == "v0.1 — Base"
    assert ind["ultimo_checkpoint"]["nome"] == "CP-001"
    assert ind["alertas"]["status"] == "aprovado"
    assert ind["alertas"]["errors"] == 0
    assert ind["renderizacoes"]["total"] == 1
    assert {item["status"]: item["total"] for item in dashboard["cenas_por_estado"]}["concluida"] == 1
    assert {item["categoria"]: item["total"] for item in dashboard["arquivos_por_categoria"]}["script"] == 2
    assert dashboard["atividades"]
    assert all(activity["project_id"] == pid for activity in dashboard["atividades"])
    # O dashboard reflete uma mudança real no banco, sem valores fixos.
    scene_b = [s for s in scene_service.list_scenes(db, pid) if s["code"] == "C02"][0]
    scene_service.update_scene_status(db, pid, scene_b["id"], {"status": "concluida"})
    changed = dashboard_service.get_dashboard(db, pid)
    assert changed["indicadores"]["cenas_concluidas"] == 2
    assert changed["indicadores"]["progresso_cenas_percent"] == 100.0


def _snapshot_demo_files() -> dict:
    root = demo_service.DEMO_ROOT
    result = {}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            stat = path.stat()
            result[path.relative_to(root).as_posix()] = (
                stat.st_size,
                stat.st_mtime_ns,
                hashlib.sha256(path.read_bytes()).hexdigest(),
            )
    return result


def test_demo_project_load_validate_and_remove_without_touching_other_projects_or_files(db, project_factory, tmp_path):
    assert demo_service.DEMO_ROOT.is_dir()
    before = _snapshot_demo_files()
    assert before, "Os arquivos demonstrativos precisam existir em demo/projeto_demonstracao."
    other = project_factory("Projeto Pessoal Intocado", folder=tmp_path / "pessoal")
    other_scene = scene_service.create_scene(db, other["id"], {"code": "P01", "title": "Cena preservada", "start_seconds": 0, "end_seconds": 5})

    result = demo_service.load_demo(db)
    demo_id = result["project_id"]
    summary = result["summary"]
    assert summary["scenes"] == 16
    assert summary["versions"] == 3
    assert summary["checkpoints"] == 2
    assert summary["renders"] == 5
    assert summary["validation_status"] == "erro"
    status = demo_service.demo_status(db)
    assert status["loaded"] is True and status["project_id"] == demo_id

    scenes = scene_service.list_scenes(db, demo_id)
    assert len(scenes) == 16
    assert {s["status"] for s in scenes} == {"planejada", "em_producao", "em_revisao", "concluida", "bloqueada"}
    assert len(version_service.list_versions(db, demo_id)) == 3
    checkpoints = checkpoint_service.list_checkpoints(db, demo_id)
    assert len(checkpoints) == 2
    assert all(cp["last_verification"] is not None for cp in checkpoints)
    verification_by_name = {cp["name"]: cp["last_verification"]["overall"] for cp in checkpoints}
    assert verification_by_name["CP-001 — Fim da pré-produção"] == "integro"
    assert verification_by_name["CP-002 — Corte do Capítulo 1"] == "falha"
    assert len(render_service.list_renders(db, demo_id)) == 5
    assert {r["inspection_status"] for r in render_service.list_renders(db, demo_id)} >= {"aprovado", "ausente", "nao_verificado"}

    validation = validation_engine.latest_validation(db, demo_id)
    rules = {issue["rule_code"] for issue in validation["issues"]}
    expected_rules = {
        "missing_file", "file_hash_mismatch", "duplicate_files", "invalid_scene_interval", "scene_overlap",
        "sequence_gap", "scene_beyond_planned", "completed_scene_without_files", "checkpoint_missing_file",
        "media_fps_mismatch",
    }
    assert expected_rules <= rules, expected_rules - rules
    assert validation["status"] == "erro"
    assert validation["summary"]["errors"] > 0 and validation["summary"]["warnings"] > 0
    # Lacuna em sequência sem cobertura contínua não aparece: só C03 (Cap. 1) e C05? Conferimos capítulo das entidades.
    scenes_by_id = {s["id"]: s for s in scenes}
    gap_chapters = {scenes_by_id[i["entity_id"]]["chapter"] for i in validation["issues"] if i["rule_code"] == "sequence_gap"}
    assert gap_chapters == {"Capítulo 1 — A Descoberta"}
    # Projeto demonstrativo é identificado e não altera o outro projeto.
    demo_project = project_service.get_project_detail(db, demo_id)
    assert demo_project["demo_key"] == demo_service.DEMO_KEY
    assert demo_project["progress"]["total_scenes"] == 16
    assert other_scene["title"] == scene_service.get_scene_detail(db, other["id"], other_scene["id"])["title"]
    assert len(scene_service.list_scenes(db, other["id"])) == 1
    assert project_service.get_project_detail(db, other["id"])["name"] == "Projeto Pessoal Intocado"
    # Não é possível carregar duas vezes.
    with pytest.raises(ConflictError):
        demo_service.load_demo(db)
    # Remover apaga apenas os registros demonstrativos e preserva os arquivos.
    removed = demo_service.remove_demo(db)
    assert removed["removed"] is True and removed["files_preserved"] is True
    assert demo_service.demo_status(db)["loaded"] is False
    assert project_service.get_project_detail(db, other["id"])["name"] == "Projeto Pessoal Intocado"
    assert len(scene_service.list_scenes(db, other["id"])) == 1
    with pytest.raises(NotFoundError):
        project_service.get_project_detail(db, demo_id)
    after = _snapshot_demo_files()
    assert before == after, "Carregar ou remover a demonstração não pode alterar os arquivos em demo/."
    with pytest.raises(NotFoundError):
        demo_service.remove_demo(db)
