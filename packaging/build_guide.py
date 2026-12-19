"""Build docs/Guia_de_uso.pdf from docs/GUIA_DE_USO.md.

The user guide is written in Markdown with a deliberately small subset (headings, paragraphs,
lists, tables, blockquotes, bold and inline code), converted here to a print-ready HTML styled
with the app palette and printed to PDF with headless Chromium.

Run from the repository root:  .venv/bin/python packaging/build_guide.py
Requires Chromium on PATH (only to regenerate the PDF; the PDF is committed).
"""

from __future__ import annotations

import base64
import html
import re
import subprocess
import tempfile
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUIDE_MD = ROOT / "docs" / "GUIA_DE_USO.md"
GUIDE_PDF = ROOT / "docs" / "Guia_de_uso.pdf"
ICON = ROOT / "src" / "fondo_salario" / "assets" / "icon.png"

CSS = """
@page { size: A4; margin: 16mm 15mm 17mm 15mm; }
* { box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body {
  margin: 0; color: #253038; background: #ffffff;
  font-family: "DejaVu Sans", "Liberation Sans", Arial, sans-serif;
  font-size: 10.6pt; line-height: 1.48;
}
.cover {
  display: flex; align-items: center; gap: 22px;
  background: #0f4c5c; color: #fffdf8; border-radius: 12px; padding: 26px 28px;
}
.cover img { width: 108px; height: 108px; flex: 0 0 auto; }
.cover .brand { margin: 0 0 4px; color: #f7d982; font-size: 10pt; letter-spacing: .3px; }
.cover h1 { margin: 0; font-size: 27pt; line-height: 1.1; color: #fffdf8; border: 0; padding: 0; }
.cover .subtitle { margin: 6px 0 0; font-size: 11pt; color: #f7d982; }
.cover .subtitle strong { color: #f7d982; }
.cover .lead { margin: 16px 0 0; font-size: 10.8pt; line-height: 1.5; color: #fffdf8; }
nav.toc {
  background: #f7f2e7; border: 1px solid #e4d7bb; border-radius: 10px;
  padding: 14px 22px 12px; margin: 18px 0 0; break-after: page;
}
nav.toc h2 {
  margin: 0 0 6px; font-size: 13pt; color: #0f4c5c; border: 0; padding: 0; break-before: auto;
}
nav.toc .toc-list { columns: 2; column-gap: 30px; }
nav.toc a { display: block; color: #0f4c5c; text-decoration: none; margin: 4px 0; break-inside: avoid; }
h2 {
  font-size: 17pt; color: #0f4c5c; margin: 0 0 12px; padding-bottom: 6px;
  border-bottom: 3px solid #e3a419; break-before: page; break-after: avoid;
}
h2.no-break { break-before: auto; }
h3 { font-size: 12pt; color: #0f4c5c; margin: 16px 0 6px; break-after: avoid; }
p { margin: 0 0 8px; }
ul, ol { margin: 4px 0 10px; padding-left: 22px; }
li { margin: 3px 0; }
strong { color: #0a3642; }
code {
  font-family: "DejaVu Sans Mono", "Liberation Mono", monospace; font-size: 9.6pt;
  background: #f1e9d8; border-radius: 3px; padding: 1px 4px;
}
table { width: 100%; border-collapse: collapse; margin: 8px 0 14px; font-size: 9.7pt; }
thead { display: table-header-group; }
tr { break-inside: avoid; }
th {
  background: #0f4c5c; color: #fffdf8; text-align: left; padding: 7px 8px;
  font-weight: bold; border: 1px solid #0a3642;
}
td { padding: 6px 8px; border: 1px solid #d9cbb0; vertical-align: top; }
tbody tr:nth-child(even) td { background: #f7f2e7; }
aside.note {
  background: #fff6d9; border-left: 5px solid #e3a419; border-radius: 0 8px 8px 0;
  padding: 10px 14px; margin: 10px 0 14px; break-inside: avoid;
}
aside.note p { margin: 0 0 6px; }
aside.note p:last-child { margin-bottom: 0; }
"""

BLOCK_START = re.compile(r"^(#{1,3} |\| |> |[-*] |\d+\. |\[\[TOC\]\]|---+$)")


def slug(text: str) -> str:
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-") or "seccion"


def inline(text: str) -> str:
    escaped = html.escape(text, quote=False)
    escaped = re.sub(r"`([^`]+)`", r"<code>\1</code>", escaped)
    return re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)


