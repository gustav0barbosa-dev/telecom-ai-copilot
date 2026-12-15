"""Busca semântica, textual e híbrida."""

import re
import unicodedata
import uuid
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import func, literal_column, select
from sqlalchemy.orm import Session

from app.models import Document, DocumentChunk
from app.rag.embeddings import get_embedder

Strategy = Literal["semantica", "textual", "hibrida"]
CANDIDATES = 20
RRF_K = 60

STOPWORDS = set(
    """a ao aos as ate com como da das de dela dele do dos e ela ele em entre era essa esse esta
    estao estava estou eu foi ha isso isto ja la lhe mais mas me mesmo meu minha muito na nao nas
    nem no nos o os ou para pela pelo por pra qual quando que quem se sem ser seu sua so tambem
    tem tenho ter um uma voce vou cliente clientes diz disse fala faz fazer fica ficar posso pode
    devo""".split()
)


@dataclass
class Hit:
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document: str
    section: str
    content: str
    similarity: float
    score: float = 0.0


def query_terms(text: str) -> list[str]:
    plain = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
    words = re.findall(r"[a-z0-9]+", plain)
    return list(dict.fromkeys(w for w in words if len(w) > 1 and w not in STOPWORDS))


def search(db: Session, query: str, strategy: Strategy = "hibrida", limit: int = 4) -> list[Hit]:
    embedder = get_embedder()
    vector = embedder.embed([query])[0]
    similarity = (1 - DocumentChunk.embedding.cosine_distance(vector)).label("similarity")
    # Vetores de modelos diferentes não são comparáveis entre si.
    base = (
        select(DocumentChunk, Document.title, similarity)
        .join(Document)
        .where(DocumentChunk.embedding_model == embedder.name)
    )

    rankings = []
    if strategy != "textual":
        nearest = base.order_by(DocumentChunk.embedding.cosine_distance(vector))
        rankings.append(db.execute(nearest.limit(CANDIDATES)).all())
    if strategy != "semantica" and (terms := query_terms(query)):
        # Os termos têm só letras e números, então não há operador a escapar.
        tsquery = func.to_tsquery("pt_busca", " | ".join(terms))
        tsv = literal_column("document_chunks.tsv")
        textual = base.where(tsv.op("@@")(tsquery)).order_by(
            func.ts_rank(tsv, tsquery).desc(), DocumentChunk.id
        )
        rankings.append(db.execute(textual.limit(CANDIDATES)).all())

    # Reciprocal Rank Fusion: soma 1/(k + posição) de cada lista. Dispensa
    # normalizar escalas diferentes (cosseno e ts_rank).
    hits: dict[uuid.UUID, Hit] = {}
    for rows in rankings:
        for rank, (chunk, title, sim) in enumerate(rows, 1):
            hit = hits.setdefault(
                chunk.id,
                Hit(chunk.id, chunk.document_id, title, chunk.section, chunk.content, float(sim)),
            )
            hit.score += 1 / (RRF_K + rank)
    return sorted(hits.values(), key=lambda h: h.score, reverse=True)[:limit]
