"""Mapeamento das tabelas. A estrutura do banco é definida em schema.sql."""

import uuid
from datetime import datetime
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import FetchedValue, ForeignKey, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    type_annotation_map = {str: Text}


class User(Base):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str]
    email: Mapped[str]
    password_hash: Mapped[str]
    role: Mapped[str]


class Conversation(Base):
    __tablename__ = "conversations"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    title: Mapped[str]
    updated_at: Mapped[datetime] = mapped_column(server_default=FetchedValue())
    messages: Mapped[list["Message"]] = relationship(
        order_by="Message.seq", passive_deletes=True, cascade="all, delete"
    )


class Message(Base):
    __tablename__ = "messages"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    seq: Mapped[int] = mapped_column(server_default=FetchedValue())
    conversation_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("conversations.id"))
    role: Mapped[str]
    content: Mapped[str]
    payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB)


class Document(Base):
    __tablename__ = "documents"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    title: Mapped[str]
    source: Mapped[str]
    content_hash: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(server_default=FetchedValue())
    chunks: Mapped[list["DocumentChunk"]] = relationship(
        passive_deletes=True, cascade="all, delete"
    )


class DocumentChunk(Base):
    __tablename__ = "document_chunks"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id"))
    position: Mapped[int]
    section: Mapped[str]
    content: Mapped[str]
    embedding: Mapped[Any] = mapped_column(Vector(384))
    embedding_model: Mapped[str]


class Feedback(Base):
    __tablename__ = "feedback"
    message_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("messages.id"), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    useful: Mapped[bool]
    comment: Mapped[str | None]


class AiLog(Base):
    __tablename__ = "ai_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    category: Mapped[str]
    status: Mapped[str]
    generator: Mapped[str]
    top_similarity: Mapped[float | None]
    retrieval_ms: Mapped[int]
    generation_ms: Mapped[int]
    total_ms: Mapped[int]
    tokens_input: Mapped[int]
    tokens_output: Mapped[int]
    cost: Mapped[float]
    created_at: Mapped[datetime] = mapped_column(server_default=FetchedValue())
