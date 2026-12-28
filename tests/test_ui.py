"""Testes de interface em navegador real (Microsoft Edge headless via Playwright).

São pulados automaticamente se Playwright ou o Edge não estiverem disponíveis.
Usam um banco temporário e o projeto demonstrativo; não tocam no banco real.
"""
from __future__ import annotations

import threading
import time
from pathlib import Path

import pytest

pytest.importorskip("playwright.sync_api", reason="Playwright não instalado; testes de interface pulados.")

from playwright.sync_api import expect, sync_playwright  # noqa: E402
from werkzeug.serving import make_server  # noqa: E402

from app import create_app  # noqa: E402
from app.database import get_db  # noqa: E402
from app.services import demo_service  # noqa: E402
from app.services.media import ffprobe_available  # noqa: E402


class ErrorCollector:
    def __init__(self):
        self.page_errors: list[str] = []
        self.console_errors: list[str] = []

    def attach(self, page):
        page.on("pageerror", lambda error: self.page_errors.append(str(error)))

        def on_console(message):
            if message.type == "error":
                text = message.text
                # Erros HTTP esperados em testes de validação de formulário aparecem como recurso não carregado.
                if not text.startswith("Failed to load resource"):
                    self.console_errors.append(text)

        page.on("console", on_console)

    def assert_clean(self):
        assert self.page_errors == [], f"Erros JavaScript não tratados: {self.page_errors}"
        assert self.console_errors == [], f"Erros no console do navegador: {self.console_errors}"


@pytest.fixture(scope="module")
def live_server(tmp_path_factory):
    db_dir = tmp_path_factory.mktemp("ui_instance")
    database = db_dir / "ui_test.sqlite3"
    app = create_app(
        {
            "TESTING": True,
            "DATABASE": str(database),
            "SECRET_KEY": "chave-ui-test",
            "FFPROBE_TIMEOUT": 10,
            "SCAN_MAX_FILES": 500,
        }
    )
    with app.app_context():
        result = demo_service.load_demo(get_db())
        demo_id = result["project_id"]
    server = make_server("127.0.0.1", 0, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, name="jh-ui-server", daemon=True)
    thread.start()
    info = {"url": f"http://127.0.0.1:{server.server_port}", "project_id": demo_id, "app": app, "database": str(database)}
    yield info
    server.shutdown()
    server.server_close()
    thread.join(timeout=5)


@pytest.fixture(scope="module")
def browser():
    try:
        with sync_playwright() as playwright:
            instance = playwright.chromium.launch(channel="msedge", headless=True)
            yield instance
            instance.close()
    except Exception as exc:  # pragma: no cover - depende do ambiente
        pytest.skip(f"Não foi possível iniciar o Edge headless: {exc}")


@pytest.fixture
def ui_page(browser, live_server):
    context = browser.new_context(
        base_url=live_server["url"],
        viewport={"width": 1440, "height": 950},
        locale="pt-BR",
        permissions=["clipboard-read", "clipboard-write"],
    )
    page = context.new_page()
    page.set_default_timeout(8000)
    errors = ErrorCollector()
    errors.attach(page)
    yield page, errors, live_server
    context.close()


def _wait_loaded(page, selector="#scenes-loading", hidden=True):
    if hidden:
        expect(page.locator(selector)).to_be_hidden()


