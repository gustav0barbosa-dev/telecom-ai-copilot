from functools import lru_cache

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline, make_pipeline, make_union

from app.ai.training_data import EXAMPLES


def build_pipeline() -> Pipeline:
    return make_pipeline(
        make_union(
            TfidfVectorizer(ngram_range=(1, 2), strip_accents="unicode", sublinear_tf=True),
            # Pedaços de palavras toleram erros de digitação e flexões.
            TfidfVectorizer(
                analyzer="char_wb", ngram_range=(3, 5), strip_accents="unicode", sublinear_tf=True
            ),
        ),
        LogisticRegression(alpha=0.05, max_iter=1000),
    )


def training_set() -> tuple[list[str], list[str]]:
    pairs = [(text, label) for label, texts in EXAMPLES.items() for text in texts]
    texts, labels = zip(*pairs, strict=True)
    return list(texts), list(labels)


@lru_cache
def _trained() -> Pipeline:
    # São poucos exemplos: treinar leva milissegundos e dispensa salvar o modelo.
    return build_pipeline().fit(*training_set())


def classify(text: str) -> tuple[str, float]:
    """Devolve (categoria, probabilidade)."""
    model = _trained()
    probabilities = model.predict_proba([text])[0]
    best = probabilities.argmax()
    return str(model.classes_[best]), float(probabilities[best])
