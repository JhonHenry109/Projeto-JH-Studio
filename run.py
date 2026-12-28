"""Inicia o Studio em janela própria. JH_STUDIO_NO_BROWSER=1 inicia só o servidor de desenvolvimento."""
import os
from pathlib import Path
import runpy

from app import create_app
from app.desktop_support import browser_disabled


def main():
    if browser_disabled():
        create_app().run(host="127.0.0.1", port=int(os.getenv("JH_STUDIO_PORT", "5000")),
                         debug=False, use_reloader=False, threaded=True)
        return
    script = Path(__file__).resolve().parent / "packaging" / "jh_studio_launcher.py"
    return runpy.run_path(str(script))["main"]()


if __name__ == "__main__":
    raise SystemExit(main())
