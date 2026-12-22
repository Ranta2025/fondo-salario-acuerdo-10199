"""Step 3: the workers, grouped by area, and who has the right to collect."""

from __future__ import annotations

import tkinter as tk
import unicodedata
from tkinter import messagebox, ttk

from fondo_salario.domain.models import MAX_DAYS, MAX_SENIORITY, Worker
from fondo_salario.domain.scales import parse_roman, to_roman
from fondo_salario.ui import forms
from fondo_salario.ui.controller import amount_sums, coefficient_sums
from fondo_salario.ui.forms import Field
from fondo_salario.ui.importing import import_with_confirmation, workers_plan_text
from fondo_salario.ui.theme import scaled
from fondo_salario.ui.values import (
    CONTRIBUTION_CHOICES,
    ROMANS,
    area_choices,
    contribution_from_text,
    contribution_label,
    parse_int,
)
from fondo_salario.ui.widgets import (
    Column,
    FlowBar,
    fit_columns,
    group_text,
    hint,
    make_tree,
    money_text,
    more_button,
    remember_view,
    restore_view,
    show_row,
    striped,
)

COLUMNS = [
    Column("ci", "Carné", "00000000000"),
    Column("position", "Cargo", "Técnico en Gestión", "w", stretch=True),
    Column("group", "Grupo", "XVIII", "center"),
    Column("years", "Años", "60"),
    Column("days", "Días", "1000"),
    Column("contribution", "Contrib.", "5"),
    Column("eligible", "¿Cobra?", "No", "center"),
    Column("coef", "Coefic.", "100.00"),
    Column("amount", "A cobrar", "100,000.00"),
]
SEARCH_DELAY = 200  # milliseconds without typing before the list is filtered


def is_worker_row(iid: str) -> bool:
    """In the workers list a worker's row id is its numeric id; area headings are «a<id>»."""
    return iid.isdigit()


def searchable(text: str) -> str:
    """Without accents or capitals, so that «jose» finds «José»."""
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