def parse_blocks(markdown: str) -> list[tuple[str, object]]:
    lines = markdown.splitlines()
    blocks: list[tuple[str, object]] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if line.strip() == "[[TOC]]":
            blocks.append(("toc", None))
            i += 1
            continue
        if re.fullmatch(r"-{3,}", line.strip()):
            i += 1
            continue
        heading = re.match(r"^(#{1,3}) (.*)$", line)
        if heading:
            blocks.append((f"h{len(heading.group(1))}", heading.group(2).strip()))
            i += 1
            continue
        if line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            header, body = rows[0], []
            for row in rows[1:]:
                if all(re.fullmatch(r":?-{2,}:?", c or "--") for c in row):
                    continue
                body.append(row)
            blocks.append(("table", (header, body)))
            continue
        if line.lstrip().startswith(">"):
            paragraphs: list[str] = []
            current: list[str] = []
            while i < len(lines) and lines[i].lstrip().startswith(">"):
                text = re.sub(r"^\s*> ?", "", lines[i]).strip()
                if text:
                    current.append(text)
                elif current:
                    paragraphs.append(" ".join(current))
                    current = []
                i += 1
            if current:
                paragraphs.append(" ".join(current))
            blocks.append(("note", paragraphs))
            continue
        if re.match(r"^\s*([-*]|\d+\.) ", line):
            items: list[tuple[int, bool, str]] = []
            while i < len(lines):
                m = re.match(r"^(\s*)([-*]|\d+\.) (.*)$", lines[i])
                if not m:
                    break
                indent = len(m.group(1))
                ordered = bool(re.match(r"\d+\.", m.group(2)))
                text = m.group(3).strip()
                i += 1
                while (
                    i < len(lines)
                    and lines[i].strip()
                    and not re.match(r"^\s*([-*]|\d+\.) ", lines[i])
                    and not BLOCK_START.match(lines[i])
                ):
                    text += " " + lines[i].strip()
                    i += 1
                items.append((indent, ordered, text))
            blocks.append(("list", items))
            continue
        paragraph = [line.strip()]
        i += 1
        while i < len(lines) and lines[i].strip() and not BLOCK_START.match(lines[i]):
            paragraph.append(lines[i].strip())
            i += 1
        blocks.append(("p", " ".join(paragraph)))
    return blocks


def render_list(items: list[tuple[int, bool, str]]) -> str:
    out: list[str] = []
    stack: list[tuple[int, str]] = []
    for indent, ordered, text in items:
        tag = "ol" if ordered else "ul"
        while stack and indent < stack[-1][0]:
            out.append(f"</{stack.pop()[1]}>")
        if not stack or indent > stack[-1][0]:
            out.append(f"<{tag}>")
            stack.append((indent, tag))
        elif stack[-1][1] != tag:
            out.append(f"</{stack.pop()[1]}>")
            out.append(f"<{tag}>")
            stack.append((indent, tag))
        out.append(f"<li>{inline(text)}</li>")
    while stack:
        out.append(f"</{stack.pop()[1]}>")
    return "".join(out)


def render_table(header: list[str], body: list[list[str]]) -> str:
    head = "".join(f"<th>{inline(cell)}</th>" for cell in header)
    rows = "\n".join(
        "<tr>" + "".join(f"<td>{inline(cell)}</td>" for cell in row) + "</tr>" for row in body
    )
    return f"<table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>"


def build_html(blocks: list[tuple[str, object]]) -> str:
    idx = 0
    cover_title, cover_subtitle, cover_lead = "Guía de uso", "", ""
    if idx < len(blocks) and blocks[idx][0] == "h1":
        cover_title = str(blocks[idx][1])
        idx += 1
    if idx < len(blocks) and blocks[idx][0] == "p":
        cover_subtitle = str(blocks[idx][1])
        idx += 1
    if idx < len(blocks) and blocks[idx][0] == "p":
        cover_lead = str(blocks[idx][1])
        idx += 1
    icon_b64 = base64.b64encode(ICON.read_bytes()).decode("ascii")
    cover = (
        f'<section class="cover"><img src="data:image/png;base64,{icon_b64}" alt="Icono de la aplicación">'
        f'<div><p class="brand">FONDO DE SALARIO</p><h1>{inline(cover_title)}</h1>'
        f'<p class="subtitle">{inline(cover_subtitle)}</p>'
        f'<p class="lead">{inline(cover_lead)}</p></div></section>'
    )

    toc_items = [
        (slug(str(payload)), str(payload)) for kind, payload in blocks[idx:] if kind == "h2"
    ]
    links = "".join(f'<a href="#{anchor}">{inline(text)}</a>' for anchor, text in toc_items)
    toc_html = f'<nav class="toc"><h2>Contenido</h2><div class="toc-list">{links}</div></nav>'

    body: list[str] = []
    first_h2 = True
    for kind, payload in blocks[idx:]:
        if kind == "toc":
            body.append(toc_html)
            continue
        if kind == "h2":
            anchor = slug(str(payload))
            cls = "no-break" if first_h2 else ""
            first_h2 = False
            body.append(f'<h2 id="{anchor}" class="{cls}">{inline(str(payload))}</h2>')
        elif kind == "h3":
            body.append(f"<h3>{inline(str(payload))}</h3>")
        elif kind == "p":
            body.append(f"<p>{inline(str(payload))}</p>")
        elif kind == "note":
            paras = "".join(f"<p>{inline(str(p))}</p>" for p in payload)
            body.append(f'<aside class="note">{paras}</aside>')
        elif kind == "list":
            body.append(render_list(payload))
        elif kind == "table":
            header, rows = payload
            body.append(render_table(header, rows))
    return (
        '<!DOCTYPE html><html lang="es"><head><meta charset="utf-8">'
        f"<title>{html.escape(cover_title)} — Fondo de salario</title>"
        f"<style>{CSS}</style></head><body>{cover}{''.join(body)}</body></html>"
    )


def main() -> None:
    document = build_html(parse_blocks(GUIDE_MD.read_text(encoding="utf-8")))
    with tempfile.TemporaryDirectory() as folder:
        html_path = Path(folder) / "guia.html"
        html_path.write_text(document, encoding="utf-8")
        command = [
            "chromium",
            "--headless",
            "--disable-gpu",
            "--no-sandbox",
            "--no-pdf-header-footer",
            "--print-to-pdf=" + str(GUIDE_PDF),
            "--virtual-time-budget=2000",
            html_path.as_uri(),
        ]
        subprocess.run(command, check=True, capture_output=True)
    print(f"Guide written to {GUIDE_PDF}")


if __name__ == "__main__":
    main()