def test_dashboard_navigation_all_sections_and_no_console_errors(ui_page):
    page, errors, server = ui_page
    project_id = server["project_id"]
    # Visitar uma página do projeto define o projeto ativo na sessão.
    page.goto(f"/projetos/{project_id}/cenas")
    expect(page.locator("#scenes-tbody tr")).to_have_count(16)
    page.goto("/")
    expect(page.locator("#dashboard-content")).to_be_visible()
    expect(page.locator("#m-projects")).to_have_text("1")
    expect(page.locator("#m-scenes")).to_contain_text("4 / 16")
    expect(page.locator("#m-progress-count")).to_contain_text("25%")
    expect(page.locator("#m-storage")).not_to_have_text("—")
    expect(page.locator("#m-version")).to_contain_text("v0.3")
    expect(page.locator("#m-checkpoint")).to_contain_text("CP-002")
    expect(page.locator("#project-hero")).to_contain_text("A Última Sessão")
    expect(page.locator("#project-hero")).to_contain_text("Dados fictícios de demonstração")
    expect(page.locator("#dashboard-alerts .issue")).to_have_count(6)  # até 6 alertas no dashboard
    expect(page.locator("#status-chart .chart-row")).to_have_count(5)
    expect(page.locator("#category-chart .chart-row")).not_to_have_count(0)
    expect(page.locator("#dashboard-activities .activity-item")).not_to_have_count(0)
    expect(page.locator("#sidebar")).to_be_visible()

    sections = [
        ("Cenas", f"/projetos/{project_id}/cenas", "Cenas"),
        ("Roteiros e legendas", f"/projetos/{project_id}/roteiros", "Roteiros e legendas"),
        ("Arquivos", f"/projetos/{project_id}/arquivos", "Arquivos"),
        ("Versões", f"/projetos/{project_id}/versoes", "Versões"),
        ("Checkpoints", f"/projetos/{project_id}/checkpoints", "Checkpoints"),
        ("Renderizações", f"/projetos/{project_id}/renderizacoes", "Renderizações"),
        ("Validação", f"/projetos/{project_id}/validacao", "Validação"),
        ("Relatórios e IA", f"/projetos/{project_id}/relatorios", "Relatórios e IA"),
    ]
    for link_name, expected_path, heading in sections:
        page.locator("#sidebar").get_by_role("link", name=link_name, exact=True).click()
        page.wait_for_url("**" + expected_path)
        expect(page.locator(".topbar h1")).to_have_text(heading)
    # Projetos e visão geral
    page.locator("#sidebar").get_by_role("link", name="Projetos", exact=True).click()
    page.wait_for_url("**/projetos")
    expect(page.locator(".project-card")).to_have_count(1)
    expect(page.locator("#demo-bar")).to_contain_text("Projeto demonstrativo carregado")
    expect(page.locator("#btn-remove-demo")).to_be_visible()
    expect(page.locator("#btn-load-demo")).to_be_hidden()
    page.locator("#sidebar").get_by_role("link", name="Visão geral", exact=True).click()
    page.wait_for_url(server["url"] + "/")
    expect(page.locator("#dashboard-content")).to_be_visible()
    errors.assert_clean()


def test_scene_filters_sort_empty_state_and_new_dialog_validation(ui_page):
    page, errors, server = ui_page
    page.goto(f"/projetos/{server['project_id']}/cenas")
    expect(page.locator("#scenes-tbody tr")).to_have_count(16)
    # Filtro por estado
    page.select_option("#filter-status", "bloqueada")
    expect(page.locator("#scenes-tbody tr")).to_have_count(2)
    expect(page.locator("#scenes-footer")).to_contain_text("Exibindo 2 cenas")
    # Pesquisa sem resultado → estado vazio
    page.fill("#filter-q", "texto que nao existe em nenhuma cena")
    expect(page.locator("#scenes-empty")).to_be_visible()
    expect(page.locator("#scenes-empty")).to_contain_text("Nenhuma cena corresponde aos filtros")
    # Limpar filtros restaura as 16 cenas
    page.locator("#scenes-empty").get_by_role("button", name="Limpar filtros").click()
    expect(page.locator("#scenes-tbody tr")).to_have_count(16)
    # Ordenação por código decrescente
    page.select_option("#filter-sort", "code")
    page.select_option("#filter-order", "desc")
    expect(page.locator("#scenes-tbody tr").first).to_contain_text("C16")
    page.select_option("#filter-order", "asc")
    expect(page.locator("#scenes-tbody tr").first).to_contain_text("C01")
    # Filtro por capítulo
    page.select_option("#filter-chapter", label="Capítulo 2 — A Produção (6)")
    expect(page.locator("#scenes-tbody tr")).to_have_count(6)
    page.get_by_role("button", name="Limpar").click()
    expect(page.locator("#scenes-tbody tr")).to_have_count(16)

    # Diálogo de nova cena: mensagem de erro do servidor quando o identificador falta.
    page.locator("#btn-new-scene").click()
    expect(page.locator("#scene-dialog")).to_be_visible()
    expect(page.locator("#scene-dialog-title")).to_have_text("Nova cena")
    page.select_option("#scene-status", "em_producao")
    expect(page.locator("#scene-code")).to_have_value("C17")
    page.fill("#scene-code", "")
    page.fill("#scene-title", "Cena sem código")
    page.fill("#scene-start", "100")
    page.fill("#scene-end", "100")
    page.locator("#scene-submit").click()
    expect(page.locator("#scene-form .form-error")).to_be_visible()
    expect(page.locator("#scene-form .form-error")).to_contain_text("identificador")
    page.fill("#scene-code", "ZZ9")
    page.locator("#scene-submit").click()
    expect(page.locator("#scene-form .form-error")).to_contain_text("maior que o início")
    page.locator("#scene-dialog [data-close-dialog]").first.click()
    expect(page.locator("#scene-dialog")).to_be_hidden()
    # Nenhuma cena nova foi criada.
    expect(page.locator("#scenes-tbody tr")).to_have_count(16)
    # Controles de cobertura das sequências existem.
    expect(page.locator("#sequences-list .sequence-row")).to_have_count(3)
    expect(page.locator("#sequences-list")).to_contain_text("Capítulo 3 — A Memória")
    errors.assert_clean()


