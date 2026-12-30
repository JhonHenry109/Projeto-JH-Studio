"""Janela Windows para a interface local. Sem API Python exposta à página."""
import ctypes
import sys
from pathlib import Path
from urllib.parse import urlsplit


def activate(title):
    user = ctypes.windll.user32
    user.FindWindowW.restype = ctypes.c_void_p
    handle = user.FindWindowW(None, title)
    if not handle:
        return False
    hwnd = ctypes.c_void_p(handle)
    if user.IsIconic(hwnd):
        user.ShowWindow(hwnd, 9)
    user.SetForegroundWindow(hwnd)
    return True


def show(title, url, stop, color):
    import webview

    origin = urlsplit(url)
    if origin.hostname != "127.0.0.1" or origin.scheme != "http":
        raise ValueError("Endereço não local.")
    webview.settings["ALLOW_DOWNLOADS"] = True
    webview.settings["ALLOW_FILE_URLS"] = False
    window = webview.create_window(
        title, url.rstrip("/") + "/?abertura=1", width=1300, height=850,
        min_size=(780, 550), background_color=color, zoomable=True,
    )

    def guard(sender, event):
        target = urlsplit(str(event.Uri))
        if (target.scheme, target.netloc) != (origin.scheme, origin.netloc):
            event.Cancel = True

    def mount():
        window.native.browser.webview.NavigationStarting += guard

    def watch():
        stop.wait()
        if not window.events.closed.is_set():
            window.destroy()

    window.events.before_show += mount
    window.events.closed += stop.set
    root = Path(__file__).resolve().parent.parent
    assets = root / "recursos" if getattr(sys, "frozen", False) else root / "packaging" / "assets"
    icon = assets / "jh_studio.ico"
    webview.start(watch, gui="edgechromium", private_mode=True, debug=False,
                  icon=str(icon) if icon.is_file() else None)
