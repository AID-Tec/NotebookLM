"""Ingestão de documentos respeitando o teto de fontes de cada notebook.

O NotebookLM não tem chave de deduplicação do lado do servidor: reenviar o
mesmo arquivo cria uma fonte nova. Aqui o controle fica no cliente:

- o título normalizado é comparado com as fontes já existentes no notebook;
- um manifesto local (``dados/ingest_manifest.json``) guarda o SHA-256 de cada
  arquivo enviado e o id da fonte, para reconhecer o mesmo conteúdo mesmo com
  nome diferente e para detectar arquivo alterado;
- o teto (50 no plano gratuito) é conferido antes de enviar, e os arquivos que
  não cabem em um notebook são direcionados ao próximo do destino.
"""

from __future__ import annotations

import hashlib
import json
import os
import unicodedata
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal, Protocol

from .models import NotebookEntry, SourceInfo

TETO_PADRAO = 50

EXTENSOES_SUPORTADAS = frozenset(
    {".csv", ".docx", ".epub", ".md", ".markdown", ".pdf", ".pptx", ".txt"}
)

AcaoTipo = Literal["enviar", "existente", "substituir", "conflito", "limite"]

MANIFEST_VERSION = 1


@dataclass(frozen=True)
class Arquivo:
    """Um arquivo local pronto para envio."""

    caminho: Path
    titulo: str
    sha256: str
    tamanho: int


@dataclass(frozen=True)
class AcaoIngestao:
    """O que o plano decidiu para um arquivo em um notebook."""

    arquivo: Arquivo
    notebook: NotebookEntry
    tipo: AcaoTipo
    motivo: str = ""
    fonte_id: str | None = None


@dataclass(frozen=True)
class PlanoIngestao:
    acoes: tuple[AcaoIngestao, ...]
    ignorados: tuple[tuple[Path, str], ...] = ()
    teto: int = TETO_PADRAO

    @property
    def envios(self) -> tuple[AcaoIngestao, ...]:
        return tuple(a for a in self.acoes if a.tipo in ("enviar", "substituir"))

    def resumo(self) -> dict[str, int]:
        contagem: dict[str, int] = {}
        for acao in self.acoes:
            contagem[acao.tipo] = contagem.get(acao.tipo, 0) + 1
        return contagem


class EngineIngestao(Protocol):
    """O que a ingestão precisa do motor (permite testar sem rede)."""

    async def list_sources(self, notebook_id: str) -> list[SourceInfo]: ...

    async def upload_file(
        self,
        notebook_id: str,
        caminho: Path,
        titulo: str | None = None,
        timeout: float = 300.0,
        esperar: bool = True,
    ) -> SourceInfo: ...

    async def delete_source(self, notebook_id: str, source_id: str) -> None: ...


def teto_padrao() -> int:
    """Teto efetivo: ``HUB_SOURCE_LIMIT`` vence o piso de 50 do plano gratuito."""
    bruto = os.environ.get("HUB_SOURCE_LIMIT", "").strip()
    if bruto.isdigit() and int(bruto) > 0:
        return int(bruto)
    return TETO_PADRAO


def manifesto_path() -> Path:
    from .config import DADOS

    override = os.environ.get("HUB_INGEST_MANIFEST", "").strip()
    return Path(override).expanduser() if override else DADOS / "ingest_manifest.json"


def chave_titulo(texto: str) -> str:
    """Normaliza título/nome de arquivo para comparação.

    Remove a extensão conhecida, acentos, maiúsculas e pontuação, de modo que
    "Reforma Tributária.pdf" e "reforma tributaria" caiam na mesma chave.
    """
    base = Path(texto.strip()).name
    sufixo = Path(base).suffix.lower()
    if sufixo in EXTENSOES_SUPORTADAS:
        base = base[: -len(sufixo)]
    decomposto = unicodedata.normalize("NFKD", base)
    sem_acento = "".join(c for c in decomposto if not unicodedata.combining(c))
    limpo = "".join(c if c.isalnum() else " " for c in sem_acento.casefold())
    return " ".join(limpo.split())


def _sha256(caminho: Path) -> str:
    digest = hashlib.sha256()
    with caminho.open("rb") as handle:
        for bloco in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(bloco)
    return digest.hexdigest()


