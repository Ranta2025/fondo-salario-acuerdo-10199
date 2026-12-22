"""Colours, fonts and ttk styles of the application window.

One place for the look of the app: a warm cream background, deep teal accents and an amber/gold highlight,
matching the icon under `fondo_salario/assets`. Every measure follows the text size chosen by the user, so
`apply_style` can be called again at any moment to make everything bigger or smaller.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

from fondo_salario.ui.preferences import DEFAULT_FONT_SIZE, FONT_SIZES

PALETTE = {
    "bg": "#f7f2e7",  # warm cream
    "surface": "#fffdf8",
    "ink": "#1f2a31",
    "primary": "#0f4c5c",  # deep teal
    "primary_dark": "#0a3642",
    "primary_light": "#146b7f",
    "accent": "#e3a419",  # amber gold
    "accent_light": "#f2bd45",
    "area": "#e4d7bb",
    "border": "#b9a981",
    "stripe": "#f1e9d8",
    "ok": "#1d6b3c",
    "ok_bg": "#e2f1e4",
    "warn": "#a62b2b",
    "warn_bg": "#fbe6e0",
    "hint": "#544f41",
    "issues_bg": "#fff6d9",
    "zero": "#6b6455",
    "disabled": "#8f8874",
}

# Names kept for the screens and tests that read them from the app module.
COLOR_STRIPE = PALETTE["stripe"]
COLOR_AREA = PALETTE["area"]
COLOR_OK = PALETTE["ok"]
COLOR_WARN = PALETTE["warn"]
COLOR_HINT = PALETTE["hint"]

NEEDED_HEIGHT = 560  # of the window with 12-point text, for a table with several rows in view
BOLD, BIG, TITLE = "AppBold", "AppBig", "AppTitle"  # named fonts: changing them updates every widget


def scaled(widget: tk.Misc, pixels: int) -> int:
    """`pixels` designed for 12-point text on a 96 dpi screen, for the current text size and screen."""
    return max(1, round(pixels * getattr(widget.winfo_toplevel(), "ui_scale", _scale_of(widget))))


def text_sizes_that_fit(root: tk.Misc) -> list[int]:
    """Text sizes that still leave room for the tables on this screen (always at least the smallest)."""
    dpi = max(1.0, root.winfo_fpixels("1i") / 96)
    height = root.winfo_screenheight()
    return [size for size in FONT_SIZES if size / 12 * dpi * NEEDED_HEIGHT <= height] or [FONT_SIZES[0]]


def _scale_of(widget: tk.Misc) -> float:
    return getattr(widget._root(), "ui_scale", 1.0)


def _named_font(root: tk.Tk, name: str, family: str, size: int) -> None:
    fonts = root.__dict__.setdefault("_app_fonts", {})
    if name not in fonts:
        fonts[name] = tkfont.Font(root=root, name=name, family=family, size=size, weight="bold")
    fonts[name].configure(family=family, size=size)


def apply_style(root: tk.Tk, font_size: int = DEFAULT_FONT_SIZE) -> None:
    """Fonts, row heights, paddings and palette of every widget for the given text size."""
    root.ui_scale = font_size / 12 * max(1.0, root.winfo_fpixels("1i") / 96)
    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont", "TkCaptionFont"):
        tkfont.nametofont(name, root=root).configure(size=font_size)
    default = tkfont.nametofont("TkDefaultFont", root=root)
    family = default.actual("family")
    _named_font(root, BOLD, family, font_size)
    _named_font(root, BIG, family, font_size + 2)
    _named_font(root, TITLE, family, font_size + 5)

    def px(value: int) -> int:
        return scaled(root, value)

    line = default.metrics("linespace")
    p = PALETTE
    style = ttk.Style(root)
    if "clam" in style.theme_names():
        style.theme_use("clam")  # the theme that follows our palette on every system
    root.configure(background=p["bg"])
    style.configure(".", background=p["bg"], foreground=p["ink"], focuscolor=p["accent"])

    style.configure("TFrame", background=p["bg"])
    style.configure(
        "Card.TFrame", background=p["surface"], bordercolor=p["area"], relief="solid", borderwidth=1
    )
    style.configure("Plain.TFrame", background=p["surface"])
    for prefix, background in (("", p["bg"]), ("Card.", p["surface"])):
        style.configure(f"{prefix}TLabel", background=background, foreground=p["ink"])
        style.configure(f"{prefix}Title.TLabel", background=background, font=TITLE, foreground=p["primary"])
        style.configure(f"{prefix}Big.TLabel", background=background, font=BIG, foreground=p["primary"])
        style.configure(f"{prefix}Hint.TLabel", background=background, foreground=p["hint"])
    style.configure("Status.TLabel", background=p["bg"], font=BOLD)
    style.configure("Banner.TLabel", font=BIG, padding=(px(14), px(9)))

    style.configure(
        "Treeview",
        rowheight=round(line * 1.65),
        background=p["surface"],
        fieldbackground=p["surface"],
        foreground=p["ink"],
        bordercolor=p["border"],
        lightcolor=p["surface"],
        darkcolor=p["area"],
        indent=px(20),
    )
    style.configure("Compact.Treeview", rowheight=round(line * 1.6), fieldbackground=p["area"])
    for name in ("Treeview.Heading", "Compact.Treeview.Heading"):
        style.configure(
            name,
            font=BOLD,
            padding=(px(5), px(6)),
            background=p["area"],
            foreground=p["primary_dark"],
            relief="flat",
        )
        style.map(name, background=[("active", p["area"])])
    style.map(
        "Treeview",
        background=[("selected", p["primary"])],
        foreground=[("selected", p["surface"])],
    )

    def button(
        name: str, background: str, ink: str, hover: str, font: str, border: str = p["border"]
    ) -> None:
        style.configure(
            name,
            font=font,
            padding=(px(12), px(8)),
            background=background,
            foreground=ink,
            bordercolor=border,
            lightcolor=background,
            darkcolor=background,
            anchor="center",
            width=0,
        )
        style.map(
            name,
            background=[("disabled", p["bg"]), ("pressed", hover), ("active", hover)],
            lightcolor=[("disabled", p["bg"]), ("active", hover)],
            darkcolor=[("disabled", p["bg"]), ("active", hover)],
            foreground=[("disabled", p["disabled"]), ("active", ink)],
            bordercolor=[("disabled", p["area"]), ("focus", p["accent"])],
        )

    button("TButton", p["area"], p["primary_dark"], p["stripe"], "TkDefaultFont")
    button("Toolbar.TButton", p["surface"], p["primary_dark"], p["area"], BOLD)
    button("Primary.TButton", p["primary"], p["surface"], p["primary_light"], BOLD, p["primary"])
    button("Accent.TButton", p["accent"], p["primary_dark"], p["accent_light"], BOLD, p["accent"])
    button("Danger.TButton", p["surface"], p["warn"], p["warn_bg"], "TkDefaultFont", p["warn"])
    button("TMenubutton", p["area"], p["primary_dark"], p["stripe"], "TkDefaultFont")
    style.configure("TMenubutton", arrowsize=px(6), arrowcolor=p["primary_dark"])

    tab_padding = (px(20), px(9))
    style.configure("TNotebook", background=p["bg"], borderwidth=0, tabmargins=(px(4), px(4), px(4), 0))
    style.configure(
        "TNotebook.Tab",
        font=BOLD,
        padding=tab_padding,
        background=p["area"],
        foreground=p["primary_dark"],
        bordercolor=p["border"],
    )
    # clam shrinks the tabs that are not the selected one (or the reverse): keep them all the same size
    style.map(
        "TNotebook.Tab",
        padding=[("selected", tab_padding)],
        expand=[("selected", (0, 0, 0, 0))],
        background=[("selected", p["primary"]), ("active", p["stripe"])],
        lightcolor=[("selected", p["primary"])],
        foreground=[("selected", p["surface"])],
    )
    for name in ("TEntry", "TCombobox"):
        style.configure(
            name,
            padding=px(5),
            fieldbackground=p["surface"],
            foreground=p["ink"],
            bordercolor=p["border"],
            lightcolor=p["surface"],
            insertwidth=2,
        )
        style.map(
            name,
            bordercolor=[("focus", p["primary"])],
            lightcolor=[("focus", p["primary"])],
            fieldbackground=[("readonly", p["surface"])],
            foreground=[("readonly", p["ink"])],
        )
    style.configure("TCombobox", arrowsize=px(11))
    style.configure("Card.TCheckbutton", background=p["surface"], indicatorsize=px(18), padding=px(4))
    style.configure("TCheckbutton", background=p["bg"], indicatorsize=px(18), padding=px(4))
    style.map("TCheckbutton", background=[("active", p["bg"])], indicatorcolor=[("selected", p["primary"])])
    style.configure("TScrollbar", arrowsize=px(11), background=p["area"], troughcolor=p["stripe"])
    style.configure(
        "Horizontal.TProgressbar", background=p["primary"], troughcolor=p["area"], thickness=px(20)
    )
    root.option_add("*TCombobox*Listbox.font", "TkDefaultFont")
    root.option_add("*TCombobox*Listbox.background", p["surface"])
    root.option_add("*TCombobox*Listbox.foreground", p["ink"])
    root.option_add("*Menu.font", "TkMenuFont")
    # Rolling the wheel over a closed list changed its value without the user noticing
    for event in ("<MouseWheel>", "<Shift-MouseWheel>", "<Button-4>", "<Button-5>", "<TouchpadScroll>"):
        try:
            root.unbind_class("TCombobox", event)
        except tk.TclError:
            pass
