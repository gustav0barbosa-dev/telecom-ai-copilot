import os
import uuid

import pytest

_url = os.environ.get("TEST_DATABASE_URL", "")
if not _url.rsplit("/", 1)[-1].endswith("_test"):
    pytest.exit("Defina TEST_DATABASE_URL com um banco terminado em _test (ele é apagado).", 1)

# Definido antes de importar o app: os testes não dependem do .env nem de rede.
os.environ.update(
    DATABASE_URL=_url,
    JWT_SECRET=uuid.uuid4().hex,
    ADMIN_EMAIL="admin@teste.local",
    ADMIN_PASSWORD=uuid.uuid4().hex,
    EMBEDDING_PROVIDER="hash",
    MIN_SIMILARITY="0.2",
    LLM_PROVIDER="none",
    MAX_MESSAGES_PER_MINUTE="1000",
)

from fastapi.testclient import TestClient  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.db import get_engine, new_session  # noqa: E402
from app.main import app  # noqa: E402
from app.setup import main as setup  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def database():
    with get_engine().begin() as connection:
        connection.exec_driver_sql("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
    setup()


@pytest.fixture
def db():
    with new_session() as session:
        yield session


@pytest.fixture
def anonymous():
    return TestClient(app)


def login(email: str, password: str) -> TestClient:
    client = TestClient(app)
    response = client.post("/api/auth/login", data={"username": email, "password": password})
    assert response.status_code == 200, response.text
    client.headers["Authorization"] = f"Bearer {response.json()['access_token']}"
    return client


@pytest.fixture
def admin():
    return login("admin@teste.local", get_settings().admin_password)


@pytest.fixture
def new_agent(admin):
    """Cria um atendente novo a cada chamada e devolve o cliente já autenticado."""

    def create():
        email, password = f"{uuid.uuid4().hex}@teste.local", uuid.uuid4().hex
        data = {"name": "Atendente", "email": email, "password": password}
        assert admin.post("/api/users", json=data).status_code == 201
        return login(email, password)

    return create


@pytest.fixture
def agent(new_agent):
    return new_agent()


@pytest.fixture
def settings(monkeypatch):
    """Permite alterar configurações só durante o teste."""

    def change(**values):
        for key, value in values.items():
            monkeypatch.setattr(get_settings(), key, value)

    return change
