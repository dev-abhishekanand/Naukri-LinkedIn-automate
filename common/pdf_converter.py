"""Converts DOCX resumes to clean, universally readable PDFs.

Cross-platform: uses macOS ``textutil``, LibreOffice (``soffice``) when present,
or a built-in python-docx -> HTML fallback, then renders the HTML to PDF with
Playwright.
"""

import html as html_lib
import shutil
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright
from common.browser_factory import launch_chrome_browser


def _render_html_to_pdf(html_path: str, pdf_path: str):
    """Subprocess renderer to avoid Playwright sync loop conflicts."""
    with sync_playwright() as p:
        browser = launch_chrome_browser(p, headless=True)
        page = browser.new_page()
        page.goto(Path(html_path).resolve().as_uri())
        page.pdf(
            path=str(pdf_path),
            format="A4",
            margin={"top": "0.4in", "bottom": "0.4in", "left": "0.4in", "right": "0.4in"},
            print_background=True,
        )
        browser.close()


def _iter_docx_blocks(document):
    """Yields paragraphs and tables from a python-docx document in order."""
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    for child in document.element.body.iterchildren():
        if child.tag.endswith("}p"):
            yield Paragraph(child, document)
        elif child.tag.endswith("}tbl"):
            yield Table(child, document)


def _run_inner_html(run) -> str:
    text = html_lib.escape(run.text)
    if not text:
        return ""
    if run.bold:
        text = f"<strong>{text}</strong>"
    if run.italic:
        text = f"<em>{text}</em>"
    if run.underline:
        text = f"<u>{text}</u>"
    return text


def _docx_to_html_fallback(docx_file: Path, html_file: Path) -> None:
    """Minimal DOCX -> HTML conversion using python-docx (no external tools)."""
    from docx import Document

    document = Document(str(docx_file))
    body_parts = []

    for block in _iter_docx_blocks(document):
        if block.__class__.__name__ == "Table":
            rows = []
            for row in block.rows:
                cells = "".join(
                    f"<td>{html_lib.escape(cell.text)}</td>" for cell in row.cells
                )
                rows.append(f"<tr>{cells}</tr>")
            body_parts.append(f"<table>{''.join(rows)}</table>")
            continue

        style_name = (block.style.name or "").lower() if block.style else ""
        inner = "".join(_run_inner_html(run) for run in block.runs)
        if not inner.strip():
            body_parts.append("<p>&nbsp;</p>")
            continue
        if "title" in style_name:
            body_parts.append(f"<h1>{inner}</h1>")
        elif "heading 1" in style_name:
            body_parts.append(f"<h2>{inner}</h2>")
        elif "heading" in style_name:
            body_parts.append(f"<h3>{inner}</h3>")
        elif "list" in style_name:
            body_parts.append(f"<li>{inner}</li>")
        else:
            body_parts.append(f"<p>{inner}</p>")

    html_file.write_text(
        "<!doctype html><html><head><meta charset='utf-8'><style>"
        "@page { size: A4; margin: 0; }"
        "body { font-family: Calibri, 'Segoe UI', Arial, sans-serif; font-size: 10.5pt;"
        " color: #111; margin: 0.4in; line-height: 1.35; }"
        "h1, h2, h3 { margin: 0.3em 0 0.15em; }"
        "p { margin: 0.15em 0; }"
        "table { border-collapse: collapse; width: 100%; }"
        "td, th { padding: 2px 6px; vertical-align: top; }"
        "</style></head><body>" + "".join(body_parts) + "</body></html>",
        encoding="utf-8",
    )


def _docx_to_html(docx_file: Path, html_file: Path) -> None:
    """Converts DOCX to HTML using the best tool available on this machine."""
    if sys.platform == "darwin" and shutil.which("textutil"):
        subprocess.run(
            ["textutil", "-convert", "html", str(docx_file), "-output", str(html_file)],
            check=True,
            capture_output=True,
        )
        return

    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if soffice:
        subprocess.run(
            [
                soffice,
                "--headless",
                "--convert-to",
                "html",
                "--outdir",
                str(docx_file.parent),
                str(docx_file),
            ],
            check=True,
            capture_output=True,
        )
        if html_file.exists():
            return

    _docx_to_html_fallback(docx_file, html_file)


def convert_docx_to_pdf(docx_path: str) -> str:
    """Converts a DOCX resume file into a pixel-perfect PDF file."""
    docx_file = Path(docx_path).resolve()
    if not docx_file.exists():
        raise FileNotFoundError(f"DOCX file not found: {docx_file}")

    html_file = docx_file.with_suffix(".html")
    pdf_file = docx_file.with_suffix(".pdf")

    # 1. Convert DOCX to HTML with the best available tool for this platform
    _docx_to_html(docx_file, html_file)

    # 2. Render HTML to PDF via isolated subprocess
    code = (
        f"from common.pdf_converter import _render_html_to_pdf; "
        f"_render_html_to_pdf({str(html_file)!r}, {str(pdf_file)!r})"
    )
    res = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Playwright PDF rendering failed: {res.stderr}")

    # Remove temporary HTML file
    if html_file.exists():
        html_file.unlink()

    return str(pdf_file)
