"""Leitura e validação do registro de notebooks (``notebooks.yaml``)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from .models import NotebookEntry


class RegistryError(ValueError):
    """Registro ausente, malformado ou inconsistente."""


@dataclass(frozen=True)
class Registry:
    notebooks: tuple[NotebookEntry, ...]

    @classmethod
    def load(cls, path: Path) -> Registry:
        if not path.is_file():
            raise RegistryError(f"Registro não encontrado: {path}")
        try:
            raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            raise RegistryError(f"YAML inválido em {path}: {exc}") from exc
        return cls.from_mapping(raw, origem=str(path))

    @classmethod
    def from_mapping(cls, raw: object, origem: str = "registro") -> Registry:
        if not isinstance(raw, dict):
            raise RegistryError(f"{origem}: o topo precisa ser um mapa com a chave 'notebooks'")
        itens = raw.get("notebooks")
        if not isinstance(itens, list) or not itens:
            raise RegistryError(f"{origem}: 'notebooks' precisa ser uma lista com ao menos um item")

        entradas: list[NotebookEntry] = []
        vistos: set[str] = set()
        for posicao, item in enumerate(itens, start=1):
            if not isinstance(item, dict):
                raise RegistryError(f"{origem}: item {posicao} precisa ser um mapa")

            notebook_id = str(item.get("id") or "").strip()
            titulo = str(item.get("titulo") or "").strip()
            destinos = item.get("destinos")

            if not notebook_id:
                raise RegistryError(f"{origem}: item {posicao} sem 'id'")
            if notebook_id in vistos:
                raise RegistryError(f"{origem}: 'id' repetido: {notebook_id}")
            if not titulo:
                raise RegistryError(f"{origem}: notebook {notebook_id} sem 'titulo'")
            if not isinstance(destinos, list) or not destinos:
                raise RegistryError(f"{origem}: notebook {notebook_id} sem 'destinos'")

            limpos = tuple(str(d).strip() for d in destinos if str(d).strip())
            if not limpos:
                raise RegistryError(f"{origem}: notebook {notebook_id} com 'destinos' vazio")

            tags = item.get("tags") or []
            if not isinstance(tags, list):
                raise RegistryError(f"{origem}: 'tags' de {notebook_id} precisa ser lista")

            vistos.add(notebook_id)
            entradas.append(
                NotebookEntry(
                    id=notebook_id,
                    titulo=titulo,
                    destinos=limpos,
                    papel=str(item.get("papel") or "viewer"),
                    tags=tuple(str(t).strip() for t in tags if str(t).strip()),
                )
            )
        return cls(notebooks=tuple(entradas))

    def destinos(self) -> tuple[str, ...]:
        return tuple(sorted({d for n in self.notebooks for d in n.destinos}))

    def for_destination(self, destino: str, limite: int = 3) -> tuple[NotebookEntry, ...]:
        """Notebooks mapeados para o destino, na ordem do registro, até ``limite``."""
        if limite < 1:
            raise ValueError("limite precisa ser >= 1")
        alvo = destino.strip()
        return tuple(n for n in self.notebooks if alvo in n.destinos)[:limite]

    def by_id(self, notebook_id: str) -> NotebookEntry | None:
        alvo = notebook_id.strip()
        return next((n for n in self.notebooks if n.id == alvo), None)
