"""Prepara o banco, cria o administrador e carrega a base inicial.

Uso: python -m app.setup
"""

import hashlib
from pathlib import Path

from sqlalchemy import select

from app.config import get_settings
from app.db import get_engine, new_session
from app.models import Document, User
from app.rag.ingestion import DuplicateDocument, ingest
from app.security import hash_password

KNOWLEDGE = Path(__file__).parent.parent / "knowledge"


def apply_schema() -> None:
    sql = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
    with get_engine().begin() as connection:
        connection.exec_driver_sql(sql)


def main() -> None:
    settings = get_settings()
    apply_schema()
    with new_session() as db:
        email = settings.admin_email.lower()
        if not db.scalar(select(User.id).where(User.email == email)):
            db.add(
                User(
                    name="Administrador",
                    email=email,
                    password_hash=hash_password(settings.admin_password),
                    role="admin",
                )
            )
            db.commit()
            print(f"Administrador criado: {email}")
        for path in sorted(KNOWLEDGE.glob("*.md")):
            data = path.read_bytes()
            # Arquivo editado: a versão nova substitui a antiga.
            for old in db.scalars(select(Document).where(Document.source == path.name)):
                if old.content_hash != hashlib.sha256(data).hexdigest():
                    db.delete(old)
            try:
                document = ingest(db, path.name, data)
                print(f"Carregado: {path.name} ({len(document.chunks)} fragmentos)")
            except DuplicateDocument:
                print(f"Já na base: {path.name}")


if __name__ == "__main__":
    main()
