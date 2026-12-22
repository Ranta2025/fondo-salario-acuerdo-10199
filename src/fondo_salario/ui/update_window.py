"""«Actualizar el programa»: look for a new version, download it and install it."""

from __future__ import annotations

import sys
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import messagebox, ttk

from fondo_salario import __version__
from fondo_salario.paths import updates_dir
from fondo_salario.ui.background import run_in_background
from fondo_salario.ui.theme import COLOR_OK, COLOR_WARN, PALETTE, apply_style, scaled
from fondo_salario.update import install
from fondo_salario.update.download import Cancelled, UpdateError, download, fetch_release
from fondo_salario.update.manifest import RELEASES_PAGE, Release, is_newer

UNEXPECTED = "Algo salió mal. Inténtelo de nuevo."


def explain(error: BaseException) -> str:
    return str(error) if isinstance(error, UpdateError) else UNEXPECTED


class UpdateWindow(tk.Toplevel):
    def __init__(self, app, release: Release | None = None):
        super().__init__(app)
        self.app = app
        self.release: Release | None = None
        self._stop: threading.Event | None = None
        self.withdraw()
        self.title("Actualizar el programa")
        self.configure(background=PALETTE["bg"])
        self.transient(app)
        self.resizable(False, False)
        frame = ttk.Frame(self, padding=scaled(app, 22))
        frame.pack(fill="both", expand=True)
        width = scaled(app, 520)
        ttk.Label(frame, text="Actualizar el programa", style="Title.TLabel").pack(anchor="w")
        ttk.Label(frame, text=f"Versión instalada: {__version__}").pack(anchor="w", pady=scaled(app, 6))
        self.message = ttk.Label(frame, text="", style="Big.TLabel", wraplength=width, justify="left")
        self.message.pack(anchor="w", fill="x", pady=scaled(app, 6))
        self.notes = tk.Text(
            frame,
            height=8,
            width=1,
            wrap="word",
            state="disabled",
            font="TkDefaultFont",
            background=PALETTE["surface"],
            foreground=PALETTE["ink"],
            relief="flat",
            padx=scaled(app, 10),
            pady=scaled(app, 8),
        )
        self.bar = ttk.Progressbar(frame, length=width, maximum=1.0)
        self.buttons = ttk.Frame(frame)
        self.buttons.pack(side="bottom", fill="x", pady=(scaled(app, 14), 0))
        self.main_button = ttk.Button(self.buttons, style="Primary.TButton")
        self.close_button = ttk.Button(self.buttons, text="Cerrar", command=self.close)
        self.close_button.pack(side="right")
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda _e: self.close())
        self.show_release(release) if release else self.check()
        self.update_idletasks()
        x = app.winfo_rootx() + max((app.winfo_width() - self.winfo_reqwidth()) // 2, 0)
        y = app.winfo_rooty() + max((app.winfo_height() - self.winfo_reqheight()) // 4, 0)
        self.geometry(f"+{x}+{y}")
        self.deiconify()

    # -- what is shown ----------------------------------------------------------------------
    def _say(self, text: str, color: str = PALETTE["primary"]) -> None:
        self.message.configure(text=text, foreground=color)

    def _offer(self, text: str | None, command=None) -> None:
        if text is None:
            self.main_button.pack_forget()
        else:
            self.main_button.configure(text=text, command=command)
            self.main_button.pack(side="left")

    # -- look for a new version -------------------------------------------------------------
    def check(self) -> None:
        self._say("Buscando una versión nueva…")
        self._offer(None)
        self.notes.pack_forget()
        self.bar.configure(mode="indeterminate")
        self.bar.pack(fill="x")
        self.bar.start(15)
        run_in_background(self, lambda _report: fetch_release(), self._checked)

    def _checked(self, release: Release | None, error: BaseException | None) -> None:
        self.bar.stop()
        self.bar.pack_forget()
        if error is not None:
            self._say(explain(error), COLOR_WARN)
            self._offer("Buscar de nuevo", self.check)
        elif is_newer(release.version, __version__):
            self.show_release(release)
        else:
            self._say("✓ Ya tiene la última versión.", COLOR_OK)

    def show_release(self, release: Release) -> None:
        self.release = release
        self.app.new_version(release)
        self._say(f"Hay una versión nueva: {release.version}")
        self.notes.configure(state="normal")
        self.notes.delete("1.0", "end")
        self.notes.insert("1.0", release.notes or "Mejoras y correcciones.")
        self.notes.configure(state="disabled")
        self.notes.pack(fill="x")
        folder = install.installed_folder()
        if folder is None or not install.can_write(folder):
            self._offer("Abrir la página de descarga", lambda: webbrowser.open(RELEASES_PAGE))
        else:
            size = release.size / 1_000_000
            self._offer(f"Descargar e instalar ({size:.0f} MB)", self.download_and_install)

    # -- download and install ---------------------------------------------------------------
    def download_and_install(self) -> None:
        release = self.release
        stop = self._stop = threading.Event()
        self._say("Descargando… 0 %")
        self._offer(None)
        self.close_button.configure(text="Cancelar")
        self.bar.configure(mode="determinate", value=0)
        self.bar.pack(fill="x", pady=(scaled(self, 10), 0))

        def work(report) -> Path:
            package = download(release, updates_dir(), report, stop)
            return install.unpack(package, updates_dir() / f"version-{release.version}")

        run_in_background(self, work, self._downloaded, self._advance)

    def _advance(self, value: float) -> None:
        self.bar.configure(value=value)
        self._say(f"Descargando… {value * 100:.0f} %" if value < 1 else "Preparando la versión nueva…")

    def _downloaded(self, folder: Path | None, error: BaseException | None) -> None:
        stopped, self._stop = self._stop.is_set(), None
        self.bar.pack_forget()
        self.close_button.configure(text="Cerrar")
        if error is not None or stopped:
            if not stopped and not isinstance(error, Cancelled):
                self._say(explain(error), COLOR_WARN)
            self._offer("Seguir con la descarga", self.download_and_install)
            return
        self._say("Todo listo para instalar.", COLOR_OK)
        self._offer("Instalar ahora", lambda: self.app.install_update(folder))
        if messagebox.askokcancel(
            "Actualizar el programa",
            "El programa se cerrará y se abrirá solo con la versión nueva.\n"
            "Sus datos están guardados y no se tocan.",
            parent=self,
        ):
            self.app.install_update(folder)

    def close(self) -> None:
        if self._stop is not None:  # downloading: the first press only stops it
            self._stop.set()
            self._say("La descarga se detuvo. Puede seguirla cuando quiera.")
            return
        self.destroy()


def install_when_closed(installed: Path, program: str, old_process: int) -> int:
    """What the new version does when it is started to install itself. Returns the exit code."""
    install.wait_for_exit(old_process, 60)
    install.apply_update(Path(sys.executable).resolve().parent, installed, program)
    return 0


def run_installer(arguments: list[str]) -> int:
    """`--apply-update FOLDER PROGRAM PID [--quiet]`: small window while the files are replaced."""
    installed, program, process = Path(arguments[0]), arguments[1], int(arguments[2])
    if "--quiet" in arguments[3:]:  # used to test the packaged program
        try:
            return install_when_closed(installed, program, process)
        except Exception:  # noqa: BLE001 - without a console, an exception would open a window and wait
            return 1
    root = tk.Tk()
    root.title("Actualizando")
    apply_style(root)
    frame = ttk.Frame(root, padding=scaled(root, 30))
    frame.pack()
    ttk.Label(frame, text="Instalando la versión nueva…", style="Title.TLabel").pack()
    ttk.Label(frame, text="El programa se abrirá solo en un momento.").pack(pady=scaled(root, 10))
    bar = ttk.Progressbar(frame, length=scaled(root, 360), mode="indeterminate")
    bar.pack()
    bar.start(15)
    root.protocol("WM_DELETE_WINDOW", lambda: None)  # closing it would not stop the installation
    root.eval("tk::PlaceWindow . center")
    failed = []

    def finished(_result, error: BaseException | None) -> None:
        if error is not None:
            failed.append(error)
            messagebox.showerror(
                "Actualizar el programa",
                "No se pudo instalar la versión nueva. Se abrirá la anterior, que sigue como estaba.\n\n"
                f"Detalle: {error}",
                parent=root,
            )
        root.destroy()

    run_in_background(root, lambda _report: install_when_closed(installed, program, process), finished)
    root.mainloop()
    install.start_program(installed, program)
    return 1 if failed else 0
