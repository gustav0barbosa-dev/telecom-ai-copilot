"""Transforma arquivos em seções (título, texto)."""

import io
import re
from dataclasses import dataclass
from pathlib import PurePath

from docx import Document as Docx
from pypdf import PdfReader

SUPPORTED = {".md", ".txt", ".pdf", ".docx"}


class ExtractionError(ValueError):
    pass


@dataclass
class Section:
    title: str
    text: str


def clean(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\x00", "")
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _split_by_headings(text: str) -> list[Section]:
    sections, title, lines = [], "Introdução", []
    for line in [*text.split("\n"), "## "]:
        if heading := re.match(r"#{1,4} (.*)", line):
            if body := clean("\n".join(lines)):
                sections.append(Section(title, body))
            title, lines = heading[1].strip(), []
        else:
            lines.append(line)
    return sections


def extract(filename: str, data: bytes) -> tuple[str, list[Section]]:
    """Devolve (título do documento, seções)."""
    path = PurePath(filename)
    suffix = path.suffix.lower()
    title = path.stem.replace("_", " ").replace("-", " ").strip().capitalize()
    if suffix not in SUPPORTED:
        raise ExtractionError("Formato não aceito. Use PDF, DOCX, TXT ou MD.")

    try:
        if suffix == ".pdf":
            pages = PdfReader(io.BytesIO(data)).pages
            sections = [
                Section(f"Página {n}", text)
                for n, page in enumerate(pages, 1)
                if (text := clean(page.extract_text() or ""))
            ]
        elif suffix == ".docx":
            lines = []
            for p in Docx(io.BytesIO(data)).paragraphs:
                is_heading = (p.style.name or "").startswith(("Heading", "Título"))
                lines.append(f"## {p.text}\n" if is_heading else f"{p.text}\n")
            sections = _split_by_headings("\n".join(lines))
        else:
            text = data.decode("utf-8-sig")
            if first := re.match(r"# (.+)\n", text):
                title = first[1].strip()
                text = text[first.end() :]
            sections = _split_by_headings(text)
    except UnicodeDecodeError:
        raise ExtractionError("O arquivo de texto precisa estar em UTF-8.") from None
    except Exception as exc:  # bibliotecas de PDF/DOCX lançam erros variados
        raise ExtractionError("Não foi possível ler o arquivo. Ele pode estar corrompido.") from exc

    if not sections:
        raise ExtractionError("Nenhum texto encontrado. PDFs digitalizados precisam de OCR antes.")
    return title, sections
