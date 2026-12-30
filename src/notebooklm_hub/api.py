"""API HTTP do hub: saúde, catálogo e perguntas."""

from __future__ import annotations

import asyncio
import logging
import os
import tempfile
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse
from notebooklm.auth import MasterTokenError, master_token_remint
from notebooklm.exceptions import AuthError
from pydantic import BaseModel, Field

from . import __version__, db
from .config import MASTER_PATH, STORAGE_PATH, prepare_environment, registry_path
from .engine import open_engine
from .ingest import (
    aplicar,
    carregar_manifesto,
    coletar,
    manifesto_path,
    planejar,
    salvar_manifesto,
    teto_padrao,
)
from .models import NotebookEntry
from .registry import Registry, RegistryError
from .router import HubRouter

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

TAMANHO_MAXIMO_INGESTAO = 60 * 1024 * 1024
MAX_ARQUIVOS_INGESTAO = 25

# O Google troca parte dos cookies a cada 10 min e recusa os antigos em horas.
INTERVALO_RENOVACAO = 600
INTERVALO_SESSAO_CAIDA = 3600  # só um login novo resolve, e ele reinicia o serviço


async def renovar_sessao() -> int:
    """Usa a sessão uma vez, para o motor renová-la, e guarda o resultado.

    Devolve quantos segundos esperar até a próxima vez.
    """
    log = logging.getLogger(__name__)
    try:
        async with open_engine() as engine:
            await engine.list_notebooks()
        await asyncio.to_thread(db.sincronizar_se_mudou)
    except AuthError:
        log.warning("renovacao: sessao do Google invalida, precisa de login novo")
        return INTERVALO_SESSAO_CAIDA
    except Exception as exc:  # noqa: BLE001 - a renovação nunca derruba o hub
        log.warning("renovacao falhou: %s", type(exc).__name__)
        return INTERVALO_RENOVACAO
    log.info("renovacao: sessao em uso e guardada")
    return INTERVALO_RENOVACAO


async def _manter_sessao() -> None:
    """Renova ao acordar e, onde o serviço fica ligado, de tempos em tempos.

    ``HUB_DORME=1``: a hospedagem (Railway) só deixa dormir quem não gera tráfego
    de saída, e a renovação periódica o manteria acordado, gastando a cota grátis.
    """
    while True:
        espera = await renovar_sessao()
        if os.environ.get("HUB_DORME", "").strip() == "1":
            return
        await asyncio.sleep(espera)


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
    # Só na nuvem: no PC a credencial é do próprio dono e o CLI já a renova.
    tarefa = (
        asyncio.create_task(_manter_sessao()) if os.environ.get("NOTEBOOKLM_AUTH_B64") else None
    )
    yield
    if tarefa:
        tarefa.cancel()


app = FastAPI(title="NotebookLM Hub", version=__version__, lifespan=_lifespan)


@app.exception_handler(AuthError)
async def _sessao_invalida(_: Request, exc: AuthError) -> JSONResponse:
    """Sessão do Google caiu: 503 (e não 500) para o vigia e as rotinas verem."""
    return JSONResponse(
        status_code=503,
        content={"status": "invalida", "erro": str(exc)[:300]},
    )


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


def _alvos(destino: str | None, notebook: str | None) -> tuple[NotebookEntry, ...]:
    """Alvos de um comando: um destino (todos os notebooks) ou um notebook."""
    if bool(destino) == bool(notebook):
        raise HTTPException(status_code=422, detail="use exatamente um: destino ou notebook")

    if destino:
        registry = _registry()
        alvos = registry.for_destination(destino, limite=len(registry.notebooks) or 1)
        if not alvos:
            raise HTTPException(
                status_code=404, detail=f"nenhum notebook mapeado para '{destino}'"
            )
        return alvos

    assert notebook is not None
    return (
        NotebookEntry(
            id=notebook,
            titulo=notebook,
            destinos=("avulso",),
            papel="desconhecido",
        ),
    )


def _manifesto() -> dict[str, object]:
    """Manifesto da ingestão: no banco quando há banco, senão local."""
    if db.ativo():
        return db.carregar_json("ingest_manifest")
    return carregar_manifesto()


def _persistir_manifesto(dados: dict[str, object]) -> None:
    if db.ativo():
        db.salvar_json("ingest_manifest", dados)
    else:
        salvar_manifesto(manifesto_path(), dados)


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def interface() -> str:
    """Serve a interface web (mesma origem da API)."""
    return (Path(__file__).parent / "static" / "index.html").read_text(encoding="utf-8")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "versao": __version__}


@app.get("/notebooks")
async def notebooks(
    destino: str | None = None,
    online: bool = False,
    x_hub_token: str | None = Header(default=None),
) -> dict[str, object]:
    _check_token(x_hub_token)
    registry = _registry()
    entradas = (
        registry.for_destination(destino, limite=len(registry.notebooks) or 1)
        if destino
        else registry.notebooks
    )

    visiveis: list[dict[str, str]] | None = None
    if online:
        prepare_environment()
        async with open_engine() as engine:
            visiveis = [
                {"id": item.id, "titulo": item.titulo}
                for item in await engine.list_notebooks()
            ]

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
        "visiveis": visiveis,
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


