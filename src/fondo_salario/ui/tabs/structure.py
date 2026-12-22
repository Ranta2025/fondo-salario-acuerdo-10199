"""Step 2: areas, their positions and the vacancies to distribute."""

from __future__ import annotations

from tkinter import messagebox, ttk

from fondo_salario.domain.models import MAX_PLACES, MAX_UNEXECUTED_MONTHS, Position
from fondo_salario.domain.totals import area_totals
from fondo_salario.importers.table import check_vacancies
from fondo_salario.persistence.sqlite_repo import AreaInUseError
from fondo_salario.ui import forms
from fondo_salario.ui.controller import resolve_distribute
from fondo_salario.ui.forms import Field
from fondo_salario.ui.importing import import_with_confirmation, structure_plan_text
from fondo_salario.ui.theme import scaled
from fondo_salario.ui.values import parse_int, parse_money_field, required_text
from fondo_salario.ui.widgets import (
    Column,
    FlowBar,
    fit_columns,
    follow_columns,
    hint,
    make_tree,
    money_text,
    more_button,
    remember_view,
    restore_view,
    share_values,
    show_row,
    striped,
    totals_values,
)

COLUMNS = [
    Column("approved", "Aprobadas", "1,000"),
    Column("vacant", "Vacantes", "1,000"),
    Column("temp", "Temporales", "1,000"),
    Column("distribute", "A distribuir", "1,000"),
    Column("salary", "Salario", "1,000,000.00"),
    Column("months", "Meses", "12"),
    Column("unexecuted", "Inejecutado", "1,000,000.00"),
    Column("pct", "% total", "100.00"),
    Column("amount", "A pagar", "1,000,000.00"),
]


