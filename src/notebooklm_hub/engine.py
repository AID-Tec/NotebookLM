"""Motor real: adapta o ``notebooklm-py`` ao contrato do hub."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from notebooklm import NotebookLMClient

from .models import Citation, EngineAnswer, NotebookInfo, SourceInfo


class NotebookLMEngine:
    def __init__(self, client: NotebookLMClient) -> None:
        self._client = client

    @staticmethod
    def _rotulo(valor: object) -> str:
        """Enum vira o valor legível (``SourceType.PDF`` -> ``pdf``)."""
        if valor is None:
            return ""
        return str(getattr(valor, "value", valor))

    async def list_notebooks(self) -> list[NotebookInfo]:
        itens = await self._client.notebooks.list()
        return [
            NotebookInfo(
                id=item.id,
                titulo=item.title,
                papel=str(getattr(item, "role", "") or "desconhecido"),
            )
            for item in itens
        ]

    async def list_sources(self, notebook_id: str) -> list[SourceInfo]:
        itens = await self._client.sources.list(notebook_id)
        return [
            SourceInfo(
                id=item.id,
                titulo=item.title or "",
                tipo=self._rotulo(getattr(item, "kind", None)) or "desconhecido",
                status=str(getattr(getattr(item, "status", None), "name", "") or ""),
            )
            for item in itens
        ]

    async def upload_file(
        self,
        notebook_id: str,
        caminho: Path,
        titulo: str | None = None,
        timeout: float = 300.0,
        esperar: bool = True,
    ) -> SourceInfo:
        fonte = await self._client.sources.add_file(
            notebook_id,
            caminho,
            title=titulo,
            wait=esperar,
            wait_timeout=timeout,
        )
        return SourceInfo(
            id=fonte.id,
            titulo=fonte.title or titulo or "",
            tipo=self._rotulo(getattr(fonte, "kind", None)) or "desconhecido",
            status=str(getattr(getattr(fonte, "status", None), "name", "") or ""),
        )

    async def delete_source(self, notebook_id: str, source_id: str) -> None:
        await self._client.sources.delete(notebook_id, source_id)

    async def ask(self, notebook_id: str, pergunta: str) -> EngineAnswer:
        resultado = await self._client.chat.ask(notebook_id, pergunta)
        citacoes = tuple(
            Citation(
                numero=ref.citation_number,
                fonte=ref.source_id,
                trecho=" ".join((ref.cited_text or "").split())[:240],
            )
            for ref in resultado.references
        )
        return EngineAnswer(
            resposta=resultado.answer,
            conversa_id=resultado.conversation_id,
            citacoes=citacoes,
        )


@asynccontextmanager
async def open_engine(storage: str | None = None) -> AsyncIterator[NotebookLMEngine]:
    """Abre uma sessão autenticada reaproveitada por todo o fan-out."""
    async with NotebookLMClient.from_storage(storage) as client:
        yield NotebookLMEngine(client)
