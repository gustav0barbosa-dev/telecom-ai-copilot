import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api import admin, auth, chat
from app.db import get_engine

logger = logging.getLogger("copilot")

app = FastAPI(
    title="Telecom AI Copilot",
    version="0.1.0",
    description="Apoio ao diagnóstico em suporte de telecomunicações, com respostas citadas.",
)
for module in (auth, chat, admin):
    app.include_router(module.router, prefix="/api")


@app.get("/api/health", tags=["Operação"])
def health() -> dict[str, str]:
    with get_engine().connect() as connection:
        connection.execute(text("SELECT 1"))
    return {"status": "ok"}


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Erro em %s %s", request.method, request.url.path, exc_info=exc)
    return JSONResponse({"detail": "Erro interno. Tente novamente."}, status_code=500)
