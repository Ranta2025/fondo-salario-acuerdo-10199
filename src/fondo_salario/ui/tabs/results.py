"""Step 4: the verdict, the totals, what has to be reviewed, and the documents to export."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from fondo_salario.domain.totals import area_totals, results_summary, worker_totals
from fondo_salario.messages import describe_observations
from fondo_salario.ui.theme import COLOR_OK, COLOR_WARN, PALETTE, scaled
from fondo_salario.ui.widgets import Column, FlowBar, fit_columns, make_tree, money_text, share_values

AREA_COLUMNS = [
    Column("approved", "Aprobadas", "1,000", stretch=True),
    Column("vacant", "Vacantes", "1,000", stretch=True),
    Column("temp", "Temporales", "1,000", stretch=True),
    Column("distribute", "A distribuir", "1,000", stretch=True),
    Column("unexecuted", "Monto inejecutado", "10,000,000.00", stretch=True),
    Column("pct", "% del total", "100.00", stretch=True),
    Column("amount", "Monto a pagar", "10,000,000.00", stretch=True),
]
WORKER_COLUMNS = [
    Column("workers", "Cuántos hay", "1,000", stretch=True),
    Column("entitled", "Con derecho a cobro", "1,000", stretch=True),
    Column("paid", "Cobran", "1,000", stretch=True),
    Column("coef", "Suma de coeficientes", "1,000.00", stretch=True),
    Column("amount", "Monto a cobrar", "10,000,000.00", stretch=True),
]


class ResultsTab(ttk.Frame):
    def __init__(self, app):
        super().__init__(app.notebook, padding=scaled(app, 14))
        self.app = app
        gap = scaled(app, 10)
        self.summary = ttk.Label(self, text="", style="Banner.TLabel")
        self.summary.pack(fill="x", pady=(0, gap))
        self.summary.bind(
            "<Configure>", lambda e: self.summary.configure(wraplength=max(e.width - 3 * gap, 200))
        )
        bar = FlowBar(self)
        bar.pack(fill="x", pady=(0, gap))
        bar.button("Exportar a Excel…", app.export, style="Primary.TButton")
        bar.button("Diagnóstico (Word)…", app.export_diagnostic, style="Primary.TButton")
        note = bar.label("El Excel trae los cálculos y la pre-nómina, listos para imprimir.", extra_gap=6)
        note.configure(style="Hint.TLabel")
        # only the totals live here: the detail of each area and worker is in steps 2 and 3
        self.area_totals = self._totals_table("Áreas y cargos", AREA_COLUMNS)
        self.worker_totals = self._totals_table("Trabajadores", WORKER_COLUMNS)
        ttk.Label(self, text="Observaciones", style="Big.TLabel").pack(anchor="w")
        box = ttk.Frame(self)
        box.pack(fill="both", expand=True, pady=(scaled(app, 4), 0))
        self.issues = tk.Text(
            box,
            height=3,
            wrap="word",
            state="disabled",
            font="TkDefaultFont",
            background=PALETTE["issues_bg"],
            foreground=PALETTE["ink"],
            relief="flat",
            padx=scaled(app, 10),
            pady=scaled(app, 8),
            spacing3=scaled(app, 5),
        )
        scroll = ttk.Scrollbar(box, orient="vertical", command=self.issues.yview)
        self.issues.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.issues.pack(side="left", fill="both", expand=True)

    def _totals_table(self, title: str, columns: list[Column]) -> ttk.Treeview:
        tree = make_tree(
            self,
            columns,
            expand=False,
            scroll=False,
            show="tree headings",
            height=1,
            style="Compact.Treeview",
            selectmode="none",
        )
        tree.heading("#0", text=title, anchor="w")
        return tree

    def rescale(self) -> None:
        fit_columns(self.area_totals)
        fit_columns(self.worker_totals)

    def refresh(self) -> None:
        ctl = self.app.ctl
        result = ctl.calculation()
        a = area_totals(result)
        t = a.structure
        self.area_totals.delete(*self.area_totals.get_children())
        self.area_totals.insert(
            "",
            "end",
            text="TOTAL",
            values=(t.approved, t.vacant, t.temp_vacant, t.to_distribute, money_text(t.unexecuted))
            + share_values(a.pct, a.amount),
            tags=("total",),
        )
        w = worker_totals(result)
        self.worker_totals.delete(*self.worker_totals.get_children())
        self.worker_totals.insert(
            "",
            "end",
            text="TOTAL",
            values=(w.workers, w.entitled, w.paid, f"{w.coefficient:.2f}", money_text(w.amount)),
            tags=("total",),
        )
        summary, balanced = results_summary(ctl.project.settings, result)
        self.summary.configure(
            text=summary,
            foreground=COLOR_OK if balanced else COLOR_WARN,
            background=PALETTE["ok_bg" if balanced else "warn_bg"],
        )
        self.issues.configure(state="normal")
        self.issues.delete("1.0", "end")
        self.issues.insert("1.0", "\n".join(describe_observations(result.issues)))
        self.issues.configure(state="disabled")
