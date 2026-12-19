"""Lanzador de Appi eléctrico: servidor local, navegador y ventana de control."""

from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

HOST = "127.0.0.1"
PORT = 5001
URL = f"http://{HOST}:{PORT}"
CREATE_NO_WINDOW = 0x08000000


def app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    here = Path(__file__).resolve().parent
    for p in (
        here,
        Path(r"C:\Users\pc\Desktop\appi electrico"),
        Path.home() / "Desktop" / "appi electrico",
        Path.home() / "Escritorio" / "appi electrico",
    ):
        if (p / "app.py").exists():
            return p
    return here


ROOT = app_dir()
ICON = ROOT / "icono.ico"
LOG = ROOT / "reports" / "servidor.log"


def puerto_abierto() -> bool:
    try:
        with socket.create_connection((HOST, PORT), timeout=0.25):
            return True
    except OSError:
        return False


def python_exe() -> Path:
    if (ROOT / "app.py").exists() and sys.executable.lower().endswith("pythonw.exe"):
        cand = Path(sys.executable).with_name("python.exe")
        if cand.exists():
            return cand
    for p in (Path(r"C:\Python314\python.exe"), Path(sys.executable), Path(shutil.which("python") or "")):
        if p and p.exists() and p.name.lower().startswith("python"):
            return p
    raise FileNotFoundError("No se encontró Python. Instálelo o use AppiElectrico.exe.")


def esperar_servidor(segundos: float = 30.0) -> bool:
    t0 = time.time()
    while time.time() - t0 < segundos:
        if puerto_abierto():
            return True
        time.sleep(0.2)
    return False


def asegurar_dependencias(py: Path) -> None:
    try:
        subprocess.check_call(
            [str(py), "-c", "import flask,docx,matplotlib"],
            cwd=str(ROOT), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=CREATE_NO_WINDOW,
        )
        return
    except subprocess.CalledProcessError:
        pass
    req = ROOT / "requirements.txt"
    subprocess.check_call([str(py), "-m", "pip", "install", "-r", str(req), "-q"], cwd=str(ROOT), creationflags=CREATE_NO_WINDOW)


def arrancar_servidor(py: Path) -> subprocess.Popen:
    LOG.parent.mkdir(exist_ok=True)
    logf = open(LOG, "a", encoding="utf-8")
    logf.write(f"\n--- inicio {time.strftime('%Y-%m-%d %H:%M:%S')} ---\n")
    logf.flush()
    return subprocess.Popen(
        [str(py), str(ROOT / "app.py")],
        cwd=str(ROOT), stdout=logf, stderr=logf, creationflags=CREATE_NO_WINDOW,
    )


def _run_flask_inprocess():
    os.chdir(str(ROOT if (ROOT / "app.py").exists() else Path(getattr(sys, "_MEIPASS", ROOT))))
    sys.path.insert(0, str(ROOT))
    if getattr(sys, "frozen", False):
        sys.path.insert(0, str(Path(sys._MEIPASS)))
    from app import app as flask_app
    flask_app.run(host=HOST, port=PORT, debug=False, threaded=True, use_reloader=False)


def interfaz(proc, nosotros: bool) -> None:
    import tkinter as tk
    from tkinter import font as tkfont

    win = tk.Tk()
    win.title("Appi eléctrico")
    win.configure(bg="#0F2A44")
    win.resizable(False, False)
    if ICON.exists():
        try:
            win.iconbitmap(str(ICON))
        except tk.TclError:
            pass
    w, h = 440, 260
    x = (win.winfo_screenwidth() - w) // 2
    y = (win.winfo_screenheight() - h) // 3
    win.geometry(f"{w}x{h}+{x}+{y}")
    title_f = tkfont.Font(family="Segoe UI", size=16, weight="bold")
    body_f = tkfont.Font(family="Segoe UI", size=10)
    small_f = tkfont.Font(family="Segoe UI", size=9)
    tk.Label(win, text="Appi eléctrico", font=title_f, fg="#E0A45C", bg="#0F2A44").pack(pady=(22, 4))
    tk.Label(win, text="IEC 62305  ·  NTC 4552  ·  RETIE (SPCR)", font=small_f, fg="#8B9BAB", bg="#0F2A44").pack()
    estado = tk.Label(win, text="Arrancando servidor…", font=body_f, fg="#E8EEF2", bg="#0F2A44")
    estado.pack(pady=14)

    def abrir():
        webbrowser.open(URL)

    def salir():
        if nosotros and proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=4)
            except subprocess.TimeoutExpired:
                proc.kill()
        win.destroy()

    btns = tk.Frame(win, bg="#0F2A44")
    btns.pack(pady=6)
    tk.Button(btns, text="Abrir en el navegador", command=abrir, bg="#C4843A", fg="#1A1208",
              relief="flat", padx=14, pady=7, font=body_f, cursor="hand2").pack(side="left", padx=6)
    tk.Button(btns, text="Salir y detener", command=salir, bg="#1E3A4F", fg="#E8EEF2",
              relief="flat", padx=14, pady=7, font=body_f, cursor="hand2").pack(side="left", padx=6)
    tk.Label(win, text="No cierre esta ventana mientras trabaja.\nAl salir se detiene el programa.",
             font=small_f, fg="#8B9BAB", bg="#0F2A44", justify="center").pack(pady=(12, 0))
    win.protocol("WM_DELETE_WINDOW", salir)

    def vigilar():
        if esperar_servidor():
            win.after(0, lambda: estado.config(text=f"En ejecución   {URL}"))
            win.after(400, abrir)
        else:
            win.after(0, lambda: estado.config(text="No arrancó. Revise reports/servidor.log"))

    threading.Thread(target=vigilar, daemon=True).start()
    win.mainloop()


def main() -> None:
    os.chdir(str(ROOT) if (ROOT / "app.py").exists() else os.getcwd())
    nosotros, proc = False, None
    if not puerto_abierto():
        if getattr(sys, "frozen", False) and not (ROOT / "app.py").exists():
            threading.Thread(target=_run_flask_inprocess, daemon=True).start()
            nosotros = False
        else:
            py = python_exe()
            try:
                asegurar_dependencias(py)
            except subprocess.CalledProcessError:
                pass
            proc = arrancar_servidor(py)
            nosotros = True
    interfaz(proc, nosotros)


if __name__ == "__main__":
    main()