def coletar(caminhos: Iterable[Path]) -> tuple[list[Arquivo], list[tuple[Path, str]]]:
    """Expande diretórios e separa o que pode ser enviado do que é ignorado.

    Arquivos com o mesmo SHA-256 são enviados uma vez só; o repetido entra em
    ``ignorados`` com o motivo, para o relatório ficar explícito.
    """
    arquivos: list[Arquivo] = []
    ignorados: list[tuple[Path, str]] = []
    vistos: dict[str, Path] = {}

    for entrada in caminhos:
        caminho = entrada.expanduser()
        if caminho.is_dir():
            candidatos = sorted(p for p in caminho.rglob("*") if p.is_file())
        else:
            candidatos = [caminho]

        for arquivo in candidatos:
            if not arquivo.is_file():
                ignorados.append((arquivo, "não existe"))
                continue
            if arquivo.suffix.lower() not in EXTENSOES_SUPORTADAS:
                ignorados.append((arquivo, f"extensão não suportada ({arquivo.suffix or 'sem'})"))
                continue
            digest = _sha256(arquivo)
            if digest in vistos:
                ignorados.append((arquivo, f"conteúdo idêntico a {vistos[digest].name}"))
                continue
            vistos[digest] = arquivo
            arquivos.append(
                Arquivo(
                    caminho=arquivo.resolve(),
                    titulo=arquivo.name,
                    sha256=digest,
                    tamanho=arquivo.stat().st_size,
                )
            )
    return arquivos, ignorados


def planejar(
    arquivos: Sequence[Arquivo],
    alvos: Sequence[NotebookEntry],
    fontes: Mapping[str, Sequence[SourceInfo]],
    manifesto: Mapping[str, object],
    *,
    teto: int = TETO_PADRAO,
    substituir: bool = False,
) -> PlanoIngestao:
    """Distribui os arquivos entre os notebooks do destino, sem duplicar.

    A ordem de ``alvos`` é a prioridade: enche o primeiro até o teto, depois o
    seguinte. Um arquivo que já existe em qualquer alvo do destino é pulado,
    porque a resposta do destino faz fan-out por todos eles.
    """
    if teto < 1:
        raise ValueError("teto precisa ser >= 1")
    if not alvos:
        raise ValueError("nenhum notebook de destino")

    por_titulo: dict[str, dict[str, SourceInfo]] = {}
    ids: dict[str, set[str]] = {}
    for notebook in alvos:
        lista = fontes.get(notebook.id, ())
        por_titulo[notebook.id] = {chave_titulo(s.titulo): s for s in lista if s.titulo}
        ids[notebook.id] = {s.id for s in lista}

    vagas = {n.id: max(0, teto - len(fontes.get(n.id, ()))) for n in alvos}
    hash_por_fonte = _hash_por_fonte(manifesto)
    acoes: list[AcaoIngestao] = []

    for arquivo in arquivos:
        chave = chave_titulo(arquivo.titulo)

        existente: tuple[NotebookEntry, SourceInfo] | None = None
        for notebook in alvos:
            fonte = por_titulo[notebook.id].get(chave)
            if fonte is not None:
                existente = (notebook, fonte)
                break
            fonte_id = _fonte_registrada(manifesto, arquivo.sha256, notebook.id)
            if fonte_id and fonte_id in ids[notebook.id]:
                fonte = next(s for s in fontes[notebook.id] if s.id == fonte_id)
                existente = (notebook, fonte)
                break

        if existente is not None:
            notebook, fonte = existente
            sha_conhecido = hash_por_fonte.get((notebook.id, fonte.id))
            if sha_conhecido == arquivo.sha256:
                acoes.append(
                    AcaoIngestao(
                        arquivo, notebook, "existente", "mesmo conteúdo já enviado", fonte.id
                    )
                )
            elif sha_conhecido is None:
                acoes.append(
                    AcaoIngestao(
                        arquivo,
                        notebook,
                        "existente",
                        "já presente no notebook (conteúdo não verificável)",
                        fonte.id,
                    )
                )
            elif substituir:
                acoes.append(
                    AcaoIngestao(
                        arquivo,
                        notebook,
                        "substituir",
                        "conteúdo mudou; a fonte antiga será trocada",
                        fonte.id,
                    )
                )
            else:
                acoes.append(
                    AcaoIngestao(
                        arquivo,
                        notebook,
                        "conflito",
                        "mesmo título com conteúdo diferente; use --substituir",
                        fonte.id,
                    )
                )
            continue

        destino = next((n for n in alvos if vagas[n.id] > 0), None)
        if destino is None:
            acoes.append(
                AcaoIngestao(
                    arquivo,
                    alvos[0],
                    "limite",
                    f"todos os notebooks do destino estão no teto de {teto} fontes",
                )
            )
            continue

        vagas[destino.id] -= 1
        acoes.append(AcaoIngestao(arquivo, destino, "enviar"))

    return PlanoIngestao(acoes=tuple(acoes), teto=teto)


