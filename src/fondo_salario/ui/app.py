"""Main window (tkinter). All user-facing text is Spanish; the layout targets older, non-technical users."""

from __future__ import annotations

import shutil
import sqlite3
import sys
import tkinter as tk
import traceback
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from fondo_salario import __version__
from fondo_salario.paths import (
    app_data_dir,
    asset_path,
    copies_dir,
    default_project_path,
    missing_project,
    remember_project,
    remembered_project,
    updates_dir,
    user_guide,
)
from fondo_salario.persistence.safety import copies_folder, daily_copy, existing_copies, newest_readable_copy
from fondo_salario.persistence.sqlite_repo import NotAProjectError, ProjectStore
from fondo_salario.ui.background import run_in_background
from fondo_salario.ui.controller import Controller
from fondo_salario.ui.preferences import load_preferences, save_preferences
from fondo_salario.ui.progress import project_steps
from fondo_salario.ui.system import WINDOWS, SingleInstance, open_file, prepare_windows
from fondo_salario.ui.tabs.parameters import ParametersTab
from fondo_salario.ui.tabs.results import ResultsTab
from fondo_salario.ui.tabs.structure import StructureTab
from fondo_salario.ui.tabs.workers import WorkersTab
from fondo_salario.ui.theme import COLOR_HINT, COLOR_OK, COLOR_WARN, apply_style, scaled, text_sizes_that_fit
from fondo_salario.ui.widgets import FlowBar
from fondo_salario.update import install
from fondo_salario.update.manifest import Release, is_newer

APP_TITLE = "Fondo de salario — Acuerdo 10199/2025"
FILETYPES = [("Proyecto de fondo de salario", "*.fsal")]
NOTICE_SECONDS = 12
PARAMETERS, STRUCTURE, WORKERS, RESULTS = (
    "1. Parámetros",
    "2. Áreas y cargos",
    "3. Trabajadores",
    "4. Resultados",
)


