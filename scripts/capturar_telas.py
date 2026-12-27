"""Gera capturas reais da interface do JH Studio com Microsoft Edge headless.

Usa um banco temporário e carrega o projeto demonstrativo. Não toca no banco real
(`instance/jh_studio.sqlite3`). Salva as imagens em REVISAO_CHATGPT/001_JH_STUDIO_MVP/capturas/.

Uso: .venv\\Scripts\\python.exe scripts/capturar_telas.py
Requer Playwright instalado (requirements-dev.txt) e Microsoft Edge.
"""
from __future__ import annotations

import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from werkzeug.serving import make_server  # noqa: E402

from app import create_app  # noqa: E402
from app.database import get_db  # noqa: E402
from app.services import demo_service  # noqa: E402

OUT_DIR = ROOT / "REVISAO_CHATGPT" / "001_JH_STUDIO_MVP" / "capturas"
DEMO_SRT = ROOT / "demo" / "projeto_demonstracao" / "07_legendas" / "cena_01.srt"


def main() -> int:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Playwright não está instalado neste ambiente. Instale requirements-dev.txt.")
        return 1
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="jh_capturas_") as tmp:
        app = create_app(
            {
                "TESTING": True,
                "DATABASE": str(Path(tmp) / "capturas.sqlite3"),
                "SECRET_KEY": "capturas-locais-jh-studio",
                "FFPROBE_TIMEOUT": 10,
                "SCAN_MAX_FILES": 500,
            }
        )
        with app.app_context():
            demo = demo_service.load_demo(get_db())
        server = make_server("127.0.0.1", 0, app, threaded=True)
        thread = threading.Thread(target=server.serve_forever, name="jh-capturas", daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{server.server_port}"
        pid = int(demo["project_id"])
        console_errors: list[str] = []
        page_errors: list[str] = []
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(channel="msedge", headless=True)
                context = browser.new_context(viewport={"width": 1440, "height": 1000}, locale="pt-BR")
                page = context.new_page()
                page.set_default_timeout(12000)
                page.on("pageerror", lambda error: page_errors.append(str(error)))
                page.on(
                    "console",
                    lambda message: console_errors.append(message.text)
                    if message.type == "error" and not message.text.startswith("Failed to load resource")
                    else None,
                )

                def shot(name: str) -> None:
                    page.evaluate("window.scrollTo(0, 0)")
                    page.wait_for_timeout(350)
                    path = OUT_DIR / name
                    page.screenshot(path=str(path))
                    print("Capturado:", path.relative_to(ROOT))

                # Visitar uma página do projeto define o projeto ativo na sessão.
                page.goto(f"{base}/projetos/{pid}/cenas")
                page.wait_for_selector("#scenes-tbody tr")
                page.goto(f"{base}/")
                page.wait_for_selector("#dashboard-content:not([hidden])")
                page.wait_for_selector("#status-chart .chart-row")
                shot("01_dashboard.png")

                page.goto(f"{base}/projetos")
                page.wait_for_selector(".project-card")
                shot("02_projetos.png")

                page.goto(f"{base}/projetos/{pid}/cenas")
                page.wait_for_selector("#scenes-tbody tr")
                page.wait_for_selector("#sequences-list .sequence-row")
                shot("03_cenas.png")

                page.locator('#scenes-tbody button[aria-label="Editar cena C01"]').click()
                page.wait_for_selector("#scene-dialog[open]")
                page.wait_for_selector("#scene-files-list .check-item")
                shot("04_cena_dialogo.png")
                page.locator("#scene-dialog [data-close-dialog]").first.click()
                page.wait_for_selector("#scene-dialog", state="hidden")

                page.goto(f"{base}/projetos/{pid}/roteiros")
                page.wait_for_selector("#script-form")
                page.set_input_files("#script-file", str(DEMO_SRT))
                page.locator("#script-submit").click()
                page.wait_for_selector("#script-detail .script-block")
                shot("05_roteiros_srt.png")

                page.goto(f"{base}/projetos/{pid}/arquivos")
                page.wait_for_selector("#files-tbody tr")
                shot("06_arquivos.png")

                page.goto(f"{base}/projetos/{pid}/versoes")
                page.wait_for_selector("#versions-list .version-card, #versions-list .version-row, #versions-list > *")
                page.wait_for_timeout(450)
                shot("07_versoes.png")

                page.goto(f"{base}/projetos/{pid}/checkpoints")
                page.wait_for_selector("#checkpoints-tbody tr")
                shot("08_checkpoints.png")
                page.locator("#checkpoints-tbody tr").first.get_by_role("button", name="Detalhes").click()
                page.wait_for_selector("#checkpoint-detail-dialog[open]")
                page.wait_for_selector("#checkpoint-detail-body .details-block")
                shot("09_checkpoint_detalhe.png")
                page.keyboard.press("Escape")
                page.wait_for_selector("#checkpoint-detail-dialog", state="hidden")

                page.goto(f"{base}/projetos/{pid}/renderizacoes")
                page.wait_for_selector("#renders-tbody tr")
                shot("10_renderizacoes.png")

                page.goto(f"{base}/projetos/{pid}/validacao")
                page.wait_for_selector("#validation-content:not([hidden])")
                page.wait_for_selector("#validation-issues .issue")
                page.screenshot(path=str(OUT_DIR / "11_validacao.png"), full_page=True)
                print("Capturado:", (OUT_DIR / "11_validacao.png").relative_to(ROOT))

                page.goto(f"{base}/projetos/{pid}/relatorios")
                page.locator("#report-preview").filter(has_text="Relatório").wait_for()
                page.locator("#btn-generate-context").click()
                page.locator("#report-meta").filter(has_text=".txt").wait_for()
                page.locator("#report-preview").filter(has_text="CONTEXTO PARA IA").wait_for()
                shot("12_relatorios_contexto_ia.png")
                context.close()

                mobile = browser.new_context(viewport={"width": 390, "height": 844}, locale="pt-BR")
                mobile_page = mobile.new_page()
                mobile_page.set_default_timeout(12000)
                mobile_page.goto(f"{base}/projetos/{pid}/cenas")
                mobile_page.wait_for_selector("#scenes-tbody tr")
                mobile_page.wait_for_timeout(350)
                mobile_path = OUT_DIR / "13_mobile_cenas.png"
                mobile_page.screenshot(path=str(mobile_path))
                print("Capturado:", mobile_path.relative_to(ROOT))
                mobile.close()
                browser.close()
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)
        if page_errors or console_errors:
            print("Erros de página:", page_errors)
            print("Erros no console:", console_errors)
            return 2
    print("Capturas concluídas sem erros de JavaScript ou CSP.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
