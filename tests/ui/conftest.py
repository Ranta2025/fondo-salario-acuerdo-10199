from tkinter import filedialog, messagebox

import pytest


@pytest.fixture(autouse=True)
def _no_real_dialogs(monkeypatch):
    """A dialog that a test did not expect would wait for ever: make it fail at once instead."""

    def unexpected(name):
        def fail(*args, **_kwargs):
            pytest.fail(f"unexpected dialog {name}: {args}")

        return fail

    for name in ("showinfo", "showwarning", "showerror", "askyesno", "askokcancel", "askyesnocancel"):
        monkeypatch.setattr(messagebox, name, unexpected(name))
    for name in ("askopenfilename", "asksaveasfilename"):
        monkeypatch.setattr(filedialog, name, unexpected(name))