class App(tk.Tk):
    def __init__(self, project_path: str | Path | None = None):
        super().__init__(className="FondoSalario")
        self.withdraw()  # shown when it is complete, instead of being drawn piece by piece
        self._preferences_path = app_data_dir() / "preferencias.json"
        self.preferences = load_preferences(self._preferences_path)
        self.preferences.font_size = min(self.preferences.font_size, text_sizes_that_fit(self)[-1])
        apply_style(self, self.preferences.font_size)
        self.title(APP_TITLE)
        self._set_icon()
        self.store: ProjectStore | None = None
        self.ctl: Controller | None = None
        self.project_path: Path | None = None
        self._current_tab: ttk.Frame | None = None
        self._notice_timer: str | None = None
        self._reporting_error = False
        self._release: Release | None = None

        self._build_toolbar()
        self._build_footer()
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=scaled(self, 12), pady=(scaled(self, 4), 0))
        self.tabs = {
            PARAMETERS: ParametersTab(self),
            STRUCTURE: StructureTab(self),
            WORKERS: WorkersTab(self),
            RESULTS: ResultsTab(self),
        }
        for title, tab in self.tabs.items():
            self.notebook.add(tab, text=title)
        self.notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed)
        self._build_menu()
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.bind_all("<Control-s>", lambda _e: self.save())
        self.bind("<Control-z>", self._on_undo_key)
        self.bind("<Control-plus>", lambda _e: self.change_text_size(1))
        self.bind("<Control-minus>", lambda _e: self.change_text_size(-1))
        self.bind("<F1>", lambda _e: self.open_guide())
        width, height = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f"{min(1280, width)}x{min(760, height - 60)}")
        self.minsize(min(900, width), min(560, height - 60))
        self.deiconify()
        self._maximize()
        if project_path:
            self.open_project(project_path)
        else:
            self.open_start_project()

    def _set_icon(self) -> None:
        """Window and taskbar icon from the bundled assets; never fatal if Tk refuses it."""
        try:
            png = asset_path("icon.png")
            if png.is_file():
                self._icon_image = tk.PhotoImage(master=self, file=str(png))
                self.iconphoto(True, self._icon_image)
        except tk.TclError:
            pass
        if WINDOWS:
            try:
                ico = asset_path("icon.ico")
                if ico.is_file():
                    self.iconbitmap(default=str(ico))
            except tk.TclError:
                pass

    def _maximize(self) -> None:
        try:
            self.state("zoomed")  # Windows
        except tk.TclError:
            try:
                self.attributes("-zoomed", True)  # Linux
            except tk.TclError:
                pass

    # -- chrome ---------------------------------------------------------------------------
    def _build_toolbar(self) -> None:
        bar = FlowBar(self)
        bar.pack(fill="x", padx=scaled(self, 12), pady=(scaled(self, 8), 0))
        style = "Toolbar.TButton"
        bar.button("Cargar proyecto…", self.ask_open_project, style)
        bar.button("Guardar una copia…", self.save_copy, style)
        self.undo_button = bar.button("↶ Deshacer", self.undo, style)
        bar.spring()
        bar.button("Letra −", lambda: self.change_text_size(-1), style)
        bar.button("Letra +", lambda: self.change_text_size(1), style)
        bar.button("Ayuda", self.open_guide, style)
        self.update_button = bar.button("Actualizar", self.show_updates, style)

    def _build_footer(self) -> None:
        # packed from the bottom up, before the notebook, so it is always visible
        nav = ttk.Frame(self, padding=(scaled(self, 12), scaled(self, 8)))
        nav.pack(side="bottom", fill="x")
        self.back_button = ttk.Button(nav, style="Toolbar.TButton", command=lambda: self._step(-1))
        self.back_button.pack(side="left")
        self.next_button = ttk.Button(nav, style="Primary.TButton", command=lambda: self._step(1))
        self.next_button.pack(side="right")
        self.status = ttk.Label(nav, text="", style="Status.TLabel", anchor="center")
        self.status.pack(side="left", fill="x", expand=True, padx=scaled(self, 12))

    def _build_menu(self) -> None:
        menu = tk.Menu(self)
        file_menu = tk.Menu(menu, tearoff=False)
        file_menu.add_command(label="Cargar proyecto…", command=self.ask_open_project)
        file_menu.add_command(label="Guardar", accelerator="Ctrl+S", command=self.save)
        file_menu.add_command(label="Guardar una copia…", command=self.save_copy)
        file_menu.add_command(label="Recuperar una copia automática…", command=self.recover_copy)
        file_menu.add_separator()
        file_menu.add_command(label="Exportar a Excel…", command=self.export)
        file_menu.add_command(label="Diagnóstico (Word)…", command=self.export_diagnostic)
        file_menu.add_command(label="Guardar plantilla de importación…", command=self.save_template)
        file_menu.add_separator()
        file_menu.add_command(label="Vaciar trabajadores…", command=lambda: self.clear(WORKERS))
        file_menu.add_command(
            label="Vaciar áreas, cargos y trabajadores…", command=lambda: self.clear(STRUCTURE)
        )
        file_menu.add_separator()
        file_menu.add_command(label="Salir", command=self.on_close)
        menu.add_cascade(label="Archivo", menu=file_menu)
        help_menu = tk.Menu(menu, tearoff=False)
        help_menu.add_command(label="Guía de uso", accelerator="F1", command=self.open_guide)
        help_menu.add_command(label="Actualizar el programa…", command=self.show_updates)
        help_menu.add_separator()
        help_menu.add_command(label="Acerca del programa", command=self.show_about)
        menu.add_cascade(label="Ayuda", menu=help_menu)
        self.configure(menu=menu)

    def _step(self, delta: int) -> None:
        index = self.notebook.index(self.notebook.select()) + delta
        if 0 <= index < len(self.tabs):
            self.notebook.select(index)

    def go_to(self, index: int) -> None:
        self.notebook.select(index)

    def _refresh_navigation(self) -> None:
        """Buttons that say where they lead, and a mark in the steps that are ready."""
        titles = list(self.tabs)
        index = self.notebook.index(self.notebook.select())
        self.back_button.configure(
            text=f"‹  {titles[index - 1]}" if index else "‹  Anterior",
            state="normal" if index else "disabled",
        )
        last = index == len(titles) - 1
        self.next_button.configure(
            text="Siguiente  ›" if last else f"{titles[index + 1]}  ›", state="disabled" if last else "normal"
        )
        for title, step in zip(titles, project_steps(self.ctl.project, self.ctl.calculation()), strict=True):
            self.notebook.tab(self.tabs[title], text=f"{title} ✓" if step.done else title)

    def update_status(self) -> None:
        self._cancel_notice()
        if self.ctl is None:
            self.status.configure(text="Ningún proyecto abierto.", foreground=COLOR_HINT)
            return
        name = self.project_path.name if self.project_path else ""
        pending = self.ctl.dirty or self.tabs[PARAMETERS].edited
        if pending:
            self.status.configure(text=f"Proyecto: {name}   ● Hay cambios sin guardar", foreground=COLOR_WARN)
        else:
            self.status.configure(text=f"Proyecto: {name}   ✓ Todo guardado", foreground=COLOR_OK)
        self.title(f"{'* ' if pending else ''}{APP_TITLE} — {name}")
        self.undo_button.configure(state="normal" if pending or self.ctl.undo_label else "disabled")

    def _cancel_notice(self) -> None:
        if self._notice_timer is not None:
            self.after_cancel(self._notice_timer)
            self._notice_timer = None

    def notify(self, text: str) -> None:
        """Message in the status line for a few seconds, without stopping the user."""
        self.update_status()
        self.status.configure(text=text, foreground=COLOR_HINT)
        self._notice_timer = self.after(NOTICE_SECONDS * 1000, self.update_status)

    def notify_undoable(self, text: str) -> None:
        self.notify(f"{text} Si fue un error, pulse «↶ Deshacer».")

    # -- text size --------------------------------------------------------------------------
    def change_text_size(self, delta: int) -> None:
        sizes = text_sizes_that_fit(self)
        index = sizes.index(self.preferences.font_size) + delta
        if not 0 <= index < len(sizes):
            limit = "más grande que cabe en esta pantalla" if delta > 0 else "más pequeña"
            self.notify(f"Esta es la letra {limit}.")
            return
        self.preferences.font_size = sizes[index]
        save_preferences(self._preferences_path, self.preferences)
        apply_style(self, self.preferences.font_size)
        for tab in self.tabs.values():
            if hasattr(tab, "rescale"):
                tab.rescale()

    # -- tabs -----------------------------------------------------------------------------
    def _on_tab_changed(self, _event=None) -> None:
        if self.ctl is None:
            return
        current = self.nametowidget(self.notebook.select())
        previous = self._current_tab
        if isinstance(previous, ParametersTab) and current is not previous and not previous.apply():
            self.notebook.select(previous)
            return
        self._current_tab = current
        self._refresh_navigation()

    def _apply_pending_parameters(self) -> bool:
        params = self.tabs[PARAMETERS]
        if not params.apply():
            self.notebook.select(params)
            return False
        return True

    # -- project lifecycle ----------------------------------------------------------------
    def open_start_project(self) -> None:
        """Open the one project the app uses: the remembered one, or its own (created on first run)."""
        missing = missing_project()
        remembered = remembered_project()
        if not self.open_project(remembered) and remembered != default_project_path():
            self.open_project(default_project_path())
        if missing is not None:
            text = (
                f"No se encontró el proyecto que usaba:\n{missing}\n\n"
                "Si está en una memoria USB, conéctela y vuelva a abrir el programa. Mientras tanto se abrió "
                "el proyecto propio del programa; sus datos no se han perdido."
            )
            self.after(300, lambda: messagebox.showwarning(APP_TITLE, text, parent=self))

    def confirm_leave(self) -> bool:
        """Store what is being typed; ask only when it cannot be stored. False: stay in the program."""
        if self.ctl is None:
            return True
        params = self.tabs[PARAMETERS]
        try:
            if params.apply_if_valid():
                self.ctl.save()
                return True
        except (OSError, sqlite3.Error) as error:  # never trap the user in a window that cannot save
            return messagebox.askyesno(
                APP_TITLE,
                f"No se pudo guardar el último cambio:\n{error}\n\nSi el proyecto está en una memoria USB, "
                "conéctela y pulse «No» para volver a intentarlo.\n\n¿Desea continuar sin guardarlo?",
                icon="warning",
                default="no",
                parent=self,
            )
        try:
            params.typed_settings()
            problem = ""
        except ValueError as error:
            problem = str(error)
        if not messagebox.askyesno(
            "Parámetros",
            f"Hay un dato en Parámetros que no se puede guardar:\n{problem}\n\n"
            "¿Desea continuar sin guardar ese cambio?",
            icon="warning",
            default="no",
            parent=self,
        ):
            self.notebook.select(params)
            return False
        params.edited = False
        return True

    def ask_file(self, title: str, filetypes: list, folder: str | Path | None = None) -> str:
        path = filedialog.askopenfilename(
            parent=self, title=title, filetypes=filetypes, initialdir=folder or self._last_folder()
        )
        if path and folder is None:
            self._remember_folder(path)
        return path or ""

    def ask_save(self, title: str, name: str, filetype: tuple[str, str]) -> str:
        path = filedialog.asksaveasfilename(
            parent=self,
            title=title,
            defaultextension=filetype[1].lstrip("*"),
            initialfile=name,
            initialdir=self._last_folder(),
            filetypes=[filetype],
        )
        if path:
            self._remember_folder(path)
        return path or ""

    def _last_folder(self) -> str:
        documents = Path.home() / "Documents"
        for folder in (self.preferences.last_folder, documents):
            if folder and Path(folder).is_dir():
                return str(folder)
        return str(Path.home())

    def _remember_folder(self, path: str) -> None:
        self.preferences.last_folder = str(Path(path).parent)
        save_preferences(self._preferences_path, self.preferences)

    def ask_open_project(self) -> None:
        if not self.confirm_leave():
            return
        path = self.ask_file("Cargar proyecto", FILETYPES)
        if path:
            self.open_project(path, remember=True)

    def open_project(self, path: str | Path, remember: bool = False) -> bool:
        """Open a project with autosave; `remember` makes it the one opened on every start."""
        path = Path(path)
        recovered = None
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            try:
                store = ProjectStore(path, autosave=True)
            except NotAProjectError:
                if path != default_project_path():
                    raise
                recovered = self._set_damaged_project_aside(path)
                store = ProjectStore(path, autosave=True)
            controller = Controller(store)
        except (ValueError, ArithmeticError, OSError, sqlite3.Error) as error:
            messagebox.showerror(APP_TITLE, f"No se pudo abrir el proyecto:\n{path}\n\n{error}", parent=self)
            return False
        if self.store:
            self.store.close()
        self.store, self.ctl = store, controller
        self.project_path = path
        daily_copy(store, copies_dir())
        if remember:
            remember_project(self.project_path)
        for tab in self.tabs.values():
            if hasattr(tab, "tree"):  # areas of another project: nothing to keep from the previous view
                tab.tree.delete(*tab.tree.get_children())
        self.tabs[PARAMETERS].edited = False
        self._current_tab = None
        self.notebook.select(0)
        self.changed()
        if recovered is not None:
            messagebox.showwarning(APP_TITLE, recovered, parent=self)
        return True

    def _set_damaged_project_aside(self, path: Path) -> str:
        """The app's own project cannot be read: keep it apart and go on with the newest safety copy."""
        aside = path.with_name(f"{path.stem}-dañado-{datetime.now():%Y%m%d-%H%M%S}{path.suffix}")
        recovered = path.with_name(path.name + ".recuperado")
        copy = newest_readable_copy(copies_folder(copies_dir(), path))
        if copy is not None:
            shutil.copyfile(copy, recovered)  # complete before anything is moved: the disk may be full
        path.rename(aside)
        if copy is not None:
            recovered.replace(path)
            result = f"Se recuperó la {copy.stem}."
        else:
            result = "No había copias automáticas, así que se empezó un proyecto vacío."
        return (
            f"El archivo del proyecto estaba dañado. {result}\n\nEl archivo dañado se conservó en:\n{aside}"
        )

    def recover_copy(self) -> None:
        """Bring back the content of an automatic safety copy (it can be undone)."""
        if self.store is None or not self._apply_pending_parameters():
            return
        folder = copies_folder(copies_dir(), self.store.path)
        if not existing_copies(folder):
            messagebox.showinfo(
                "Copias automáticas",
                "Todavía no hay copias automáticas. El programa guarda una cada día que lo abre.",
                parent=self,
            )
            return
        path = self.ask_file("Elija la copia por su fecha", FILETYPES, folder)
        if not path:
            return
        try:
            with ProjectStore(path) as copy:
                project = copy.load()
            self.ctl.replace_project(project, "recuperar una copia")
        except (ValueError, ArithmeticError, OSError, sqlite3.Error) as error:
            messagebox.showerror("Copias automáticas", f"No se pudo leer la copia:\n{error}", parent=self)
            return
        self.changed()
        self.notify_undoable(f"Se recuperó «{Path(path).stem}».")

    def undo(self) -> None:
        if self.ctl is None:
            return
        params = self.tabs[PARAMETERS]
        if params.edited:  # the last thing done was typing: that is what goes back, not an older change
            params.edited = False
            self.changed()
            self.notify("Se deshizo lo que estaba escribiendo en Parámetros.")
            return
        label = self.ctl.undo()
        self.changed()
        if label:
            self.notify(f"Se deshizo: {label}.")

    def _on_undo_key(self, event) -> None:
        if event.widget.winfo_class() not in ("TEntry", "TCombobox"):  # there it is for the typed text
            self.undo()

    def save(self) -> bool:
        if self.ctl is None:
            return False
        if not self._apply_pending_parameters():
            return False
        self.ctl.save()
        self.update_status()
        return True

    def save_copy(self) -> None:
        if self.store is None or not self._apply_pending_parameters():
            return
        name = f"{self.store.path.stem} {datetime.now():%Y-%m-%d}.fsal"
        path = self.ask_save("Guardar una copia del proyecto", name, FILETYPES[0])
        if not path:
            return
        try:
            self.store.backup_to(path)
        except (OSError, ValueError, sqlite3.Error) as error:
            messagebox.showerror(APP_TITLE, f"No se pudo guardar la copia:\n{error}", parent=self)
            return
        self.update_status()
        messagebox.showinfo(
            APP_TITLE,
            f"Copia guardada en:\n{path}\n\nEl programa sigue trabajando con su proyecto de siempre.",
            parent=self,
        )

    # -- documents --------------------------------------------------------------------------
    def _write_document(self, title: str, path: str, write, done: str, program: str) -> None:
        try:
            write(path)
        except OSError as error:
            messagebox.showerror(
                title, f"No se pudo guardar el archivo. ¿Está abierto en {program}?\n{error}", parent=self
            )
            return
        if messagebox.askyesno(title, f"{done}\n{path}\n\n¿Desea abrirlo ahora?", parent=self):
            if not open_file(path):
                messagebox.showinfo(title, "No se pudo abrir. Búsquelo en la carpeta indicada.", parent=self)

    def export(self) -> None:
        if self.ctl is None or not self._apply_pending_parameters():
            return
        path = self.ask_save("Guardar informe de Excel", "fondo-de-salario.xlsx", ("Excel", "*.xlsx"))
        if path:
            self._write_document("Exportar", path, self.ctl.export, "Informe guardado en:", "Excel")

    def export_diagnostic(self) -> None:
        if self.ctl is None or not self._apply_pending_parameters():
            return
        diagnostic = self.ctl.diagnostic()
        if diagnostic.total_amount <= 0 or not diagnostic.beneficiaries:
            messagebox.showinfo(
                "Diagnóstico",
                "Todavía no hay a quién pagar: indique el monto real en el paso 1, y en el paso 3 marque "
                "el derecho a cobro de los trabajadores.",
                parent=self,
            )
            return
        path = self.ask_save("Guardar el diagnóstico", "diagnostico.docx", ("Documento de Word", "*.docx"))
        if path:
            self._write_document(
                "Diagnóstico", path, self.ctl.export_diagnostic, "Diagnóstico guardado en:", "Word"
            )

    def save_template(self) -> None:
        if self.ctl is None:
            return
        path = self.ask_save(
            "Guardar plantilla de importación", "plantilla-fondo-salario.xlsx", ("Excel", "*.xlsx")
        )
        if path:
            self._write_document(
                "Plantilla",
                path,
                self.ctl.save_template,
                "Llene las hojas «Áreas y cargos» y «Trabajadores» sin cambiar los títulos y luego "
                "impórtelas.\n\nPlantilla guardada en:",
                "Excel",
            )

    def clear(self, tab: str) -> None:
        if self.ctl is not None:
            self.tabs[tab].clear_all()

    # -- help and updates ---------------------------------------------------------------------
    def open_guide(self) -> None:
        guide = user_guide()
        if guide is None or not open_file(guide):
            messagebox.showinfo(
                "Ayuda",
                "No se encontró la guía. Está en la carpeta del programa: «Guia de uso.pdf».",
                parent=self,
            )

    def show_about(self) -> None:
        messagebox.showinfo(
            "Acerca del programa",
            f"{APP_TITLE}\nVersión {__version__}\n\nSus datos están en:\n{self.project_path}",
            parent=self,
        )

    def show_updates(self) -> None:
        from fondo_salario.ui.update_window import UpdateWindow

        window = getattr(self, "_update_window", None)
        if window is not None and window.winfo_exists():
            window.lift()
            window.focus_set()
            return
        self._update_window = UpdateWindow(self, self._release)

    def new_version(self, release: Release) -> None:
        """Make the «Actualizar» button stand out: there is something to install."""
        self._release = release
        self.update_button.configure(text=f"● Versión nueva {release.version}", style="Accent.TButton")

    def look_for_updates(self) -> None:
        """Quiet check when the program starts: without internet nothing is said."""
        from fondo_salario.update.download import fetch_release

        def checked(release: Release | None, error: BaseException | None) -> None:
            if error is None and is_newer(release.version, __version__):
                self.new_version(release)

        run_in_background(self, lambda _report: fetch_release(), checked)

    def install_update(self, new_folder: Path) -> None:
        """Hand over to the new version, which replaces this one as soon as it closes."""
        installed = install.installed_folder()
        if installed is None or not self.confirm_leave():
            return
        try:
            install.start_installer(new_folder, installed, Path(sys.executable).name)
        except OSError as error:
            messagebox.showerror(
                "Actualizar el programa", f"No se pudo iniciar la instalación:\n{error}", parent=self
            )
            return
        self.destroy()

    def greet_new_version(self) -> None:
        """After an update: say so, once."""
        previous, self.preferences.last_version = self.preferences.last_version, __version__
        if previous == __version__:
            return
        save_preferences(self._preferences_path, self.preferences)
        if previous:
            self.notify(f"El programa se actualizó a la versión {__version__}.")

    def clean_updates(self) -> None:
        """Delete what earlier updates left behind; a download that was cut (`.part`) can still go on."""
        window = getattr(self, "_update_window", None)
        if not updates_dir().is_dir() or (window is not None and window.winfo_exists()):
            return
        for item in updates_dir().iterdir():
            if item.is_dir():
                shutil.rmtree(item, ignore_errors=True)
            elif item.suffix != ".part" or f"-{__version__}." in item.name:
                try:
                    item.unlink()
                except OSError:
                    pass

    # -- errors and closing ---------------------------------------------------------------------
    def report_callback_exception(self, kind, error, trace) -> None:
        """Any unexpected failure of a button: write it down, explain it and show what is really stored."""
        if self._reporting_error:
            return
        self._reporting_error = True
        try:
            details = "".join(traceback.format_exception(kind, error, trace))
            if sys.stderr is not None:  # the packaged program has no console
                sys.stderr.write(details)
            log = app_data_dir() / "errores.log"
            try:
                log.parent.mkdir(parents=True, exist_ok=True)
                if log.exists() and log.stat().st_size > 500_000:
                    log.unlink()
                with log.open("a", encoding="utf-8") as file:
                    file.write(f"\n[{datetime.now():%Y-%m-%d %H:%M:%S}] {__version__}\n{details}")
            except OSError:
                pass
            if isinstance(error, sqlite3.Error):
                text = (
                    "No se pudo guardar el último cambio. Compruebe que el disco no esté lleno y, si el "
                    "proyecto está en una memoria USB, que siga conectada."
                )
            else:
                text = "Algo salió mal con la última acción. Lo que ya estaba guardado sigue a salvo."
            messagebox.showerror(APP_TITLE, f"{text}\n\nDetalle: {error}", parent=self)
            try:
                if self.ctl is not None:
                    self.ctl.refresh()
                    self.changed()
            except (sqlite3.Error, tk.TclError):
                pass
        finally:
            self._reporting_error = False

    def on_close(self) -> None:
        if self.confirm_leave():
            self.destroy()

    def destroy(self) -> None:
        # always release the project file (Windows cannot delete or move a file that is still open)
        if self.store is not None:
            self.store.close()
            self.store = None
            self.ctl = None
        super().destroy()

    # -- refresh --------------------------------------------------------------------------
    def changed(self) -> None:
        for tab in self.tabs.values():
            tab.refresh()
        self._refresh_navigation()
        self.update_status()