class WorkersTab(ttk.Frame):
    ALL = "(Todas las áreas)"

    def __init__(self, app):
        super().__init__(app.notebook, padding=scaled(app, 14))
        self.app = app
        self._search_timer: str | None = None
        hint(
            self,
            "Dé derecho a cobro solo a quienes asumen las tareas de una plaza vacante. "
            "Puede marcar varios trabajadores con la tecla Ctrl.",
        )
        bar = FlowBar(self)
        bar.pack(fill="x", pady=(0, scaled(app, 8)))
        bar.button("+ Agregar", self.add)
        bar.button("Editar", self.edit)
        bar.button("Eliminar", self.delete, style="Danger.TButton")
        bar.button("✓ Dar derecho a cobro", self.grant_right, extra_gap=14)
        bar.button("Quitar derecho", self.revoke_right)
        bar.button("Importar desde Excel…", self.import_file, extra_gap=14)
        more_button(
            bar,
            [
                ("Guardar una plantilla de Excel vacía…", app.save_template),
                ("Abrir todas las áreas", lambda: self.open_all(True)),
                ("Cerrar todas las áreas", lambda: self.open_all(False)),
                ("Vaciar la lista de trabajadores…", self.clear_all),
            ],
        )
        filters = FlowBar(self)
        filters.pack(fill="x", pady=(0, scaled(app, 8)))
        filters.label("Buscar:")
        self.search = tk.StringVar()
        self.search.trace_add("write", self._on_search)
        filters.add(ttk.Entry(filters, textvariable=self.search, width=20))
        filters.label("Área:", extra_gap=6)
        self.area_filter = tk.StringVar(value=self.ALL)
        self.combo = ttk.Combobox(filters, textvariable=self.area_filter, state="readonly", width=26)
        filters.add(self.combo)
        filters.label("Mostrar:", extra_gap=6)
        self.right_filter = tk.StringVar(value="Todos")
        right_combo = ttk.Combobox(
            filters,
            textvariable=self.right_filter,
            values=["Todos", "Con derecho", "Sin derecho"],
            state="readonly",
            width=12,
        )
        filters.add(right_combo)
        for combo in (self.combo, right_combo):
            combo.bind("<<ComboboxSelected>>", lambda _e: self.refresh())
        filters.button("Ver todos", self.clear_filters)
        self.count = filters.label("", extra_gap=6)
        self.count.configure(style="Hint.TLabel")
        self.tree = make_tree(self, COLUMNS, show="tree headings")
        self.tree.heading("#0", text="Área / trabajador", anchor="w")
        self.tree.bind("<Double-1>", self._on_double_click)
        self.tree.bind("<Return>", lambda _e: self.edit())
        self.tree.bind("<Delete>", lambda _e: self.delete())

    def rescale(self) -> None:
        fit_columns(self.tree)

    def open_all(self, opened: bool) -> None:
        for iid in self.tree.get_children():
            self.tree.item(iid, open=opened)

    def _on_double_click(self, event) -> None:
        if is_worker_row(self.tree.identify_row(event.y)):  # on an area heading it only opens
            self.edit()

    def _on_search(self, *_args) -> None:
        if self._search_timer is not None:
            self.after_cancel(self._search_timer)
        self._search_timer = self.after(SEARCH_DELAY, self._search_now)

    def destroy(self) -> None:
        if self._search_timer is not None:
            self.after_cancel(self._search_timer)
            self._search_timer = None
        super().destroy()

    def _search_now(self) -> None:
        self._search_timer = None
        self.refresh()

    def clear_filters(self) -> None:
        self.search.set("")
        self.area_filter.set(self.ALL)
        self.right_filter.set("Todos")
        self.refresh()

    def _matches(self, worker: Worker, text: str, right: str) -> bool:
        if text and text not in searchable(worker.full_name) and text not in worker.national_id:
            return False
        return right == "Todos" or worker.eligible == (right == "Con derecho")

    def refresh(self) -> None:
        ctl = self.app.ctl
        project = ctl.project
        choices = area_choices(project.areas)
        self.combo.configure(values=[self.ALL, *choices])
        if self.area_filter.get() not in choices:
            self.area_filter.set(self.ALL)
        wanted = choices.get(self.area_filter.get())
        text = searchable(self.search.get().strip())
        right = self.right_filter.get()
        filtering = bool(text) or right != "Todos"
        result = ctl.calculation()
        coefficient_by_area = coefficient_sums(result)
        amount_by_area = amount_sums(result)
        by_area: dict[int, list] = {}
        for r in result.workers:
            by_area.setdefault(r.worker.area_id, []).append(r)
        view = remember_view(self.tree)
        self.tree.delete(*self.tree.get_children())
        shown = 0
        for area in project.areas:  # every worker has an area: the database enforces the foreign key
            if wanted is not None and area.id != wanted:
                continue
            belongs = by_area.get(area.id, [])
            members = [r for r in belongs if self._matches(r.worker, text, right)]
            if not members and filtering:
                continue  # a filter is active: hide areas with nothing to show
            iid = f"a{area.id}"
            self.tree.insert(
                "",
                "end",
                iid=iid,
                text=f"{area.name}  ({len(belongs)})",
                values=("",) * 7
                + (f"{coefficient_by_area.get(area.id, 0):.2f}", money_text(amount_by_area.get(area.id, 0))),
                tags=("area",),
                open=iid not in view.known or iid in view.opened or bool(text),
            )
            for index, r in enumerate(members):
                w = r.worker
                self.tree.insert(
                    iid,
                    "end",
                    iid=str(w.id),
                    text=w.full_name,
                    values=(
                        w.national_id,
                        w.position_name,
                        group_text(w.salary_group),
                        w.seniority_years,
                        w.days_worked,
                        w.contribution,
                        "Sí" if w.eligible else "No",
                        f"{r.coefficient:.2f}",
                        money_text(r.amount),
                    ),
                    tags=striped(index) if w.eligible else striped(index, "zero"),
                )
            shown += len(members)
        restore_view(self.tree, view)
        self.count.configure(text=f"{shown} de {len(project.workers)} trabajadores")

    def _form(self, title: str, initial: dict, worker_id: int = 0) -> Worker | None:
        areas = area_choices(self.app.ctl.project.areas)
        if not areas:
            messagebox.showinfo(
                "Trabajadores", "Primero cree al menos un área en el Paso 2 (Áreas y cargos).", parent=self
            )
            return None
        fields = [
            Field("name", "Nombre y apellidos"),
            Field("ci", "Carné de identidad"),
            Field("area", "Área", "choice", list(areas)),
            Field("position", "Cargo"),
            Field("group", "Grupo salarial", "choice", ROMANS),
            Field("years", "Antigüedad (años)"),
            Field("days", "Días trabajados en el período"),
            Field("contribution", "Contribución", "choice", CONTRIBUTION_CHOICES),
            Field("eligible", "Derecho a cobro", "bool", note="Sí, asume las tareas de una plaza vacante"),
        ]

        def build(v: dict) -> Worker:
            if not v["name"].strip():
                raise ValueError("El nombre es obligatorio.")
            if v["area"] not in areas:
                raise ValueError("Seleccione el área.")
            group = parse_roman(v["group"])
            if group is None:
                raise ValueError("Seleccione el grupo salarial.")
            return Worker(
                id=worker_id,
                full_name=v["name"].strip(),
                national_id=v["ci"].strip(),
                area_id=areas[v["area"]],
                position_name=v["position"].strip(),
                salary_group=group,
                seniority_years=parse_int(v["years"], "Antigüedad", 0, MAX_SENIORITY),
                days_worked=parse_int(v["days"], "Días trabajados", 0, MAX_DAYS),
                contribution=parse_int(str(contribution_from_text(v["contribution"])), "Contribución", 1, 5),
                eligible=bool(v["eligible"]),
            )

        return forms.ask_form(self, title, fields, initial, build)

    def _area_label(self, area_id: int) -> str:
        labels = {i: label for label, i in area_choices(self.app.ctl.project.areas).items()}
        return labels.get(area_id, "")

    def _selected_area(self) -> str:
        """Area of what is selected in the list: the one a new worker most likely belongs to."""
        for iid in self.tree.selection():
            row = self.tree.parent(iid) or iid
            return self._area_label(int(row[1:]))
        return "" if self.area_filter.get() == self.ALL else self.area_filter.get()

    def add(self) -> None:
        s = self.app.ctl.project.settings
        initial = {
            "area": self._selected_area(),
            "days": s.default_days,
            "years": 0,
            "contribution": contribution_label(3),
            "eligible": False,  # granted by hand
        }
        worker = self._form("Agregar trabajador", initial)
        if worker:
            saved = self.app.ctl.add_worker(worker)
            self.app.changed()
            if not self.tree.exists(str(saved.id)):  # hidden by the search: it would look as if it was lost
                self.clear_filters()
            show_row(self.tree, str(saved.id))

    def _selected_ids(self) -> list[int]:
        ids = [int(iid) for iid in self.tree.selection() if is_worker_row(iid)]
        if not ids:
            messagebox.showinfo(
                "Trabajadores", "Primero haga clic en uno o varios trabajadores de la lista.", parent=self
            )
        return ids

    def edit(self) -> None:
        ids = self._selected_ids()
        if not ids:
            return
        if len(ids) > 1:
            messagebox.showinfo("Editar", "Elija un solo trabajador para editarlo.", parent=self)
            return
        current = self.app.ctl.worker(ids[0])
        initial = {
            "name": current.full_name,
            "ci": current.national_id,
            "area": self._area_label(current.area_id),
            "position": current.position_name,
            "group": to_roman(current.salary_group) if 1 <= current.salary_group <= 25 else "",
            "years": current.seniority_years,
            "days": current.days_worked,
            "contribution": contribution_label(current.contribution),
            "eligible": current.eligible,
        }
        worker = self._form("Editar trabajador", initial, current.id)
        if worker:
            self.app.ctl.update_worker(worker)
            self.app.changed()

    def grant_right(self) -> None:
        self._set_right(True)

    def revoke_right(self) -> None:
        self._set_right(False)

    def _set_right(self, eligible: bool) -> None:
        ids = self._selected_ids()
        if ids:
            self.app.ctl.set_eligible(ids, eligible)
            self.app.changed()

    def delete(self) -> None:
        ids = self._selected_ids()
        if not ids:
            return
        if len(ids) == 1:
            what = f"a «{self.app.ctl.worker(ids[0]).full_name}»"
        else:
            what = f"a los {len(ids)} trabajadores marcados"
        if messagebox.askyesno("Eliminar", f"¿Seguro que desea eliminar {what}?", parent=self):
            self.app.ctl.delete_workers(ids)
            self.app.changed()
            self.app.notify_undoable(f"Se eliminó {what}.")

    def clear_all(self) -> None:
        ctl = self.app.ctl
        count = len(ctl.project.workers)
        if not count:
            messagebox.showinfo("Vaciar", "No hay trabajadores que borrar.", parent=self)
            return
        question = (
            f"Se borrarán TODOS los trabajadores ({count}). "
            "Las áreas, los cargos y los parámetros no se tocan.\n\n"
            "Si se equivoca, pulse «Deshacer» antes de cerrar el programa.\n\n"
            "¿Desea vaciar la lista de trabajadores?"
        )
        if messagebox.askyesno("Vaciar trabajadores", question, default="no", parent=self):
            ctl.clear_workers()
            self.app.changed()
            self.app.notify_undoable("Se vació la lista de trabajadores.")

    def import_file(self) -> None:
        ctl = self.app.ctl
        import_with_confirmation(
            self,
            self.app,
            "Excel o CSV con los trabajadores",
            ctl.plan_workers_import,
            workers_plan_text,
            ctl.apply_workers_import,
            lambda plan: bool(plan.new),
        )
