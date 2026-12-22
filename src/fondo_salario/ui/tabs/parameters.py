"""Step 1: the amount to pay, the period, and the weights and scales of the regulation."""

from __future__ import annotations

import tkinter as tk
from decimal import Decimal
from tkinter import messagebox, ttk

from fondo_salario.domain.models import Settings
from fondo_salario.ui.progress import project_steps
from fondo_salario.ui.theme import BIG, COLOR_HINT, COLOR_OK, COLOR_WARN, scaled
from fondo_salario.ui.values import bands_to_text, parse_bands, parse_int, parse_money_field, parse_weight
from fondo_salario.ui.widgets import ScrollArea, money_text


class ParametersTab(ttk.Frame):
    PAYMENT_FIELDS = [
        ("total", "Monto real a distribuir"),
        ("months", "Meses a pagar"),
        ("days", "Días esperados por mes"),
    ]
    WEIGHT_FIELDS = [
        ("w_resp", "Peso: responsabilidad"),
        ("w_con", "Peso: contribución"),
        ("w_time", "Peso: tiempo trabajado"),
        ("w_sen", "Peso: antigüedad"),
    ]
    SCALE_FIELDS = [
        ("b_resp", "Escala de responsabilidad (grupo desde:nota)"),
        ("b_sen", "Escala de antigüedad (años desde:nota)"),
    ]
    SHOW_RULES = "Ver los pesos y escalas del reglamento  ▾"
    HIDE_RULES = "Ocultar los pesos y escalas  ▴"

    def __init__(self, app):
        super().__init__(app.notebook, padding=scaled(app, 14))
        self.app = app
        self.edited = False
        self._loading = False
        self.vars: dict[str, tk.StringVar] = {}
        for key, _label in self.PAYMENT_FIELDS + self.WEIGHT_FIELDS + self.SCALE_FIELDS:
            self.vars[key] = tk.StringVar()
            self.vars[key].trace_add("write", self._on_edit)
        self._area = ScrollArea(self)
        self._area.pack(fill="both", expand=True)
        body = self._area.content
        body.columnconfigure(0, weight=1, uniform="cards")
        body.columnconfigure(1, weight=1, uniform="cards")
        self._build_payment(body).grid(row=0, column=0, sticky="nsew", padx=(0, scaled(app, 12)))
        self._build_progress(body).grid(row=0, column=1, sticky="nsew")
        self.rules_button = ttk.Button(body, text=self.SHOW_RULES, command=self.toggle_rules)
        self.rules_button.grid(row=1, column=0, sticky="w", pady=scaled(app, 12))
        self.status = ttk.Label(body, text="", style="Big.TLabel", foreground=COLOR_WARN)
        self.status.grid(row=1, column=1, sticky="w")
        self._rules = self._build_rules(body)
        self._rules_visible = False

    def _card(self, parent, title: str) -> ttk.Frame:
        card = ttk.Frame(parent, style="Card.TFrame", padding=scaled(self.app, 18))
        ttk.Label(card, text=title, style="Card.Title.TLabel").grid(
            row=0, column=0, columnspan=4, sticky="w", pady=(0, scaled(self.app, 10))
        )
        return card

    def _entry(self, parent, key: str, width: int, **kwargs) -> ttk.Entry:
        entry = ttk.Entry(parent, textvariable=self.vars[key], width=width, **kwargs)
        entry.bind("<FocusOut>", lambda _e: self.apply_if_valid())
        entry.bind("<Return>", lambda _e: self.apply())
        return entry

    def _build_payment(self, parent) -> ttk.Frame:
        px = scaled(self.app, 1)
        card = self._card(parent, "Datos de este pago")
        for row, (key, label) in enumerate(self.PAYMENT_FIELDS, start=1):
            ttk.Label(card, text=label, style="Card.TLabel").grid(row=row, column=0, sticky="w", pady=6 * px)
            self._entry(card, key, 14, font=BIG, justify="right").grid(
                row=row, column=1, sticky="w", padx=(14 * px, 0), pady=6 * px
            )
        note = ttk.Label(
            card,
            text="Si cambia los meses o los días, también se actualizan los días de los trabajadores que "
            "no se hayan cambiado a mano.",
            style="Card.Hint.TLabel",
            justify="left",
        )
        note.grid(row=9, column=0, columnspan=4, sticky="ew", pady=(8 * px, 0))
        card.columnconfigure(3, weight=1)
        card.bind(
            "<Configure>", lambda e: note.configure(wraplength=max(e.width - scaled(self.app, 44), 200))
        )
        return card

    def _build_progress(self, parent) -> ttk.Frame:
        card = self._card(parent, "Cómo va el trabajo")
        card.columnconfigure(1, weight=1)
        self.steps: list[tuple[ttk.Label, ttk.Label]] = []
        for row in range(1, 5):
            mark = ttk.Label(card, text="", style="Card.Big.TLabel", width=2)
            mark.grid(row=row, column=0, sticky="nw")
            text = ttk.Label(card, text="", style="Card.TLabel", justify="left", cursor="hand2")
            text.grid(row=row, column=1, sticky="ew", pady=scaled(self.app, 5))
            for label in (mark, text):
                label.bind("<Button-1>", lambda _e, index=row - 1: self.app.go_to(index))
            self.steps.append((mark, text))

        def fit(event) -> None:
            for _mark, text in self.steps:
                text.configure(wraplength=max(event.width - scaled(self.app, 84), 160))

        card.bind("<Configure>", fit)
        return card

    def _build_rules(self, parent) -> ttk.Frame:
        px = scaled(self.app, 1)
        card = self._card(parent, "Pesos y escalas del reglamento")
        for index, (key, label) in enumerate(self.WEIGHT_FIELDS):
            row, column = 1 + index // 2, 2 * (index % 2)
            ttk.Label(card, text=label, style="Card.TLabel").grid(row=row, column=column, sticky="w")
            self._entry(card, key, 8, justify="right").grid(
                row=row, column=column + 1, sticky="w", padx=(12 * px, 36 * px), pady=5 * px
            )
        for row, (key, label) in enumerate(self.SCALE_FIELDS, start=4):
            ttk.Label(card, text=label, style="Card.TLabel").grid(row=row, column=0, columnspan=2, sticky="w")
            self._entry(card, key, 36).grid(row=row, column=2, columnspan=2, sticky="w", pady=5 * px)
        ttk.Label(
            card,
            text="Cámbielos solo si el reglamento de su unidad dice otra cosa. "
            "Los cuatro pesos deben sumar 1.00.",
            style="Card.Hint.TLabel",
        ).grid(row=6, column=0, columnspan=4, sticky="w", pady=8 * px)
        ttk.Button(
            card, text="Usar los valores del nuevo reglamento", command=self.use_regulation_values
        ).grid(row=7, column=0, columnspan=4, sticky="w")
        return card

    def toggle_rules(self) -> None:
        self._rules_visible = not self._rules_visible
        if self._rules_visible:
            self._rules.grid(row=2, column=0, columnspan=2, sticky="ew")
            self._area.show_end()
        else:
            self._rules.grid_forget()
        self.rules_button.configure(text=self.HIDE_RULES if self._rules_visible else self.SHOW_RULES)

    def use_regulation_values(self) -> None:
        """Put the weights and scales of the current regulation (Rafelito 3) in the form."""
        d = Settings(total_amount=Decimal(0))
        self.vars["w_time"].set(str(d.weight_time))
        self.vars["w_resp"].set(str(d.weight_responsibility))
        self.vars["w_sen"].set(str(d.weight_seniority))
        self.vars["w_con"].set(str(d.weight_contribution))
        self.vars["b_resp"].set(bands_to_text(d.responsibility_bands))
        self.vars["b_sen"].set(bands_to_text(d.seniority_bands))

    def _on_edit(self, *_args) -> None:
        if not self._loading:
            self.edited = True
            self.app.update_status()

    def refresh(self) -> None:
        ctl = self.app.ctl
        for (mark, text), step in zip(self.steps, project_steps(ctl.project, ctl.calculation()), strict=True):
            mark.configure(text="✓" if step.done else "•", foreground=COLOR_OK if step.done else COLOR_HINT)
            text.configure(text=step.text)
        if self.edited:  # never overwrite what the user is typing
            return
        s = ctl.project.settings
        values = {
            "total": money_text(s.total_amount),
            "months": str(s.months_paid),
            "days": str(s.expected_days_per_month),
            "w_time": str(s.weight_time),
            "w_resp": str(s.weight_responsibility),
            "w_sen": str(s.weight_seniority),
            "w_con": str(s.weight_contribution),
            "b_resp": bands_to_text(s.responsibility_bands),
            "b_sen": bands_to_text(s.seniority_bands),
        }
        self._loading = True
        for key, value in values.items():
            self.vars[key].set(value)
        self._loading = False
        total = s.weights_sum
        self.status.configure(text="" if total == 1 else f"⚠ Los pesos suman {total}; deben sumar 1.00")

    def typed_settings(self) -> Settings:
        """The values of the form; ValueError with an explanation when one of them is not valid."""
        v = {key: var.get() for key, var in self.vars.items()}
        return Settings(
            total_amount=parse_money_field(v["total"], "Monto real a distribuir"),
            months_paid=parse_int(v["months"], "Meses a pagar", 1, 12),
            expected_days_per_month=parse_int(v["days"], "Días esperados por mes", 1, 31),
            weight_time=parse_weight(v["w_time"], "Peso: tiempo trabajado"),
            weight_responsibility=parse_weight(v["w_resp"], "Peso: responsabilidad"),
            weight_seniority=parse_weight(v["w_sen"], "Peso: antigüedad"),
            weight_contribution=parse_weight(v["w_con"], "Peso: contribución"),
            responsibility_bands=parse_bands(v["b_resp"], "Escala de responsabilidad"),
            seniority_bands=parse_bands(v["b_sen"], "Escala de antigüedad"),
        )

    def apply_if_valid(self) -> bool:
        """Store the typed values when they are complete; otherwise leave them to be finished."""
        if not self.edited:
            return True
        try:
            settings = self.typed_settings()
        except ValueError:
            return False
        self._store(settings)
        return True

    def apply(self) -> bool:
        """Validate and store the typed values; returns False (after telling the user) if invalid."""
        if not self.edited:
            return True
        try:
            settings = self.typed_settings()
        except ValueError as error:
            messagebox.showerror("Parámetros", str(error), parent=self)
            return False
        self._store(settings)
        return True

    def _store(self, settings: Settings) -> None:
        if settings != self.app.ctl.project.settings:
            self.app.ctl.save_settings(settings)
        self.edited = False
        self.app.changed()