def selftest() -> int:
    """Open the main window on a throwaway project and close it; used to check a packaged build starts."""
    import tempfile

    with tempfile.TemporaryDirectory() as folder:
        window = App(Path(folder) / "selftest.fsal")
        window.update()
        window.destroy()
    return 0


def selftest_connection() -> int:
    """Used to check that a packaged build can open a secure connection to GitHub (any answer is good)."""
    from fondo_salario.update.download import NO_CONNECTION, UpdateError, fetch_release

    try:
        fetch_release()
    except UpdateError as error:
        return 1 if str(error) == NO_CONNECTION else 0
    return 0


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args[:1] == ["--selftest"]:
        return selftest()
    if args[:1] == ["--selftest-connection"]:
        return selftest_connection()
    prepare_windows()
    if args[:1] == ["--apply-update"]:
        from fondo_salario.ui.update_window import run_installer

        return run_installer(args[1:])
    instance = SingleInstance(app_data_dir())
    if not instance.acquire():
        shown = instance.show_the_open_one()
        if args:  # never leave the user in front of another project believing it is the one they asked for
            root = tk.Tk()
            root.withdraw()
            messagebox.showwarning(
                APP_TITLE,
                f"El programa ya estaba abierto, así que no se abrió:\n{args[0]}\n\n"
                "Si no es el proyecto que tiene en pantalla, use «Cargar proyecto…» en esa ventana.",
            )
            root.destroy()
            return 1
        if not shown:
            root = tk.Tk()
            root.withdraw()
            messagebox.showinfo(APP_TITLE, "El programa ya está abierto. Búsquelo en la barra de tareas.")
            root.destroy()
        return 0
    try:
        window = App(args[0] if args else None)
        instance.remember_window(window.wm_frame())
        window.greet_new_version()
        if install.installed_folder() is not None:
            window.after(2000, window.look_for_updates)
            window.after(60_000, window.clean_updates)  # the installer that opened this may still be closing
        window.mainloop()
    finally:
        instance.release()
    return 0
