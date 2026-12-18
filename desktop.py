"""Windows desktop shell. Serve only on a successfully bound loopback socket."""

from __future__ import annotations

import logging
import os
import sys
import webbrowser
from logging.handlers import RotatingFileHandler
from multiprocessing import freeze_support
from pathlib import Path
from threading import Event, Thread

from waitress import create_server

from bleach_ixbrl.about import NAME, VERSION
from webapp.app import HOME, app, cleanup_jobs

DATA = HOME / "BLEACHiXBRL"
log = logging.getLogger(__name__)


def bind_server():
    port = int(os.getenv("BLEACH_PORT", "5577"))
    try:
        return create_server(app, host="127.0.0.1", port=port)
    except OSError:
        return create_server(app, host="127.0.0.1", port=0)


def tray_icon(url, done, window=None):
    if os.getenv("BLEACH_SYSTEM_TRAY") == "0":
        return None
    try:
        import pystray
        from PIL import Image

        def show(icon, item):
            if window:
                window.show()
                window.restore()
            else:
                webbrowser.open(url)

        def quit_app(icon, item):
            if window:
                window.destroy()
            done.set()

        image = Image.open(Path(__file__).parent / "packaging" / "bleach_ixbrl.ico")
        icon = pystray.Icon(
            "BLEACHiXBRL",
            image,
            NAME,
            pystray.Menu(
                pystray.MenuItem("Otvori", show, default=True),
                pystray.MenuItem("Zatvori", quit_app),
            ),
        )
        icon.run_detached()
        return icon
    except Exception:
        log.exception("Tray unavailable")
        return None


def run_desktop():
    cleanup_jobs()
    server = bind_server()
    url = f"http://127.0.0.1:{server.effective_port}/"
    done = Event()
    tray = None
    try:
        if os.getenv("BLEACH_NO_GUI") == "1":
            server.run()
            return
        Thread(target=server.run, daemon=True).start()
        if os.getenv("BLEACH_NATIVE_WINDOW", "1") != "0":
            try:
                import webview

                webview.settings["ALLOW_DOWNLOADS"] = True
                window = webview.create_window(
                    NAME, url, width=1180, height=835, min_size=(760, 540)
                )
                tray = tray_icon(url, done, window)
                webview.start(
                    gui="edgechromium",
                    private_mode=False,
                    storage_path=str(DATA / "webview"),
                )
                return
            except Exception:
                log.exception("WebView2 unavailable, opening default browser")
                if tray:
                    tray.stop()
        webbrowser.open(url)
        tray = tray_icon(url, done)
        if tray:
            done.wait()
        else:
            import tkinter as tk

            root = tk.Tk()
            root.title(NAME)
            tk.Button(root, text="Otvori u pregledaču", command=lambda: webbrowser.open(url)).pack(
                padx=48, pady=16
            )
            tk.Button(root, text="Zatvori", command=root.destroy).pack(pady=12)
            root.mainloop()
    finally:
        if tray:
            tray.stop()
        server.close()


def main():
    DATA.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.WARNING,
        handlers=[
            RotatingFileHandler(DATA / "app.log", maxBytes=500_000, backupCount=2, encoding="utf-8")
        ],
        format="%(asctime)s %(levelname)s %(message)s",
    )
    try:
        if "--self-test" in sys.argv or "--check-examples" in sys.argv:
            from bleach_ixbrl.selftest import check_examples, self_test

            version = self_test()
            if "--check-examples" in sys.argv:
                check_examples()
            if sys.stdout:
                print(f"{NAME} {VERSION} / Arelle {version} OK")
        else:
            run_desktop()
    except Exception:
        log.exception("Startup failed")
        if (
            not {"--self-test", "--check-examples"}.intersection(sys.argv)
            and sys.platform == "win32"
        ):
            import ctypes

            ctypes.windll.user32.MessageBoxW(
                0, f"Pokretanje nije uspelo. Proverite {DATA / 'app.log'}", NAME, 16
            )
        return 1
    return 0


if __name__ == "__main__":
    freeze_support()
    sys.exit(main())