@app.post("/auth/recriar")
async def auth_recriar(
    x_hub_token: str | None = Header(default=None),
) -> JSONResponse:
    """Cria uma sessão nova com o login de reserva (``master_token.json``).

    O motor já faz isso sozinho quando a sessão vence; aqui é para provar que a
    reserva funciona. Se o Google recusar, a sessão que estava em uso volta.
    """
    _check_token(x_hub_token)
    prepare_environment()
    if not MASTER_PATH.exists():
        raise HTTPException(status_code=409, detail="login de reserva não configurado")
    anterior = STORAGE_PATH.read_text(encoding="utf-8") if STORAGE_PATH.exists() else None
    try:
        await master_token_remint(STORAGE_PATH)
        async with open_engine() as engine:
            infos = await engine.list_notebooks()
    except Exception as exc:  # noqa: BLE001 - qualquer falha devolve a sessão anterior
        if anterior is not None:
            STORAGE_PATH.write_text(anterior, encoding="utf-8")
        detalhe = str(exc) if isinstance(exc, MasterTokenError | AuthError) else type(exc).__name__
        return JSONResponse(
            status_code=503, content={"status": "recusada", "erro": detalhe[:300]}
        )
    return JSONResponse(status_code=200, content={"status": "ok", "notebooks": len(infos)})


@app.get("/sources")
async def sources(
    destino: str | None = None,
    notebook: str | None = None,
    x_hub_token: str | None = Header(default=None),
) -> dict[str, object]:
    """Lista as fontes de cada notebook do destino, com vagas até o teto."""
    _check_token(x_hub_token)
    alvos = _alvos(destino, notebook)
    prepare_environment()
    async with open_engine() as engine:
        dados = {alvo.id: await engine.list_sources(alvo.id) for alvo in alvos}

    teto = teto_padrao()
    return {
        "teto": teto,
        "notebooks": [
            {
                "id": alvo.id,
                "titulo": alvo.titulo,
                "total": len(dados[alvo.id]),
                "vagas": max(0, teto - len(dados[alvo.id])),
                "fontes": [
                    {
                        "id": fonte.id,
                        "titulo": fonte.titulo,
                        "tipo": fonte.tipo,
                        "status": fonte.status,
                    }
                    for fonte in dados[alvo.id]
                ],
            }
            for alvo in alvos
        ],
    }


@app.post("/ingest")
async def ingest(
    arquivos: list[UploadFile] = File(...),  # noqa: B008 - padrão do FastAPI
    destino: str | None = Form(default=None),
    notebook: str | None = Form(default=None),
    substituir: bool = Form(default=False),
    simular: bool = Form(default=False),
    teto: int = Form(default=0),
    x_hub_token: str | None = Header(default=None),
) -> JSONResponse:
    """Envia documentos para o notebook do destino, sem duplicar.

    ``simular=true`` devolve o plano sem enviar. Com ``esperar=false`` o
    processamento continua no Google depois da resposta — necessário porque o
    proxy do Render corta requisições longas.
    """
    _check_token(x_hub_token)
    alvos = _alvos(destino, notebook)
    if not arquivos:
        raise HTTPException(status_code=422, detail="envie ao menos um arquivo")
    if len(arquivos) > MAX_ARQUIVOS_INGESTAO:
        raise HTTPException(
            status_code=413, detail=f"máximo de {MAX_ARQUIVOS_INGESTAO} arquivos por envio"
        )

    limite = teto or teto_padrao()
    prepare_environment()

    with tempfile.TemporaryDirectory(prefix="hub-ingest-") as pasta:
        total = 0
        for posicao, upload in enumerate(arquivos):
            nome = Path(upload.filename or "").name
            if not nome:
                continue
            conteudo = await upload.read()
            total += len(conteudo)
            if total > TAMANHO_MAXIMO_INGESTAO:
                raise HTTPException(
                    status_code=413, detail="lote acima do limite de 60 MB"
                )
            subpasta = Path(pasta) / str(posicao)
            subpasta.mkdir()
            (subpasta / nome).write_bytes(conteudo)

        locais, ignorados = coletar([Path(pasta)])
        if not locais:
            return JSONResponse(
                status_code=422,
                content={
                    "detalhe": "nenhum arquivo com extensão suportada",
                    "ignorados": [{"arquivo": str(c), "motivo": m} for c, m in ignorados],
                },
            )

        manifesto = _manifesto()
        async with open_engine() as engine:
            fontes = {alvo.id: await engine.list_sources(alvo.id) for alvo in alvos}
            plano = planejar(
                locais, alvos, fontes, manifesto, teto=limite, substituir=substituir
            )
            resultados = (
                []
                if simular
                else await aplicar(
                    plano,
                    engine,
                    manifesto,
                    _persistir_manifesto,
                    esperar=False,
                )
            )

    conflitos = sum(1 for acao in plano.acoes if acao.tipo == "conflito")
    falhas = sum(1 for resultado in resultados if not resultado.ok)
    status = 409 if conflitos else 502 if falhas else 200
    return JSONResponse(
        status_code=status,
        content={
            "simulado": simular,
            "teto": plano.teto,
            "acoes": [
                {
                    "arquivo": acao.arquivo.titulo,
                    "notebook": acao.notebook.id,
                    "tipo": acao.tipo,
                    "motivo": acao.motivo,
                    "fonte_id": acao.fonte_id,
                }
                for acao in plano.acoes
            ],
            "resultados": [
                {
                    "arquivo": resultado.acao.arquivo.titulo,
                    "ok": resultado.ok,
                    "fonte_id": resultado.fonte_id,
                    "erro": resultado.erro,
                }
                for resultado in resultados
            ],
            "ignorados": [{"arquivo": str(c), "motivo": m} for c, m in ignorados],
        },
    )


@app.delete("/sources/{notebook_id}/{source_id}")
async def delete_source(
    notebook_id: str,
    source_id: str,
    x_hub_token: str | None = Header(default=None),
) -> dict[str, str]:
    """Remove uma fonte (limpeza de envio errado). Ação destrutiva, exige token."""
    _check_token(x_hub_token)
    prepare_environment()
    async with open_engine() as engine:
        await engine.delete_source(notebook_id, source_id)
    return {"removido": source_id}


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
