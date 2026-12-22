import time
import tkinter
from tkinter import filedialog, messagebox

import pytest


@pytest.fixture(autouse=True, scope="session")
def _patient_tcl():
    """On GitHub's Windows machines the antivirus can hold init.tcl for a moment: only that is tried again."""
    module, real = tkinter._tkinter, tkinter._tkinter.create

    def create(*args):
        for _attempt in range(20):
            try:
                return real(*args)
            except tkinter.TclError as error:
                if "init.tcl" not in str(error):
                    raise
                time.sleep(0.25)
        return real(*args)

    module.create = create
    yield
    module.create = real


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
