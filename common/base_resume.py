"""Resolves the master resume, rebuilding a DOCX from the attached PDF when needed."""
from pathlib import Path

from docx import Document

PROJECT_DIR = Path(__file__).resolve().parent.parent


def ensure_master_docx() -> Path:
    """Returns a master DOCX; if only the PDF exists, converts its text to DOCX first."""
    docx_path = PROJECT_DIR / "Abhishek_Anand_Resume.docx"
    if docx_path.exists():
        return docx_path

    docx_path = PROJECT_DIR / "runtime" / "generated" / "Abhishek_Anand_Resume_base.docx"
    if docx_path.exists():
        return docx_path

    pdf_path = PROJECT_DIR / "Abhishek_Anand_Resume.pdf"
    if not pdf_path.exists():
        raise FileNotFoundError(
            "No base resume found. Place Abhishek_Anand_Resume.pdf (or .docx) in the project root."
        )

    from pypdf import PdfReader

    reader = PdfReader(str(pdf_path))
    text = "\n".join((page.extract_text() or "") for page in reader.pages)

    document = Document()
    for line in text.splitlines():
        stripped = line.strip()
        if stripped:
            document.add_paragraph(stripped)
    docx_path.parent.mkdir(parents=True, exist_ok=True)
    document.save(str(docx_path))
    return docx_path