def test_create_project_scene_edit_status_and_delete_via_ui(ui_page):
    page, errors, server = ui_page
    page.goto("/projetos")
    expect(page.locator(".project-card")).to_have_count(1)
    page.locator("#btn-new-project").click()
    expect(page.locator("#project-dialog")).to_be_visible()
    # Erro de validação do servidor com nome vazio (formulário usa novalidate).
    page.locator("#project-submit").click()
    expect(page.locator("#project-form .form-error")).to_be_visible()
    expect(page.locator("#project-form .form-error")).to_contain_text("nome do projeto")
    page.fill("#project-name", "Projeto UI Teste")
    page.fill("#project-description", "Criado pelo teste de interface.")
    page.fill("#project-fps", "24")
    page.fill("#project-duration", "300")
    page.select_option("#project-status", "pre_producao")
    page.locator("#project-submit").click()
    expect(page.locator("#project-dialog")).to_be_hidden()
    card = page.locator(".project-card").filter(has_text="Projeto UI Teste")
    expect(card).to_be_visible()
    expect(card).to_contain_text("Pré-produção")
    card.get_by_role("link", name="Abrir").click()
    page.wait_for_url("**/projetos/*/cenas")
    new_project_id = int(page.url.split("/projetos/")[1].split("/")[0])
    assert new_project_id != server["project_id"]
    expect(page.locator("#scenes-empty")).to_be_visible()
    expect(page.locator("#scenes-empty")).to_contain_text("Nenhuma cena cadastrada")

    # Criar cena
    page.locator("#btn-new-scene").click()
    expect(page.locator("#scene-dialog")).to_be_visible()
    page.fill("#scene-code", "C01")
    page.fill("#scene-title", "Cena criada pela interface")
    page.fill("#scene-chapter", "Capítulo UI")
    page.fill("#scene-start", "0")
    page.fill("#scene-end", "12.5")
    expect(page.locator("#scene-duration-preview")).to_contain_text("00:12")
    page.fill("#scene-technique", "Motion design")
    page.fill("#scene-description", "Descrição da cena de teste.")
    page.fill("#scene-excerpt", "Trecho narrativo de teste.")
    page.locator("#scene-submit").click()
    expect(page.locator("#scene-dialog")).to_be_hidden()
    expect(page.locator("#scenes-tbody tr")).to_have_count(1)
    row = page.locator("#scenes-tbody tr").filter(has_text="C01")
    expect(row).to_contain_text("Cena criada pela interface")
    expect(row).to_contain_text("00:12")
    expect(page.locator("#sequences-list .sequence-row")).to_have_count(1)
    expect(page.locator("#sequences-list")).to_contain_text("Capítulo UI")

    # Alterar estado pela tabela
    row.locator(".status-select").select_option("concluida")
    expect(page.locator("#scenes-tbody tr").filter(has_text="C01").locator(".status-select")).to_have_value("concluida")

    # Editar cena
    page.locator("#scenes-tbody tr").filter(has_text="C01").get_by_role("button", name="Editar cena C01").click()
    expect(page.locator("#scene-dialog-title")).to_have_text("Editar cena C01")
    expect(page.locator("#scene-title")).to_have_value("Cena criada pela interface")
    page.fill("#scene-title", "Cena editada pela interface")
    page.fill("#scene-end", "20")
    page.locator("#scene-submit").click()
    expect(page.locator("#scene-dialog")).to_be_hidden()
    expect(page.locator("#scenes-tbody tr").filter(has_text="C01")).to_contain_text("Cena editada pela interface")
    expect(page.locator("#scenes-tbody tr").filter(has_text="C01")).to_contain_text("00:20")

    # Excluir cena com confirmação
    page.locator("#scenes-tbody tr").filter(has_text="C01").get_by_role("button", name="Excluir cena C01").click()
    expect(page.locator("#confirm-dialog")).to_be_visible()
    expect(page.locator("#confirm-message")).to_contain_text("Cena editada pela interface")
    page.locator("#confirm-ok").click()
    expect(page.locator("#confirm-dialog")).to_be_hidden()
    expect(page.locator("#scenes-empty")).to_be_visible()
    expect(page.locator("#scenes-tbody tr")).to_have_count(0)
    expect(page.locator("#sequences-list .sequence-row")).to_have_count(1)  # sequência permanece, sem cenas
    errors.assert_clean()


