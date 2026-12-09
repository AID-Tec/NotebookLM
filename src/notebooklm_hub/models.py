"""Modelos de domínio do hub, sem dependência do motor ou da rede."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class NotebookEntry:
    """Um notebook registrado no hub.

    ``destinos`` é o mapa M:N: o mesmo notebook pode atender a mais de um
    destino, e um destino pode reunir vários notebooks.
    """

    id: str
    titulo: str
    destinos: tuple[str, ...]
    papel: str = "viewer"
    tags: tuple[str, ...] = ()


@dataclass(frozen=True)
class NotebookInfo:
    """Notebook como a conta o enxerga (descoberta online)."""

    id: str
    titulo: str
    papel: str = "desconhecido"


@dataclass(frozen=True)
class SourceInfo:
    """Uma fonte já presente no notebook (visão resumida)."""

    id: str
    titulo: str
    tipo: str = "desconhecido"
    status: str = ""


@dataclass(frozen=True)
class Citation:
    """Uma citação devolvida pelo NotebookLM."""

    numero: int
    fonte: str
    trecho: str = ""


@dataclass(frozen=True)
class EngineAnswer:
    """Resposta crua do motor para um único notebook."""

    resposta: str
    conversa_id: str
    citacoes: tuple[Citation, ...] = ()


@dataclass(frozen=True)
class NotebookAnswer:
    """Resposta de um notebook já associada ao registro do hub."""

    notebook: NotebookEntry
    resposta: str
    conversa_id: str
    citacoes: tuple[Citation, ...] = ()
    erro: str | None = None


TRECHO_MAXIMO_CITACAO = 200


def _texto_resposta(respostas: tuple[NotebookAnswer, ...]) -> str:
    """Resposta em texto único; com mais de um notebook, identifica o autor."""
    if not respostas:
        return ""
    if len(respostas) == 1:
        return respostas[0].resposta
    partes = [f"{r.notebook.titulo}\n\n{r.resposta}" for r in respostas]
    return "\n\n---\n\n".join(partes)


def _texto_citacoes(respostas: tuple[NotebookAnswer, ...]) -> str:
    """Citações em linhas de texto, para clientes que não leem array (AppSheet)."""
    linhas: list[str] = []
    for resposta in respostas:
        for citacao in resposta.citacoes:
            trecho = " ".join(citacao.trecho.split())
            if len(trecho) > TRECHO_MAXIMO_CITACAO:
                trecho = trecho[:TRECHO_MAXIMO_CITACAO].rstrip() + "…"
            linha = f"{citacao.numero}) {citacao.fonte}"
            linhas.append(f"{linha} — {trecho}" if trecho else linha)
    return "\n".join(linhas)


@dataclass(frozen=True)
class HubAnswer:
    """Resultado de uma pergunta roteada para um destino."""

    pergunta: str
    destino: str | None
    respostas: tuple[NotebookAnswer, ...] = field(default_factory=tuple)

    @property
    def falhas(self) -> tuple[NotebookAnswer, ...]:
        return tuple(r for r in self.respostas if r.erro)

    @property
    def sucessos(self) -> tuple[NotebookAnswer, ...]:
        return tuple(r for r in self.respostas if not r.erro)

    def to_dict(self) -> dict[str, object]:
        return {
            "pergunta": self.pergunta,
            "destino": self.destino,
            "respostas": [
                {
                    "notebook_id": r.notebook.id,
                    "titulo": r.notebook.titulo,
                    "papel": r.notebook.papel,
                    "resposta": r.resposta,
                    "conversa_id": r.conversa_id,
                    "citacoes": [
                        {"numero": c.numero, "fonte": c.fonte, "trecho": c.trecho}
                        for c in r.citacoes
                    ],
                    "erro": r.erro,
                }
                for r in self.respostas
            ],
            # Campos planos para integrações que não navegam array (AppSheet).
            "ok": bool(self.sucessos),
            "resposta": _texto_resposta(self.sucessos),
            "citacoes": _texto_citacoes(self.sucessos),
            "erro": "; ".join(f"{r.notebook.titulo}: {r.erro}" for r in self.falhas),
        }
