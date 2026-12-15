"""Divide seções em fragmentos sem cortar procedimentos no meio de um passo."""

import re
from dataclasses import dataclass

from app.rag.extraction import Section

MAX_CHARS = 1200


@dataclass
class Chunk:
    section: str
    content: str


def _units(text: str, max_chars: int) -> list[str]:
    """Quebra em linhas; linhas longas viram frases; frases longas são fatiadas."""
    units: list[str] = []
    for line in text.split("\n"):
        if len(line) <= max_chars:
            units.append(line)
            continue
        for sentence in re.split(r"(?<=[.!?;])\s+", line):
            units += [sentence[i : i + max_chars] for i in range(0, len(sentence), max_chars)]
    return units


def chunk_sections(sections: list[Section], max_chars: int = MAX_CHARS) -> list[Chunk]:
    chunks: list[Chunk] = []
    for section in sections:
        current: list[str] = []
        for unit in _units(section.text, max_chars):
            if current and len("\n".join([*current, unit])) > max_chars:
                chunks.append(Chunk(section.title, "\n".join(current).strip()))
                # Sobreposição: a última linha se repete no próximo fragmento.
                last = current[-1]
                current = [last] if 0 < len(last) and len(last) + len(unit) < max_chars else []
            current.append(unit)
        if text := "\n".join(current).strip():
            chunks.append(Chunk(section.title, text))
    return chunks
