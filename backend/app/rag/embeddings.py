from functools import lru_cache
from typing import Protocol

from app.config import get_settings

DIMENSION = 384


class Embedder(Protocol):
    name: str

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class FastEmbedEmbedder:
    """Modelo multilíngue executado localmente, sem custo por chamada."""

    def __init__(self, model: str):
        from fastembed import TextEmbedding

        self.name = model
        self._model = TextEmbedding(model)

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors = [v.tolist() for v in self._model.embed(texts)]
        if vectors and len(vectors[0]) != DIMENSION:
            raise RuntimeError(
                f"{self.name} gera {len(vectors[0])} dimensões, mas o banco espera {DIMENSION}. "
                "Ajuste schema.sql, models.py e embeddings.py."
            )
        return vectors


class HashEmbedder:
    """Compara pedaços de palavras, não significado. Serve para testes sem download."""

    name = "hash-384"

    def __init__(self):
        from sklearn.feature_extraction.text import HashingVectorizer

        self._vectorizer = HashingVectorizer(
            n_features=DIMENSION, analyzer="char_wb", ngram_range=(3, 5), strip_accents="unicode"
        )

    def embed(self, texts: list[str]) -> list[list[float]]:
        return self._vectorizer.transform(texts).toarray().tolist()


@lru_cache
def get_embedder() -> Embedder:
    settings = get_settings()
    if settings.embedding_provider == "hash":
        return HashEmbedder()
    return FastEmbedEmbedder(settings.embedding_model)
