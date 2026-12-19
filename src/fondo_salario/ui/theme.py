"""Colour palette and ttk styling of the application window.

One place for the look of the app: a warm cream background, deep teal accents and an amber/gold
highlight, matching the icon under `fondo_salario/assets`. The layout and sizes stay the same.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

FONT_SIZE = 12

PALETTE = {
    "bg": "#f7f2e7",  # warm cream
    "surface": "#fffdf8",
    "ink": "#253038",
    "primary": "#0f4c5c",  # deep teal
    "primary_dark": "#0a3642",
    "primary_light": "#146b7f",
    "accent": "#e3a419",  # amber gold
    "area": "#e4d7bb",
    "stripe": "#f1e9d8",
    "ok": "#1d6b3c",
    "warn": "#a62b2b",
    "hint": "#5c5647",
    "issues_bg": "#fff6d9",
    "zero": "#7c7565",
}

# Names kept for the screens and tests that read them from the app module.
COLOR_STRIPE = PALETTE["stripe"]
COLOR_AREA = PALETTE["area"]
COLOR_OK = PALETTE["ok"]
COLOR_WARN = PALETTE["warn"]
COLOR_HINT = PALETTE["hint"]


def apply_style(root: tk.Tk) -> None:
    """Bigger fonts, taller rows, roomy buttons and the app palette in every widget."""
    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont", "TkCaptionFont"):
        tkfont.nametofont(name).configure(size=FONT_SIZE)
    style = ttk.Style(root)
    if "clam" in style.theme_names():
        style.theme_use("clam")  # the theme that follows our palette on every system
    family = tkfont.nametofont("TkDefaultFont").actual("family")
    bold = (family, FONT_SIZE, "bold")
    root.configure(background=PALETTE["bg"])

    style.configure("TFrame", background=PALETTE["bg"])
    style.configure("TLabel", background=PALETTE["bg"], foreground=PALETTE["ink"])
    style.configure("Title.TLabel", font=(family, FONT_SIZE + 4, "bold"), foreground=PALETTE["primary"])
    style.configure("Big.TLabel", font=(family, FONT_SIZE + 2, "bold"), foreground=PALETTE["primary"])
    style.configure("Hint.TLabel", foreground=COLOR_HINT)
    style.configure("Status.TLabel", background=PALETTE["surface"], padding=(10, 6))

    style.configure("Treeview", rowheight=36)
    style.configure("Treeview.Heading", font=bold, padding=(6, 8))
    style.configure("Compact.Treeview", rowheight=30)
    style.configure("Compact.Treeview.Heading", font=bold, padding=(6, 6))
    style.configure(
        "Treeview",
        background=PALETTE["surface"],
        fieldbackground=PALETTE["surface"],
        foreground=PALETTE["ink"],
        bordercolor=PALETTE["area"],
        lightcolor=PALETTE["surface"],
        darkcolor=PALETTE["area"],
    )
    style.configure(
        "Treeview.Heading",
        background=PALETTE["area"],
        foreground=PALETTE["primary_dark"],
        relief="flat",
    )
    style.configure(
        "Compact.Treeview.Heading",
        background=PALETTE["area"],
        foreground=PALETTE["primary_dark"],
        relief="flat",
    )
    style.map(
        "Treeview",
        background=[("selected", PALETTE["primary"])],
        foreground=[("selected", PALETTE["surface"])],
    )
    style.map("Treeview.Heading", background=[("active", PALETTE["area"])])

    style.configure(
        "TButton",
        padding=(14, 9),
        background=PALETTE["area"],
        foreground=PALETTE["primary_dark"],
        bordercolor=PALETTE["area"],
    )
    style.map(
        "TButton",
        background=[("active", PALETTE["stripe"])],
        foreground=[("active", PALETTE["primary_dark"])],
    )
    style.configure(
        "Primary.TButton",
        font=bold,
        padding=(18, 10),
        background=PALETTE["primary"],
        foreground=PALETTE["surface"],
        bordercolor=PALETTE["primary"],
    )
    style.map(
        "Primary.TButton",
        background=[("active", PALETTE["primary_light"])],
        foreground=[("active", PALETTE["surface"])],
    )
    style.configure(
        "Toolbar.TButton",
        font=bold,
        padding=(16, 10),
        background=PALETTE["surface"],
        foreground=PALETTE["primary_dark"],
        bordercolor=PALETTE["area"],
    )
    style.map(
        "Toolbar.TButton",
        background=[("active", PALETTE["area"])],
        foreground=[("active", PALETTE["primary_dark"])],
    )

    style.configure("TNotebook", background=PALETTE["bg"], borderwidth=0, tabmargins=(6, 6, 6, 0))
    style.configure(
        "TNotebook.Tab",
        font=bold,
        padding=(24, 12),
        background=PALETTE["area"],
        foreground=PALETTE["primary_dark"],
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", PALETTE["primary"])],
        foreground=[("selected", PALETTE["surface"])],
    )
    style.configure(
        "TEntry",
        padding=5,
        fieldbackground=PALETTE["surface"],
        foreground=PALETTE["ink"],
        bordercolor=PALETTE["area"],
    )
    style.configure(
        "TCombobox",
        padding=5,
        fieldbackground=PALETTE["surface"],
        foreground=PALETTE["ink"],
        bordercolor=PALETTE["area"],
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", PALETTE["surface"])],
        foreground=[("readonly", PALETTE["ink"])],
    )
    root.option_add("*TCombobox*Listbox.font", (family, FONT_SIZE))
    root.option_add("*TCombobox*Listbox.background", PALETTE["surface"])
    root.option_add("*TCombobox*Listbox.foreground", PALETTE["ink"])