def test_import_srt_view_blocks_and_use_as_reference_without_auto_scene(ui_page, tmp_path):
    page, errors, server = ui_page
    project_id = server["project_id"]
    page.goto(f"/projetos/{project_id}/roteiros")
    expect(page.locator("#scripts-list")).to_contain_text("Importe um roteiro ou legenda")
    expect(page.locator("#scripts-list .script-row")).to_have_count(0)
    srt_file = tmp_path / "ui_teste.srt"
    srt_file.write_text(
        "1\n00:00:01,000 --> 00:00:03,500\nPrimeira fala da interface\n\n2\n00:00:04,000 --> 00:00:06,000\nSegunda fala\n",
        encoding="utf-8",
    )
    page.set_input_files("#script-file", str(srt_file))
    page.locator("#script-submit").click()
    item = page.locator("#scripts-list .script-row").filter(has_text="ui_teste.srt")
    expect(item).to_be_visible()
    expect(page.locator("#script-detail-title")).to_have_text("ui_teste.srt")
    expect(page.locator("#script-detail .script-block")).to_have_count(2)
    expect(page.locator("#script-detail")).to_contain_text("00:00:01,000 → 00:00:03,500")
    expect(page.locator("#script-detail")).to_contain_text("Primeira fala da interface")
    # Usar bloco como referência → abre o formulário de cena preenchido, sem salvar sozinho.
    page.locator("#script-detail .script-block").first.get_by_role("button", name="Usar como referência").click()
    page.wait_for_url("**/cenas?nova=1")
    expect(page.locator("#scene-dialog")).to_be_visible()
    expect(page.locator("#scene-title")).to_have_value("Primeira fala da interface")
    expect(page.locator("#scene-start")).to_have_value("1")
    expect(page.locator("#scene-end")).to_have_value("3.5")
    expect(page.locator("#scene-excerpt")).to_have_value("Primeira fala da interface")
    expect(page.locator("#scene-code")).to_have_value("C17")
    page.locator("#scene-dialog [data-close-dialog]").first.click()
    expect(page.locator("#scene-dialog")).to_be_hidden()
    # A importação e o uso como referência não criaram cenas.
    expect(page.locator("#scenes-tbody tr")).to_have_count(16)
    # Excluir o material importado
    page.goto(f"/projetos/{project_id}/roteiros")
    item = page.locator("#scripts-list .script-row").filter(has_text="ui_teste.srt")
    expect(item).to_be_visible()
    item.get_by_role("button", name="Excluir material ui_teste.srt").click()
    expect(page.locator("#confirm-dialog")).to_be_visible()
    page.locator("#confirm-ok").click()
    expect(page.locator("#scripts-list .script-row").filter(has_text="ui_teste.srt")).to_have_count(0)
    errors.assert_clean()