def _fonte_registrada(
    manifesto: Mapping[str, object], sha: str, notebook_id: str
) -> str | None:
    bruto = manifesto.get(sha)
    if not isinstance(bruto, dict):
        return None
    notebooks = bruto.get("notebooks")
    if not isinstance(notebooks, dict):
        return None
    registro = notebooks.get(notebook_id)
    if not isinstance(registro, dict):
        return None
    fonte_id = registro.get("fonte_id")
    return str(fonte_id) if fonte_id else None


def _hash_por_fonte(manifesto: Mapping[str, object]) -> dict[tuple[str, str], str]:
    """Índice reverso ``(notebook_id, fonte_id) -> sha256`` para detectar troca."""
    indice: dict[tuple[str, str], str] = {}
    for sha, bruto in manifesto.items():
        if not isinstance(bruto, dict):
            continue
        notebooks = bruto.get("notebooks")
        if not isinstance(notebooks, dict):
            continue
        for notebook_id, registro in notebooks.items():
            if isinstance(registro, dict) and registro.get("fonte_id"):
                indice[(str(notebook_id), str(registro["fonte_id"]))] = str(sha)
    return indice


@dataclass(frozen=True)
class ResultadoIngestao:
    acao: AcaoIngestao
    ok: bool
    fonte_id: str | None = None
    erro: str = ""


async def aplicar(
    plano: PlanoIngestao,
    engine: EngineIngestao,
    manifesto: dict[str, object],
    persistir: Callable[[dict[str, object]], None],
    *,
    timeout: float = 300.0,
    esperar: bool = True,
) -> list[ResultadoIngestao]:
    """Executa os envios do plano e persiste o manifesto a cada sucesso.

    Falha em um arquivo não interrompe os demais: o relatório final diz o que
    passou e o que precisa de nova tentativa.
    """
    resultados: list[ResultadoIngestao] = []

    for acao in plano.acoes:
        if acao.tipo not in ("enviar", "substituir"):
            continue
        if acao.tipo == "substituir" and acao.fonte_id:
            try:
                await engine.delete_source(acao.notebook.id, acao.fonte_id)
            except Exception as exc:  # noqa: BLE001 - relatar e seguir
                resultados.append(
                    ResultadoIngestao(acao, False, erro=f"falha ao remover fonte antiga: {exc}")
                )
                continue

        try:
            fonte = await engine.upload_file(
                acao.notebook.id,
                acao.arquivo.caminho,
                titulo=acao.arquivo.titulo,
                timeout=timeout,
                esperar=esperar,
            )
        except Exception as exc:  # noqa: BLE001 - relatar e seguir
            resultados.append(ResultadoIngestao(acao, False, erro=str(exc)))
            continue

        _registrar(manifesto, acao.arquivo, acao.notebook.id, fonte.id)
        persistir(manifesto)
        resultados.append(ResultadoIngestao(acao, True, fonte_id=fonte.id))

    return resultados


def _registrar(
    manifesto: dict[str, object], arquivo: Arquivo, notebook_id: str, fonte_id: str
) -> None:
    registro = manifesto.setdefault(
        arquivo.sha256,
        {"nome": arquivo.titulo, "tamanho": arquivo.tamanho, "notebooks": {}},
    )
    assert isinstance(registro, dict)
    notebooks = registro.setdefault("notebooks", {})
    assert isinstance(notebooks, dict)
    notebooks[notebook_id] = {
        "fonte_id": fonte_id,
        "sha256": arquivo.sha256,
        "enviado_em": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


def salvar_manifesto(caminho: Path, manifesto: Mapping[str, object]) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temporario = caminho.with_suffix(".tmp")
    conteudo = {"versao": MANIFEST_VERSION, "arquivos": dict(manifesto)}
    temporario.write_text(json.dumps(conteudo, ensure_ascii=False, indent=2), encoding="utf-8")
    temporario.replace(caminho)


def carregar_manifesto(caminho: Path | None = None) -> dict[str, object]:
    """Lê o manifesto; arquivo ausente ou corrompido vira manifesto vazio."""
    alvo = caminho or manifesto_path()
    if not alvo.is_file():
        return {}
    try:
        dados = json.loads(alvo.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    if not isinstance(dados, dict):
        return {}
    arquivos = dados.get("arquivos")
    return arquivos if isinstance(arquivos, dict) else {}
