"""Slow work (network, disk) in a thread, with its result delivered to the window."""

from __future__ import annotations

import queue
import threading
import tkinter as tk
from collections.abc import Callable
from typing import Any


def run_in_background(
    widget: tk.Misc,
    work: Callable[[Callable[[float], None]], Any],
    done: Callable[[Any, BaseException | None], None],
    progress: Callable[[float], None] | None = None,
) -> None:
    """Run `work(report)` in a thread; call `done(result, error)` in the window's thread.

    tkinter can only be used from its own thread, so both the result and the values that `work` reports
    travel in a queue that the window reads. Nothing is called once the widget has been destroyed.
    """
    messages: queue.SimpleQueue = queue.SimpleQueue()

    def run() -> None:
        try:
            messages.put(("done", work(lambda value: messages.put(("progress", value))), None))
        except BaseException as error:  # noqa: BLE001 - every failure is handed to `done`
            messages.put(("done", None, error))

    def read() -> None:
        try:
            if not widget.winfo_exists():
                return
        except tk.TclError:
            return
        latest = None
        while not messages.empty():
            message = messages.get()
            if message[0] == "done":
                if latest is not None and progress:
                    progress(latest)
                done(message[1], message[2])
                return
            latest = message[1]
        if latest is not None and progress:
            progress(latest)
        widget.after(80, read)

    threading.Thread(target=run, daemon=True).start()
    widget.after(80, read)