def test_inventory_filters_probe_note_and_hash_job_ui(ui_page):
    page, errors, server = ui_page
    page.goto(f"/projetos/{server['project_id']}/arquivos")
    expect(page.locator("#files-tbody tr")).to_have_count(19)
    expect(page.locator("#files-folder-path")).to_contain_text("demo")
    expect(page.locator("#ffprobe-note-text")).to_contain_text("FFprobe")
    expect(page.locator("#files-tbody")).to_contain_text("cena_08_render.mp4")
    expect(page.locator("#files-tbody")).to_contain_text("Sem hash")  # arquivo ausente sem hash
    # Filtro de categoria
    page.select_option("#files-category", "video")
    expect(page.locator("#files-tbody tr")).to_have_count(8)
    expect(page.locator("#files-tbody")).not_to_contain_text("trilha_tema.wav")
    # Filtro de disponibilidade
    page.select_option("#files-availability", "missing")
    expect(page.locator("#files-tbody tr")).to_have_count(1)
    expect(page.locator("#files-tbody tr").first).to_contain_text("cena_08_render.mp4")
    expect(page.locator("#files-tbody tr").first).to_contain_text("Ausente")
    page.locator("#btn-clear-file-filters").click()
    expect(page.locator("#files-tbody tr")).to_have_count(19)
    # Selecionar dois arquivos atualiza o contador e habilita o botão de hash.
    expect(page.locator("#btn-hash-selected")).to_be_disabled()
    page.locator("#files-tbody tr").nth(0).locator("input[type=checkbox]").check()
    page.locator("#files-tbody tr").nth(1).locator("input[type=checkbox]").check()
    expect(page.locator("#hash-selected-count")).to_have_text("2 selecionados")
    expect(page.locator("#btn-hash-selected")).to_be_enabled()
    # "Hashes pendentes" executa em segundo plano e mostra o resultado sem bloquear a página.
    page.locator("#btn-hash-missing").click()
    expect(page.locator("#inventory-job")).to_be_visible()
    expect(page.locator("#job-badge")).to_have_text("Concluída", timeout=10000)
    expect(page.locator("#inventory-result")).to_be_visible()
    expect(page.locator("#inventory-result")).to_contain_text("Hashes SHA-256 processados")
    expect(page.locator("#inventory-result")).to_contain_text("Nenhum arquivo pendente")
    errors.assert_clean()


def test_render_dialog_error_valid_create_and_delete(ui_page):
    page, errors, server = ui_page
    project_id = server["project_id"]
    page.goto(f"/projetos/{project_id}/renderizacoes")
    expect(page.locator("#renders-tbody tr")).to_have_count(5)
    expect(page.locator("#renders-tbody")).to_contain_text("Blender (registro manual)")
    expect(page.locator("#renders-tbody")).to_contain_text("Arquivo ausente")
    page.locator("#btn-new-render").click()
    expect(page.locator("#render-dialog")).to_be_visible()
    page.locator("#render-submit").click()
    # Criação sem cena/arquivo é permitida (planejada sem saída), então testamos primeiro o caminho inválido.
    expect(page.locator("#render-dialog")).to_be_hidden()
    created_blank = page.locator("#renders-tbody tr").filter(has_text="Sem cena").filter(has_text="Não informado")
    expect(created_blank).to_have_count(1)
    # Excluir o registro em branco criado.
    created_blank.get_by_role("button", name="Excluir renderização de projeto").click()
    page.locator("#confirm-ok").click()
    expect(page.locator("#confirm-dialog")).to_be_hidden()
    expect(page.locator("#renders-tbody tr")).to_have_count(5)
    # Caminho que escapa da pasta → erro do servidor no formulário.
    page.locator("#btn-new-render").click()
    page.fill("#render-output", "../fora.mp4")
    page.fill("#render-tool", "Teste UI")
    page.locator("#render-submit").click()
    expect(page.locator("#render-form .form-error")).to_be_visible()
    expect(page.locator("#render-form .form-error")).to_contain_text("pasta do projeto")
    # Caminho válido e status concluído com duração → inspeção FFprobe.
    page.fill("#render-output", "08_render/cap01/cena_01_render.mp4")
    page.select_option("#render-scene", label="C01 — O sótão")
    page.select_option("#render-status", "concluida")
    page.fill("#render-duration", "2")
    page.locator("#render-submit").click()
    expect(page.locator("#render-dialog")).to_be_hidden()
    row = page.locator("#renders-tbody tr").filter(has_text="Teste UI")
    expect(row).to_have_count(1)
    if ffprobe_available():
        expect(row).to_contain_text("Aprovado")
    expect(row).to_contain_text("00:02")
    # Reinspecionar e excluir
    row.get_by_role("button", name="Reinspecionar renderização de C01").click()
    expect(page.locator(".toast").filter(has_text="Inspeção:").last).to_be_visible()
    row = page.locator("#renders-tbody tr").filter(has_text="Teste UI")
    row.get_by_role("button", name="Excluir renderização de C01").click()
    expect(page.locator("#confirm-dialog")).to_be_visible()
    page.locator("#confirm-ok").click()
    expect(page.locator("#renders-tbody tr")).to_have_count(5)
    errors.assert_clean()


