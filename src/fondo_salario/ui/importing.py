"""Import dialogs: show what a file would add, ask, and add it."""

from __future__ import annotations

from tkinter import messagebox

from fondo_salario.importers.table import ImportFormatError, StructurePlan, WorkersPlan
from fondo_salario.ui.controller import ImportSummary


def problems_text(skipped: list[str]) -> str:
    if not skipped:
        return ""
    lines = [f"\nNo se pueden importar {len(skipped)} filas:"] + skipped[:15]
    if len(skipped) > 15:
        lines.append(f"… y {len(skipped) - 15} más")
    return "\n".join(lines)


def workers_plan_text(plan: WorkersPlan) -> str:
    lines = [f"• Trabajadores nuevos: {len(plan.new)}"]
    if sum(w.eligible for w in plan.new):
        lines.append(f"  (con derecho a cobro según el archivo: {sum(w.eligible for w in plan.new)})")
    if plan.unchanged:
        lines.append(f"• Ya estaban registrados (no se cambian): {plan.unchanged}")
    return "\n".join(lines)


def structure_plan_text(plan: StructurePlan) -> str:
    lines = []
    if plan.new_areas:
        lines.append(f"• Áreas nuevas: {len(plan.new_areas)}")
    if plan.new_positions:
        lines.append(f"• Cargos nuevos: {len(plan.new_positions)}")
    if plan.unchanged:
        lines.append(f"• Ya estaban registrados (no se cambian): {plan.unchanged}")
    return "\n".join(lines)


def nothing_new_text(unchanged: int, skipped: list[str]) -> str:
    if unchanged and not skipped:
        text = f"No hay registros nuevos: los {unchanged} del archivo ya estaban registrados."
    else:
        text = "No se agregó nada: el archivo no trae registros nuevos que se puedan importar."
    return text + problems_text(skipped)


def import_result_text(summary: ImportSummary) -> str:
    lines = ["Importación terminada."]
    if summary.workers_added:
        lines.append(f"• Trabajadores agregados: {summary.workers_added}.")
    if summary.areas_added:
        lines.append(f"• Áreas agregadas: {summary.areas_added}.")
    if summary.positions_added:
        lines.append(f"• Cargos agregados: {summary.positions_added}.")
    if summary.unchanged:
        lines.append(f"• Ya estaban registrados y no se cambiaron: {summary.unchanged}.")
    return "\n".join(lines) + problems_text(summary.skipped)


def import_with_confirmation(parent, app, title: str, plan_function, describe, apply, has_news) -> bool:
    """Pick a file, show what would be added, and add it after the user agrees. True when data changed."""
    path = app.ask_file(title, [("Excel o CSV", "*.xlsx *.csv"), ("Todos", "*.*")])
    if not path:
        return False
    try:
        plan = plan_function(path)
    except ImportFormatError as error:
        messagebox.showerror("Importar: el archivo no sigue la estructura", str(error), parent=parent)
        return False
    except Exception as error:  # unreadable file
        messagebox.showerror("Importar", f"No se pudo leer el archivo:\n{error}", parent=parent)
        return False
    if not has_news(plan):
        messagebox.showinfo("Importar", nothing_new_text(plan.unchanged, plan.skipped), parent=parent)
        return False
    question = "Se agregará lo siguiente (lo que ya existe no se cambia):\n\n" + describe(plan)
    question += problems_text(plan.skipped) + "\n\n¿Continuar?"
    if not messagebox.askokcancel("Importar", question, parent=parent):
        return False
    try:
        summary = apply(plan)
    except Exception as error:  # a failed write: show what is stored now instead of stale data
        app.changed()
        messagebox.showerror(
            "Importar", f"La importación se interrumpió y no se agregó nada:\n{error}", parent=parent
        )
        return False
    messagebox.showinfo("Importar", import_result_text(summary), parent=parent)
    app.changed()
    return True