class StructureTab(ttk.Frame):
    def __init__(self, app):
        super().__init__(app.notebook, padding=scaled(app, 14))
        self.app = app
        hint(
            self,
            "Cree las áreas y, dentro de cada una, sus cargos con las plazas vacantes. "
            "Para cambiar un cargo, haga doble clic sobre él.",
        )
        bar = FlowBar(self)
        bar.pack(fill="x", pady=(0, scaled(app, 10)))
        bar.button("+ Nueva área", self.add_area)
        bar.button("+ Agregar cargo", self.add_position)
        bar.button("Editar", self.edit, extra_gap=14)
        bar.button("Eliminar", self.delete, style="Danger.TButton")
        bar.button("Importar desde Excel…", self.import_excel, extra_gap=14)
        more_button(
            bar,
            [
                ("Guardar una plantilla de Excel vacía…", app.save_template),
                ("Abrir todas las áreas", lambda: self.open_all(True)),
                ("Cerrar todas las áreas", lambda: self.open_all(False)),
                ("Vaciar todo (áreas, cargos y trabajadores)…", self.clear_all),
            ],
        )
        # the totals row is packed first, at the bottom, so that it stays visible when the table scrolls
        self.totals = make_tree(
            self, COLUMNS, expand=False, scroll=False, show="tree", height=1, style="Compact.Treeview"
        )
        self.totals.configure(selectmode="none")
        self.totals.master.pack_forget()
        self.totals.master.pack(side="bottom", fill="x")
        self.tree = make_tree(self, COLUMNS, show="tree headings", selectmode="browse")
        self.tree.heading("#0", text="Área / cargo", anchor="w")
        follow_columns(self.totals, self.tree)
        self.tree.bind("<Double-1>", self._on_double_click)
        self.tree.bind("<Return>", lambda _e: self.edit())
        self.tree.bind("<Delete>", lambda _e: self.delete())

    def rescale(self) -> None:
        fit_columns(self.tree)
        fit_columns(self.totals)

    def open_all(self, opened: bool) -> None:
        for iid in self.tree.get_children():
            self.tree.item(iid, open=opened)

    def _on_double_click(self, event) -> None:
        if self.tree.identify_row(event.y).startswith("p"):  # on an area it only opens or closes it
            self.edit_position()

    def refresh(self) -> None:
        view = remember_view(self.tree)
        self.tree.delete(*self.tree.get_children())
        project = self.app.ctl.project
        result = self.app.ctl.calculation()
        for share in result.areas:
            iid = f"a{share.area.id}"
            members = [p.position for p in share.positions]
            self.tree.insert(
                "",
                "end",
                iid=iid,
                text=share.area.name,
                values=(totals_values(members) + share_values(share.pct, share.amount)) if members else (),
                tags=("area",),
                open=iid not in view.known or iid in view.opened,
            )
            for index, p in enumerate(members):
                self.tree.insert(
                    iid,
                    "end",
                    iid=f"p{p.id}",
                    text=p.name,
                    values=(
                        p.approved,
                        p.vacant,
                        p.temp_vacant,
                        p.to_distribute,
                        money_text(p.salary),
                        p.months_unexecuted,
                        money_text(p.unexecuted),
                        "",
                        "",
                    ),
                    tags=striped(index),
                )
        restore_view(self.tree, view)
        self.totals.delete(*self.totals.get_children())
        shown = area_totals(result)
        self.totals.insert(
            "",
            "end",
            text="TOTAL",
            values=totals_values(project.positions) + share_values(shown.pct, shown.amount),
            tags=("total",),
        )

    def _selected(self) -> tuple[str, int] | None:
        selection = self.tree.selection()
        if not selection:
            messagebox.showinfo("Áreas y cargos", "Primero haga clic en un área o en un cargo.", parent=self)
            return None
        return selection[0][0], int(selection[0][1:])

    def _area_form(self, title: str, initial: dict, store):
        def build(values: dict) -> object:
            return store(required_text("name", "Nombre")(values))  # a repeated name is told inside the form

        saved = forms.ask_form(self, title, [Field("name", "Nombre del área")], initial, build)
        if saved is not None:
            self.app.changed()
        return saved

    def add_area(self) -> None:
        area = self._area_form("Nueva área", {}, self.app.ctl.add_area)
        if area is not None:
            show_row(self.tree, f"a{area.id}")

    def rename_area(self) -> None:
        picked = self._selected()
        if not picked:
            return
        if picked[0] != "a":
            messagebox.showinfo("Renombrar", "Haga clic en el nombre de un área.", parent=self)
            return
        current = self.tree.item(f"a{picked[1]}", "text")

        def rename(name: str) -> str:
            self.app.ctl.rename_area(picked[1], name)
            return name

        self._area_form("Cambiar el nombre del área", {"name": current}, rename)

    def _position_form(self, title: str, initial: dict, area_id: int, current: Position | None = None):
        fields = [
            Field("name", "Cargo"),
            Field("approved", "Plazas aprobadas"),
            Field("vacant", "Plazas vacantes"),
            Field("temp_vacant", "Plazas temporalmente vacantes"),
            Field("distribute", "Vacantes a distribuir (vacío = todas)"),
            Field("salary", "Salario mensual de la plaza"),
            Field("months", "Meses sin ejecutar"),
        ]

        def build(v: dict) -> Position:
            if not v["name"].strip():
                raise ValueError("El nombre del cargo es obligatorio.")
            approved = parse_int(v["approved"], "Plazas aprobadas", 0, MAX_PLACES)
            vacant = parse_int(v["vacant"], "Plazas vacantes", 0, MAX_PLACES)
            temp_vacant = parse_int(v["temp_vacant"], "Plazas temporalmente vacantes", 0, MAX_PLACES)
            try:
                check_vacancies(approved, vacant + temp_vacant)
            except ValueError as error:
                text = str(error)
                raise ValueError(f"{text[0].upper()}{text[1:]}.") from None
            if current is not None and v["salary"] == initial["salary"]:
                salary = current.salary  # untouched: keep the exact stored value
            else:
                salary = parse_money_field(v["salary"], "Salario mensual de la plaza")
            return Position(
                current.id if current else 0,
                area_id,
                v["name"].strip(),
                approved,
                vacant,
                temp_vacant,
                salary,
                parse_int(v["months"], "Meses sin ejecutar", 0, MAX_UNEXECUTED_MONTHS),
                resolve_distribute(v["distribute"], vacant + temp_vacant),
            )

        return forms.ask_form(
            self,
            title,
            fields,
            initial,
            build,
            hint="Si hay 4 vacantes pero solo se reparten 2, escriba 2 en «Vacantes a distribuir».",
        )

    def add_position(self) -> None:
        areas = self.app.ctl.project.areas
        if not areas:
            messagebox.showinfo("Agregar cargo", "Primero cree un área con «+ Nueva área».", parent=self)
            return
        if len(areas) == 1:
            area_id = areas[0].id
        else:
            picked = self._selected()
            if not picked:
                return
            area_id = picked[1] if picked[0] == "a" else self.app.ctl.position(picked[1]).area_id
        area_name = next(a.name for a in areas if a.id == area_id)
        initial = {
            "approved": 1,
            "vacant": 0,
            "temp_vacant": 0,
            "distribute": "",
            "salary": "0.00",
            "months": self.app.ctl.project.settings.months_paid,
        }
        position = self._position_form(f"Agregar cargo en «{area_name}»", initial, area_id)
        if position:
            saved = self.app.ctl.add_position(position)
            self.app.changed()
            show_row(self.tree, f"p{saved.id}")

    def edit(self) -> None:
        """Edit what is selected, be it an area or a position."""
        picked = self._selected()
        if picked:
            self.rename_area() if picked[0] == "a" else self.edit_position()

    def edit_position(self) -> None:
        picked = self._selected()
        if not picked:
            return
        if picked[0] != "p":
            messagebox.showinfo("Editar cargo", "Haga clic en un cargo (no en un área).", parent=self)
            return
        current = self.app.ctl.position(picked[1])
        initial = {
            "name": current.name,
            "approved": current.approved,
            "vacant": current.vacant,
            "temp_vacant": current.temp_vacant,
            "distribute": "" if current.distribute is None else current.distribute,
            "salary": money_text(current.salary),
            "months": current.months_unexecuted,
        }
        position = self._position_form("Editar cargo", initial, current.area_id, current)
        if position:
            self.app.ctl.update_position(position)
            self.app.changed()

    def delete(self) -> None:
        picked = self._selected()
        if not picked:
            return
        kind, item_id = picked
        label = self.tree.item(f"{kind}{item_id}", "text")
        question = f"¿Seguro que desea eliminar «{label}»?"
        positions = len(self.tree.get_children(f"a{item_id}")) if kind == "a" else 0
        if positions:
            question += f"\n\nTambién se eliminarán sus cargos ({positions})."
        if not messagebox.askyesno("Eliminar", question, parent=self):
            return
        try:
            if kind == "a":
                self.app.ctl.delete_area(item_id)
            else:
                self.app.ctl.delete_position(item_id)
        except AreaInUseError:
            messagebox.showwarning(
                "Eliminar",
                "El área todavía tiene trabajadores. Elimínelos o cámbielos de área primero.",
                parent=self,
            )
            return
        self.app.changed()
        self.app.notify_undoable(f"Se eliminó «{label}».")

    def clear_all(self) -> None:
        ctl = self.app.ctl
        project = ctl.project
        if not (project.areas or project.positions or project.workers):
            messagebox.showinfo("Vaciar", "No hay áreas, cargos ni trabajadores que borrar.", parent=self)
            return
        question = (
            f"Se borrarán TODAS las áreas ({len(project.areas)}), los cargos ({len(project.positions)}) "
            f"y también los trabajadores ({len(project.workers)}), porque dependen de las áreas.\n\n"
            "Los parámetros del paso 1 no se tocan. Si se equivoca, pulse «Deshacer» antes de cerrar el "
            "programa.\n\n¿Desea vaciar todo?"
        )
        if messagebox.askyesno("Vaciar áreas, cargos y trabajadores", question, default="no", parent=self):
            ctl.clear_structure()
            self.app.changed()
            self.app.notify_undoable("Se vació todo.")

    def import_excel(self) -> None:
        ctl = self.app.ctl
        import_with_confirmation(
            self,
            self.app,
            "Excel o CSV con las áreas y cargos",
            ctl.plan_structure_import,
            structure_plan_text,
            ctl.apply_structure_import,
            lambda plan: bool(plan.new_areas or plan.new_positions),
        )