def test_validation_run_filter_history_and_reports_context_copy_and_download(ui_page):
    page, errors, server = ui_page
    project_id = server["project_id"]
    page.goto(f"/projetos/{project_id}/validacao")
    expect(page.locator("#validation-content")).to_be_visible()
    expect(page.locator(".validation-status h2")).to_contain_text("Erro")
    expect(page.locator(".checks-grid .check-card")).to_have_count(9)
    expect(page.locator("#validation-issues .issue")).to_have_count(13)
    expect(page.locator("#validation-issues .issue.sev-erro")).to_have_count(10)
    # Filtro de severidade
    page.select_option("#validation-severity-filter", "aviso")
    expect(page.locator("#validation-issues .issue")).to_have_count(3)
    expect(page.locator("#validation-issues .issue.sev-aviso")).to_have_count(3)
    page.select_option("#validation-severity-filter", "erro")
    expect(page.locator("#validation-issues .issue")).to_have_count(10)
    page.select_option("#validation-severity-filter", "all")
    # Executar nova validação
    page.locator("#btn-run-validation").click()
    expect(page.locator("#btn-run-validation")).to_be_enabled(timeout=10000)
    expect(page.locator("#btn-run-validation")).to_contain_text("Executar validação")
    expect(page.locator("#validation-history-tbody tr")).to_have_count(2)
    expect(page.locator(".validation-status h2")).to_contain_text("Erro")
    expect(page.locator("#validation-issues .issue")).to_have_count(13)
    # Ver a execução anterior pelo histórico
    page.locator("#validation-history-tbody tr").nth(1).get_by_role("button", name="Ver").click()
    expect(page.locator("#validation-history-tbody tr").nth(1)).to_contain_text("Execução exibida")

    # Relatórios
    page.goto(f"/projetos/{project_id}/relatorios")
    preview = page.locator("#report-preview")
    expect(preview).to_be_visible()
    expect(preview).to_contain_text("A Última Sessão")
    expect(preview).to_contain_text("Relatório gerado localmente")
    # O caminho local absoluto não deve aparecer por padrão.
    expect(preview).not_to_contain_text("C:\\Projetos Programacao\\JH-Studio")
    # JSON sem caminho local e depois com caminho local
    page.locator(".tab-btn[data-format='json']").click()
    expect(page.locator("#report-meta")).to_contain_text(".json")
    expect(preview).to_contain_text('"projeto"')
    expect(preview).not_to_contain_text('"pasta_local"')
    page.check("#include-paths")
    expect(preview).to_contain_text('"pasta_local"')
    expect(preview).to_contain_text("projeto_demonstracao")
    page.uncheck("#include-paths")
    expect(preview).not_to_contain_text('"pasta_local"')
    # Download JSON
    with page.expect_download() as download_info:
        page.locator("#btn-download").click()
    assert download_info.value.suggested_filename.endswith(".json")
    # Voltar para Markdown e baixar
    page.locator(".tab-btn[data-format='md']").click()
    expect(page.locator("#btn-copy-label")).to_have_text("Copiar Markdown")
    with page.expect_download() as download_info:
        page.locator("#btn-download").click()
    assert download_info.value.suggested_filename.endswith(".md")
    # Gerar contexto para IA e copiar
    page.locator("#btn-generate-context").click()
    expect(page.locator("#report-meta")).to_contain_text(".txt")
    expect(preview).to_contain_text("CONTEXTO PARA IA")
    expect(page.locator("#btn-copy-label")).to_have_text("Copiar contexto para IA")
    page.locator("#btn-copy").click()
    expect(page.locator(".toast").filter(has_text="copiado para a área de transferência")).to_be_visible()
    clipboard = page.evaluate("navigator.clipboard.readText()")
    assert "CONTEXTO PARA IA" in clipboard
    assert "## 9. Próxima ação sugerida" in clipboard
    assert "Corrigir erro:" in clipboard
    errors.assert_clean()


