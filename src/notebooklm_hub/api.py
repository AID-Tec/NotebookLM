"""API HTTP do hub: saúde, catálogo e perguntas."""

from __future__ import annotations

import asyncio
import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from . import __version__, db
from .config import STORAGE_PATH, prepare_environment, registry_path
from .engine import open_engine
from .models import NotebookEntry
from .registry import Registry, RegistryError
from .router import HubRouter

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def _lifespan(_: FastAPI) -> AsyncIterator[None]:
    prepare_environment()
    await asyncio.to_thread(db.restaurar_no_boot)
    logging.getLogger(__name__).info(
        "hub iniciado: home=%s storage=%s banco=%s",
        os.environ.get("NOTEBOOKLM_HOME", "?"),
        STORAGE_PATH.exists(),
        db.ativo(),
    )
    yield


app = FastAPI(title="NotebookLM Hub", version=__version__, lifespan=_lifespan)


@app.middleware("http")
async def _persistir_cookies(request, call_next):
    """Depois de cada uso, guarda no banco os cookies que o Google rotacionou."""
    resposta = await call_next(request)
    if db.ativo():
        try:
            await asyncio.to_thread(db.sincronizar_se_mudou)
        except Exception as exc:  # noqa: BLE001 - persistir não pode quebrar a resposta
            logging.getLogger(__name__).warning("persistencia falhou: %s", exc)
    return resposta


class AskBody(BaseModel):
    pergunta: str = Field(min_length=1)
    destino: str | None = None
    notebook: str | None = None
    limite: int = Field(default=3, ge=1, le=5)


def _registry() -> Registry:
    try:
        return Registry.load(registry_path())
    except RegistryError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


def _check_token(token: str | None) -> None:
    esperado = os.environ.get("HUB_API_TOKEN", "").strip()
    if not esperado:
        raise HTTPException(status_code=503, detail="HUB_API_TOKEN não configurado")
    if token != esperado:
        raise HTTPException(status_code=401, detail="token inválido")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "versao": __version__}


@app.get("/notebooks")
def notebooks(
    destino: str | None = None,
    x_hub_token: str | None = Header(default=None),
) -> dict[str, object]:
    _check_token(x_hub_token)
    registry = _registry()
    entradas = (
        registry.for_destination(destino, limite=len(registry.notebooks) or 1)
        if destino
        else registry.notebooks
    )
    return {
        "destino": destino,
        "notebooks": [
            {
                "id": n.id,
                "titulo": n.titulo,
                "papel": n.papel,
                "destinos": list(n.destinos),
                "tags": list(n.tags),
            }
            for n in entradas
        ],
    }


@app.get("/auth/check")
async def auth_check(
    x_hub_token: str | None = Header(default=None),
) -> JSONResponse:
    """Diz se a sessão do NotebookLM ainda vale, sem gastar cota de resposta.

    Serve para o vigia agendado: se o Google revogar a sessão, isto devolve 503
    e o job falha, avisando o dono para refazer o login.
    """
    _check_token(x_hub_token)
    prepare_environment()
    try:
        async with open_engine() as engine:
            infos = await engine.list_notebooks()
    except Exception as exc:  # noqa: BLE001 - qualquer falha de auth vira 503
        return JSONResponse(
            status_code=503,
            content={"status": "invalida", "erro": str(exc)[:300]},
        )
    return JSONResponse(status_code=200, content={"status": "ok", "notebooks": len(infos)})


@app.post("/ask")
async def ask(
    body: AskBody,
    x_hub_token: str | None = Header(default=None),
) -> JSONResponse:
    _check_token(x_hub_token)
    if bool(body.destino) == bool(body.notebook):
        raise HTTPException(status_code=422, detail="use exatamente um: destino ou notebook")

    if body.destino:
        registry = _registry()
        alvos = registry.for_destination(body.destino, limite=body.limite)
        if not alvos:
            raise HTTPException(
                status_code=404,
                detail=f"nenhum notebook mapeado para '{body.destino}'",
            )
    else:
        assert body.notebook is not None
        alvos = (
            NotebookEntry(
                id=body.notebook,
                titulo=body.notebook,
                destinos=("avulso",),
                papel="desconhecido",
            ),
        )

    prepare_environment()
    async with open_engine() as engine:
        resposta = await HubRouter(engine).ask(body.pergunta, alvos, destino=body.destino)

    status = 200 if resposta.sucessos else 502
    return JSONResponse(status_code=status, content=resposta.to_dict())
