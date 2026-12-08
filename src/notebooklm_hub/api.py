"""API HTTP do hub: saúde, catálogo e perguntas."""

from __future__ import annotations

import logging
import os

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from . import __version__
from .config import STORAGE_PATH, prepare_environment, registry_path
from .engine import open_engine
from .models import NotebookEntry
from .registry import Registry, RegistryError
from .router import HubRouter

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

app = FastAPI(title="NotebookLM Hub", version=__version__)


@app.on_event("startup")
def _startup() -> None:
    prepare_environment()
    logging.getLogger(__name__).info(
        "hub iniciado: home=%s storage=%s",
        os.environ.get("NOTEBOOKLM_HOME", "?"),
        STORAGE_PATH.exists(),
    )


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