def test_mobile_responsive_menu_dialog_escape_overflow_and_accessibility(ui_page):
    page, errors, server = ui_page
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(f"/projetos/{server['project_id']}/cenas")
    expect(page.locator("#scenes-tbody tr")).to_have_count(16)
    # Sem rolagem horizontal da página no celular
    overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    assert overflow <= 1, f"Overflow horizontal de {overflow}px na página de cenas"
    # Sidebar fora da tela; botão de menu abre e Escape fecha.
    sidebar = page.locator("#sidebar")
    box = sidebar.bounding_box()
    assert box is None or box["x"] + box["width"] <= 1, f"Sidebar deveria iniciar oculta: {box}"
    menu = page.locator("#menu-toggle")
    expect(menu).to_be_visible()
    expect(menu).to_have_attribute("aria-expanded", "false")
    menu.click()
    expect(menu).to_have_attribute("aria-expanded", "true")
    expect(page.locator("#sidebar-backdrop")).to_be_visible()
    expect(sidebar).to_have_class("sidebar open")
    deadline = time.monotonic() + 2.0
    box = sidebar.bounding_box()
    while time.monotonic() < deadline and (box is None or box["x"] < -1):
        page.wait_for_timeout(50)
        box = sidebar.bounding_box()
    assert box is not None and box["x"] >= -1, f"Sidebar não terminou de abrir: {box}"
    page.keyboard.press("Escape")
    expect(sidebar).not_to_have_class("sidebar open")
    expect(menu).to_have_attribute("aria-expanded", "false")
    # Abrir o diálogo de cena no celular, verificar largura, acessibilidade e Escape.
    page.locator("#btn-new-scene").click()
    dialog = page.locator("#scene-dialog")
    expect(dialog).to_be_visible()
    dbox = dialog.bounding_box()
    assert dbox is not None and dbox["x"] >= 0 and dbox["x"] + dbox["width"] <= 391, f"Diálogo fora da tela: {dbox}"
    overflow_dialog = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    assert overflow_dialog <= 1, f"Overflow horizontal de {overflow_dialog}px com diálogo aberto"
    # Todo controle visível tem rótulo acessível; todo botão visível tem nome acessível.
    unlabeled = page.evaluate(
        """
        () => Array.from(document.querySelectorAll('input:not([type=hidden]), select, textarea'))
          .filter(el => el.getClientRects().length > 0)
          .filter(el => !(el.labels && el.labels.length) && !el.getAttribute('aria-label') && !el.getAttribute('aria-labelledby') && !el.getAttribute('title'))
          .map(el => el.id || el.name || el.tagName)
        """
    )
    assert unlabeled == [], f"Controles sem rótulo acessível: {unlabeled}"
    unnamed_buttons = page.evaluate(
        """
        () => Array.from(document.querySelectorAll('button'))
          .filter(el => el.getClientRects().length > 0)
          .filter(el => !(el.innerText || '').trim() && !el.getAttribute('aria-label') && !el.getAttribute('title') && !el.getAttribute('aria-labelledby'))
          .map(el => el.id || el.className || el.outerHTML.slice(0, 80))
        """
    )
    assert unnamed_buttons == [], f"Botões sem nome acessível: {unnamed_buttons}"
    # Rótulos visíveis dos campos principais
    for label_text in ["Código da cena", "Título", "Início (segundos)", "Fim (segundos)"]:
        expect(page.locator("#scene-dialog")).to_contain_text(label_text)
    page.keyboard.press("Escape")
    expect(dialog).to_be_hidden()
    # Landmarks e skip link
    expect(page.locator("main#conteudo")).to_have_count(1)
    expect(page.locator("nav[aria-label='Seções']")).to_have_count(1)
    expect(page.locator("a.skip-link")).to_have_attribute("href", "#conteudo")
    errors.assert_clean()
