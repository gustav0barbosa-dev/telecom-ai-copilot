"""Fluxo de uma pergunta: classificar → diagnosticar → buscar → responder → verificar."""

import time
from dataclasses import asdict, dataclass
from typing import Any

from sqlalchemy.orm import Session

from app.ai import llm
from app.ai.classifier import classify
from app.ai.diagnosis import CATEGORIES, OUT_OF_SCOPE, Diagnosis, answers_question, diagnose
from app.ai.guard import check_citations, mask_pii
from app.ai.prompts import SYSTEM, build_user_prompt
from app.config import get_settings
from app.rag.retrieval import Hit, search

NOT_FOUND = (
    "Não encontrei na base de conhecimento um procedimento para este caso. "
    "Reformule com mais detalhes ou encaminhe para o próximo nível de suporte."
)
OUT_OF_SCOPE_REPLY = (
    "Esta pergunta parece estar fora de suporte de telecomunicações. "
    "Descreva o problema do cliente com internet, Wi-Fi, celular, equipamento ou fatura."
)


@dataclass
class Result:
    answer: str
    status: str  # respondida | sem_evidencia | fora_do_escopo
    generator: str  # llm | trecho | nenhum
    confidence: str  # alta | media | baixa
    category_probability: float
    diagnosis: Diagnosis
    sources: list[dict[str, Any]]
    warnings: list[str]
    metrics: dict[str, Any]

    def payload(self) -> dict[str, Any]:
        data = asdict(self)
        data.pop("answer")
        data.pop("metrics")
        data["category_label"] = CATEGORIES[self.diagnosis.category]
        return data


def _excerpt_answer(hits: list[Hit]) -> str:
    text = f"**{hits[0].section}** [1]\n\n{hits[0].content}"
    related = [f"{h.section} [{i}]" for i, h in enumerate(hits[1:3], 2)]
    return text + (f"\n\nVeja também: {'; '.join(related)}." if related else "")


def _confidence(similarity: float, probability: float, minimum: float) -> str:
    """Heurística sobre a busca e a classificação. Não é probabilidade de acerto."""
    if similarity >= minimum + 0.25 and probability >= 0.5:
        return "alta"
    if similarity >= minimum + 0.1:
        return "media"
    return "baixa"


def resolve_context(message: str, history: list[dict[str, str]]) -> tuple[str, str, float]:
    """Decide se a mensagem continua o assunto anterior. Devolve (texto, categoria, prob.).

    `history` traz os turnos anteriores: {"text": ..., "category": ...}.
    """
    category, probability = classify(message)
    previous = history[-1] if history else None
    if previous and previous["category"] != OUT_OF_SCOPE:
        # Respostas curtas como "já reiniciei, só no celular" não se classificam sozinhas.
        continues = (
            category == previous["category"]
            or probability < 0.5
            or answers_question(previous["category"], message)
        )
        if continues:
            same_topic = []
            for turn in reversed(history[-5:]):
                if turn["category"] != previous["category"]:
                    break
                same_topic.insert(0, turn["text"])
            return "\n".join([*same_topic, message]), previous["category"], probability
    return message, category, probability


def answer(db: Session, message: str, history: list[dict[str, str]] | None = None) -> Result:
    settings = get_settings()
    started = time.perf_counter()
    question = mask_pii(message)
    context, category, probability = resolve_context(question, history or [])
    diagnosis = diagnose(category, context)

    hits = search(db, context)
    retrieval_ms = round((time.perf_counter() - started) * 1000)
    similarity = max((h.similarity for h in hits), default=0.0)

    minimum = settings.min_similarity
    off_topic = category == OUT_OF_SCOPE and similarity < minimum + 0.2
    warnings: list[str] = []
    completion = None
    generation_started = time.perf_counter()

    if off_topic or similarity < minimum:
        text = OUT_OF_SCOPE_REPLY if off_topic else NOT_FOUND
        status = "fora_do_escopo" if off_topic else "sem_evidencia"
        generator, confidence, cited, hits = "nenhum", "baixa", [], []
        if off_topic:
            diagnosis = Diagnosis(OUT_OF_SCOPE)
    else:
        status, generator = "respondida", "trecho"
        confidence = _confidence(similarity, probability, minimum)
        text, cited = "", []
        if settings.llm_provider != "none":
            try:
                completion = llm.complete(SYSTEM, build_user_prompt(context, diagnosis, hits))
                text, cited = check_citations(completion.text, len(hits))
                if cited:
                    generator = "llm"
                else:
                    warnings.append("O modelo não citou fontes; a resposta dele foi descartada.")
            except llm.LLMError as exc:
                warnings.append(f"Modelo de linguagem indisponível ({exc}).")
        if not cited:
            text, cited = check_citations(_excerpt_answer(hits), len(hits))

    generation_ms = round((time.perf_counter() - generation_started) * 1000)
    tokens_in = completion.tokens_input if completion else 0
    tokens_out = completion.tokens_output if completion else 0
    cost = (tokens_in * settings.llm_price_input + tokens_out * settings.llm_price_output) / 1e6
    return Result(
        answer=text,
        status=status,
        generator=generator,
        confidence=confidence,
        category_probability=round(probability, 2),
        diagnosis=diagnosis,
        sources=[
            {
                "number": i,
                "document_id": str(h.document_id),
                "document": h.document,
                "section": h.section,
                "content": h.content,
                "similarity": round(h.similarity, 2),
            }
            for i, h in enumerate(hits, 1)
            if i in cited
        ],
        warnings=warnings,
        metrics={
            "top_similarity": similarity,
            "retrieval_ms": retrieval_ms,
            "generation_ms": generation_ms,
            "total_ms": round((time.perf_counter() - started) * 1000),
            "tokens_input": tokens_in,
            "tokens_output": tokens_out,
            "cost": cost,
        },
    )
