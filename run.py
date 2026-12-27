"""Inicia o servidor local do JH Studio em 127.0.0.1 (loopback).

Uso: .venv\\Scripts\\python.exe run.py
O navegador padrão é aberto automaticamente quando /api/health confirma que o
servidor está pronto. Defina JH_STUDIO_NO_BROWSER=1 para não abrir o navegador.
"""
from __future__ import annotations

import os
import threading

from app import create_app
from app.desktop_support import browser_disabled, open_browser, wait_for_jh_studio


def _open_browser_when_ready(host: str, port: int) -> None:
    if browser_disabled():
        return
    if wait_for_jh_studio(port, timeout=25.0, interval=0.2):
        url = f"http://{host}:{port}"
        if open_browser(url):
            print(f"Navegador padrão aberto em {url}")
        else:
            print(f"Não foi possível abrir o navegador automaticamente. Acesse {url}")
    else:
        print("O servidor não respondeu à verificação de saúde; o navegador não foi aberto.")


def main() -> None:
    app = create_app()
    host = "127.0.0.1"
    try:
        port = int(os.environ.get("JH_STUDIO_PORT", "5000"))
    except ValueError:
        port = 5000
    url = f"http://{host}:{port}"
    print(f"JH Studio iniciado em {url}")
    print("Pressione Ctrl+C para encerrar.")
    if not browser_disabled():
        threading.Thread(
            target=_open_browser_when_ready, args=(host, port), name="jh-open-browser", daemon=True
        ).start()
    app.run(host=host, port=port, debug=False, use_reloader=False, threaded=True)


if __name__ == "__main__":
    main()
