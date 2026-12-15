import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import Integer, case, cast, func, select
from sqlalchemy.orm import Session

from app.ai.diagnosis import CATEGORIES
from app.config import get_settings
from app.db import get_db
from app.models import AiLog, Document, DocumentChunk, Feedback
from app.rag.extraction import ExtractionError
from app.rag.ingestion import DuplicateDocument, ingest
from app.schemas import DocumentOut, MetricsOut
from app.security import require_admin

router = APIRouter(tags=["Administração"], dependencies=[Depends(require_admin)])


@router.get("/documents")
def list_documents(db: Session = Depends(get_db)) -> list[DocumentOut]:
    rows = db.execute(
        select(Document, func.count(DocumentChunk.id))
        .outerjoin(DocumentChunk)
        .group_by(Document.id)
        .order_by(Document.title)
    )
    return [
        DocumentOut(id=d.id, title=d.title, source=d.source, created_at=d.created_at, chunks=n)
        for d, n in rows
    ]


@router.post("/documents", status_code=201)
def upload_document(file: UploadFile = File(), db: Session = Depends(get_db)) -> DocumentOut:
    limit = get_settings().max_upload_mb * 1024 * 1024
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, f"O arquivo passa de {get_settings().max_upload_mb} MB.")
    try:
        document = ingest(db, file.filename or "", data)
    except DuplicateDocument as exc:
        raise HTTPException(409, str(exc)) from None
    except ExtractionError as exc:
        raise HTTPException(422, str(exc)) from None
    return DocumentOut(
        id=document.id,
        title=document.title,
        source=document.source,
        created_at=document.created_at,
        chunks=len(document.chunks),
    )


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(document_id: uuid.UUID, db: Session = Depends(get_db)) -> None:
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(404, "Documento não encontrado.")
    db.delete(document)
    db.commit()


@router.get("/metrics")
def metrics(db: Session = Depends(get_db)) -> MetricsOut:
    def percentile(p: float):
        return cast(func.percentile_cont(p).within_group(AiLog.total_ms), Integer)

    total, answered, p50, p95, tokens, cost = db.execute(
        select(
            func.count(),
            func.avg(case((AiLog.status == "respondida", 1.0), else_=0.0)),
            percentile(0.5),
            percentile(0.95),
            func.coalesce(func.sum(AiLog.tokens_input + AiLog.tokens_output), 0),
            func.coalesce(func.sum(AiLog.cost), 0),
        )
    ).one()
    feedback_count, useful = db.execute(
        select(func.count(), func.avg(case((Feedback.useful, 1.0), else_=0.0)))
    ).one()
    by_category = db.execute(
        select(AiLog.category, func.count()).group_by(AiLog.category).order_by(func.count().desc())
    ).all()
    return MetricsOut(
        questions=total,
        answered_rate=answered,
        useful_rate=useful,
        feedback_count=feedback_count,
        latency_p50_ms=p50,
        latency_p95_ms=p95,
        tokens=tokens,
        cost=cost,
        by_category={CATEGORIES.get(c, c): n for c, n in by_category},
    )
