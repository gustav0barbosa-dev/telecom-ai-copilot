import hashlib

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.guard import find_injection
from app.models import Document, DocumentChunk
from app.rag.chunking import chunk_sections
from app.rag.embeddings import get_embedder
from app.rag.extraction import ExtractionError, extract


class DuplicateDocument(ValueError):
    pass


def ingest(db: Session, filename: str, data: bytes) -> Document:
    """Extração → limpeza → verificação → chunking → embeddings → banco."""
    digest = hashlib.sha256(data).hexdigest()
    if db.scalar(select(Document.id).where(Document.content_hash == digest)):
        raise DuplicateDocument("Este documento já está na base.")

    title, sections = extract(filename, data)
    if suspicious := find_injection("\n".join(s.text for s in sections)):
        raise ExtractionError(
            f"Documento recusado: contém texto que parece instrução para a IA (“{suspicious}”)."
        )

    chunks = chunk_sections(sections)
    embedder = get_embedder()
    # Título e seção entram no embedding para o fragmento não perder o contexto.
    vectors = embedder.embed([f"{title}. {c.section}. {c.content}" for c in chunks])

    document = Document(title=title, source=filename, content_hash=digest)
    document.chunks = [
        DocumentChunk(
            position=i,
            section=chunk.section,
            content=chunk.content,
            embedding=vector,
            embedding_model=embedder.name,
        )
        for i, (chunk, vector) in enumerate(zip(chunks, vectors, strict=True))
    ]
    db.add(document)
    db.commit()
    return document
