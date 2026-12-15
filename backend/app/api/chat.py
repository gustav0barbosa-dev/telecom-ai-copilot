import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.ai.copilot import answer
from app.ai.guard import mask_pii
from app.config import get_settings
from app.db import get_db
from app.models import AiLog, Conversation, Feedback, Message, User
from app.schemas import (
    ChatIn,
    ChatOut,
    ConversationDetail,
    ConversationOut,
    FeedbackIn,
    MessageOut,
)
from app.security import current_user

router = APIRouter(tags=["Atendimento"])


def _own_conversation(db: Session, user: User, conversation_id: uuid.UUID) -> Conversation:
    # 404, e não 403: não confirma que a conversa de outra pessoa existe.
    conversation = db.get(Conversation, conversation_id)
    if conversation is None or conversation.user_id != user.id:
        raise HTTPException(404, "Conversa não encontrada.")
    return conversation


def _history(messages: list[Message]) -> list[dict[str, str]]:
    return [
        {"text": question.content, "category": reply.payload["diagnosis"]["category"]}
        for question, reply in zip(messages[::2], messages[1::2], strict=False)
    ]


@router.post("/chat")
def chat(
    data: ChatIn, user: User = Depends(current_user), db: Session = Depends(get_db)
) -> ChatOut:
    since = datetime.now(UTC) - timedelta(minutes=1)
    recent = db.scalar(
        select(func.count()).where(AiLog.user_id == user.id, AiLog.created_at > since)
    )
    if recent >= get_settings().max_messages_per_minute:
        raise HTTPException(429, "Limite de mensagens por minuto atingido. Aguarde um instante.")

    text = mask_pii(data.message.strip())
    if data.conversation_id:
        conversation = _own_conversation(db, user, data.conversation_id)
        history = _history(conversation.messages)
    else:
        conversation, history = Conversation(user_id=user.id, title=text[:80]), []

    result = answer(db, text, history)

    # Pergunta e resposta são gravadas juntas: se algo falhar, não sobra metade.
    question = Message(role="user", content=text)
    reply = Message(role="assistant", content=result.answer, payload=result.payload())
    db.add(conversation)
    conversation.updated_at = func.now()
    db.flush()
    for message in (question, reply):
        message.conversation_id = conversation.id
        db.add(message)
        db.flush()  # garante a ordem de `seq`
    db.add(
        AiLog(
            user_id=user.id,
            category=result.diagnosis.category,
            status=result.status,
            generator=result.generator,
            **result.metrics,
        )
    )
    db.commit()
    return ChatOut(
        conversation_id=conversation.id,
        question=MessageOut.model_validate(question),
        reply=MessageOut.model_validate(reply),
    )


@router.get("/conversations", response_model=list[ConversationOut])
def list_conversations(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return db.scalars(
        select(Conversation)
        .where(Conversation.user_id == user.id)
        .order_by(Conversation.updated_at.desc())
        .limit(50)
    ).all()


@router.get("/conversations/{conversation_id}")
def get_conversation(
    conversation_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)
) -> ConversationDetail:
    conversation = _own_conversation(db, user, conversation_id)
    rows = db.execute(
        select(Message, Feedback.useful)
        .outerjoin(Feedback, Feedback.message_id == Message.id)
        .where(Message.conversation_id == conversation.id)
        .order_by(Message.seq)
    )
    return ConversationDetail(
        id=conversation.id,
        title=conversation.title,
        messages=[
            MessageOut.model_validate(m).model_copy(update={"useful": useful}) for m, useful in rows
        ],
    )


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(
    conversation_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)
) -> None:
    db.delete(_own_conversation(db, user, conversation_id))
    db.commit()


@router.put("/messages/{message_id}/feedback", status_code=204)
def give_feedback(
    message_id: uuid.UUID,
    data: FeedbackIn,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
) -> None:
    message = db.get(Message, message_id)
    if message is None or message.role != "assistant":
        raise HTTPException(404, "Mensagem não encontrada.")
    _own_conversation(db, user, message.conversation_id)
    values = {"useful": data.useful, "comment": mask_pii(data.comment) if data.comment else None}
    db.execute(
        insert(Feedback)
        .values(message_id=message_id, user_id=user.id, **values)
        .on_conflict_do_update(index_elements=["message_id"], set_=values)
    )
    db.commit()
