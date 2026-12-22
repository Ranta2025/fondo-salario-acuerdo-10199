"""Pieces shared by the screens: bars that wrap, tables that keep their place, and number formats."""

from __future__ import annotations

import tkinter as tk
from dataclasses import dataclass
from decimal import Decimal
from tkinter import font as tkfont
from tkinter import ttk

from fondo_salario.domain.scales import to_roman
from fondo_salario.domain.totals import structure_totals
from fondo_salario.ui.theme import BOLD, COLOR_AREA, COLOR_STRIPE, PALETTE, scaled


def money_text(value: Decimal) -> str:
    return f"{value:,.2f}"


def group_text(group: int) -> str:
    return to_roman(group) if 1 <= group <= 25 else "—"


class FlowBar(tk.Frame):
    """Row of widgets that goes on in another line when they do not fit, so no button is ever cut off.

    Widgets added after `spring()` stay at the right end while everything fits in one line.
    """

    def __init__(self, parent: tk.Misc, gap: int = 8, background: str = PALETTE["bg"]):
        super().__init__(parent, background=background, height=1)
        self._gap = gap
        self._items: list[tuple[tk.Widget, int]] = []
        self._spring: int | None = None
        self._pending = False
        self.bind("<Configure>", self._schedule)

    def add(self, widget: tk.Widget, extra_gap: int = 0) -> tk.Widget:
        self._items.append((widget, extra_gap))
        widget.bind("<Configure>", self._schedule, add="+")
        self._schedule()
        return widget

    def button(self, text: str, command, style: str = "TButton", extra_gap: int = 0) -> ttk.Button:
        return self.add(ttk.Button(self, text=text, command=command, style=style), extra_gap)

    def label(self, text: str, extra_gap: int = 0) -> ttk.Label:
        return self.add(ttk.Label(self, text=text), extra_gap)

    def spring(self) -> None:
        self._spring = len(self._items)

    def _schedule(self, _event=None) -> None:
        if not self._pending:
            self._pending = True
            self.after_idle(self._arrange)

    def _arrange(self) -> None:
        self._pending = False
        if not self.winfo_exists():
            return
        gap = scaled(self, self._gap)
        available = self.winfo_width()
        if available <= 1:
            available = self.winfo_toplevel().winfo_width()
        lines: list[list[tuple[tk.Widget, int, int]]] = [[]]
        x = 0
        for widget, extra in self._items:
            lead = scaled(self, extra) if extra and x else 0
            width = widget.winfo_reqwidth()
            if x and x + lead + width > available:
                lines.append([])
                x = lead = 0
            lines[-1].append((widget, x + lead, width))
            x += lead + width + gap
        if self._spring is not None and len(lines) == 1:
            shift = max(available - (x - gap), 0)
            lines[0] = [
                (w, at + (shift if i >= self._spring else 0), n) for i, (w, at, n) in enumerate(lines[0])
            ]
        top = 0
        for line in lines:
            height = max((w.winfo_reqheight() for w, _x, _n in line), default=0)
            for widget, at, _width in line:
                widget.place(x=at, y=top + (height - widget.winfo_reqheight()) // 2)
            top += height + gap
        self.configure(height=max(top - gap, 1))


def more_button(bar: FlowBar, options: list[tuple[str, object]]) -> ttk.Menubutton:
    """«Más opciones»: what is seldom used, out of the way of what is used every day."""
    button = ttk.Menubutton(bar, text="Más opciones")
    menu = tk.Menu(button, tearoff=False)
    for text, command in options:
        menu.add_command(label=text, command=command)
    button.configure(menu=menu)
    button.menu = menu
    return bar.add(button)


def hint(parent: tk.Misc, text: str, style: str = "Hint.TLabel") -> ttk.Label:
    """Explanation that uses the whole width available."""
    label = ttk.Label(parent, text=text, style=style, justify="left")
    label.pack(fill="x", pady=(0, scaled(parent, 8)))
    label.bind("<Configure>", lambda e: label.configure(wraplength=max(e.width - 4, 200)))
    return label


class ScrollArea(ttk.Frame):
    """Frame with a vertical scrollbar that only appears when its content does not fit."""

    def __init__(self, parent: tk.Misc):
        super().__init__(parent)
        self._canvas = tk.Canvas(self, background=PALETTE["bg"], highlightthickness=0)
        self._bar = ttk.Scrollbar(self, orient="vertical", command=self._canvas.yview)
        self._canvas.configure(yscrollcommand=self._bar.set)
        self._canvas.pack(side="left", fill="both", expand=True)
        self.content = ttk.Frame(self._canvas)
        self._window = self._canvas.create_window(0, 0, anchor="nw", window=self.content)
        self.content.bind("<Configure>", self._fit)
        self._canvas.bind("<Configure>", self._fit)
        for event, step in (("<Button-4>", -3), ("<Button-5>", 3)):
            self._canvas.bind_all(event, lambda e, s=step: self._wheel(e, s), add="+")
        self._canvas.bind_all("<MouseWheel>", lambda e: self._wheel(e, -3 if e.delta > 0 else 3), add="+")

    def _overflows(self) -> bool:
        return self.content.winfo_reqheight() > self._canvas.winfo_height()

    def _fit(self, _event=None) -> None:
        self._canvas.itemconfigure(self._window, width=self._canvas.winfo_width())
        self._canvas.configure(scrollregion=(0, 0, 0, self.content.winfo_reqheight()))
        if self._overflows():
            if not self._bar.winfo_ismapped():
                self._bar.pack(side="right", fill="y", before=self._canvas)
        elif self._bar.winfo_ismapped():
            self._bar.pack_forget()
            self._canvas.yview_moveto(0)

    def _wheel(self, event, step: int) -> None:
        if str(event.widget).startswith(str(self.content)) and self._overflows():
            self._canvas.yview_scroll(step, "units")

    def show_end(self) -> None:
        self.update_idletasks()
        self._canvas.yview_moveto(1)


@dataclass(frozen=True)
class Column:
    key: str
    title: str
    sample: str = ""  # the longest usual value: it sets the width together with the title
    align: str = "e"
    stretch: bool = False


def make_tree(
    parent: tk.Misc, columns: list[Column], expand: bool = True, scroll: bool = True, **kwargs
) -> ttk.Treeview:
    frame = ttk.Frame(parent)
    frame.pack(fill="both", expand=expand, pady=(0, 0 if expand else scaled(parent, 8)))
    frame.rowconfigure(0, weight=1)
    frame.columnconfigure(0, weight=1)
    tree = ttk.Treeview(frame, columns=[c.key for c in columns], **kwargs)
    tree.app_columns = columns
    for c in columns:
        tree.heading(c.key, text=c.title, anchor=c.align)
        tree.column(c.key, anchor=c.align, stretch=c.stretch)
    tree.grid(row=0, column=0, sticky="nsew")
    if scroll:
        vertical = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
        tree.app_horizontal = horizontal

        def moved(first: str, last: str) -> None:
            horizontal.set(first, last)
            if float(first) <= 0 and float(last) >= 1:
                horizontal.grid_remove()
            else:
                horizontal.grid(row=1, column=0, sticky="ew")

        tree.configure(yscrollcommand=vertical.set, xscrollcommand=moved)
    tree.tag_configure("odd", background=COLOR_STRIPE)
    tree.tag_configure("area", background=COLOR_AREA, font=BOLD)
    tree.tag_configure("total", background=COLOR_AREA, foreground=PALETTE["primary_dark"], font=BOLD)
    tree.tag_configure("zero", foreground=PALETTE["zero"])
    fit_columns(tree)
    return tree


def fit_columns(tree: ttk.Treeview, name_sample: str = "Departamento de Cuentas") -> None:
    """Widths for the current text size: every title and usual value can be read whole."""
    bold = tkfont.nametofont(BOLD, root=tree)
    room = scaled(tree, 14)
    for c in tree.app_columns:
        width = max(bold.measure(c.title), bold.measure(c.sample)) + room
        tree.column(c.key, width=width, minwidth=width)
    width = bold.measure(name_sample) + scaled(tree, 34)
    tree.column("#0", width=width, minwidth=width, stretch=True)


def follow_columns(total: ttk.Treeview, table: ttk.Treeview) -> None:
    """Keep the totals row aligned with the table above it, also when a column is dragged or scrolled."""

    def copy(_event=None) -> None:
        for column in ("#0", *(c.key for c in table.app_columns)):
            width = table.column(column, "width")
            if total.column(column, "width") != width:
                total.column(column, width=width, minwidth=20, stretch=False)

    def moved(first: str, last: str, previous=table.cget("xscrollcommand")) -> None:
        table.tk.call(previous, first, last)
        total.xview_moveto(first)

    table.configure(xscrollcommand=moved)
    table.bind("<Configure>", lambda _e: table.after_idle(copy), add="+")
    table.bind("<B1-Motion>", copy, add="+")
    table.bind("<ButtonRelease-1>", copy, add="+")


@dataclass(frozen=True)
class View:
    """What the user was looking at in a table: selection, scroll position and open areas."""

    known: frozenset[str]
    opened: frozenset[str]
    selection: tuple[str, ...]
    focus: str
    top: float


def remember_view(tree: ttk.Treeview) -> View:
    areas = tree.get_children()
    return View(
        frozenset(areas),
        frozenset(iid for iid in areas if tree.item(iid, "open")),
        tree.selection(),
        tree.focus(),
        tree.yview()[0],
    )


def restore_view(tree: ttk.Treeview, view: View) -> None:
    """After filling the table again, leave it where it was instead of jumping to the beginning."""
    tree.selection_set([iid for iid in view.selection if tree.exists(iid)])
    if view.focus and tree.exists(view.focus):
        tree.focus(view.focus)
    tree.yview_moveto(view.top)


def show_row(tree: ttk.Treeview, iid: str) -> None:
    """Select a row and make sure it can be seen (opening its area)."""
    if tree.exists(iid):
        tree.see(iid)
        tree.selection_set(iid)
        tree.focus(iid)


def totals_values(positions) -> tuple:
    """Values of a subtotal or total row of the areas table; the months are left blank."""
    t = structure_totals(positions)
    return (
        t.approved,
        t.vacant,
        t.temp_vacant,
        t.to_distribute,
        money_text(t.salary),
        "",
        money_text(t.unexecuted),
    )


def share_values(pct, amount) -> tuple:
    """The share of the total and the amount to pay, the two result columns of the areas table."""
    return f"{pct:.2f}", money_text(amount)


def striped(position: int, *tags: str) -> tuple[str, ...]:
    """Tags of the row number `position` (from 0) of a group, shading one of every two."""
    return (*tags, "odd") if position % 2 else tags
