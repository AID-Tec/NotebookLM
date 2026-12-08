"""Testes da ingestão: deduplicação, teto e distribuição entre notebooks."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest

from .ingest import (
    Arquivo,
    aplicar,
    carregar_manifesto,
    chave_titulo,
    coletar,
    planejar,
    salvar_manifesto,
)
from .models import NotebookEntry, SourceInfo

NB1 = NotebookEntry(id="nb1", titulo="Notebook 1", destinos=("d",))
NB2 = NotebookEntry(id="nb2", titulo="Notebook 2", destinos=("d",))


def _persistir_em(caminho: Path):
    return lambda manifesto: salvar_manifesto(caminho, manifesto)


def _arquivo(nome: str, sha: str = "abc") -> Arquivo:
    return Arquivo(caminho=Path(nome), titulo=nome, sha256=sha, tamanho=10)


def _manifesto(sha: str, notebook_id: str, fonte_id: str) -> dict[str, object]:
    registro = {"fonte_id": fonte_id, "sha256": sha, "enviado_em": "2026-01-01T00:00:00Z"}
    return {
        sha: {
            "nome": "antigo.pdf",
            "tamanho": 10,
            "notebooks": {notebook_id: registro},
        }
    }


def test_chave_titulo_ignora_extensao_acento_e_caixa() -> None:
    assert chave_titulo("Reforma Tributária.pdf") == chave_titulo("reforma tributaria")
    assert chave_titulo("Guia   do  IBS.MD") == "guia do ibs"
    assert chave_titulo("a_b-c.txt") == "a b c"


def test_coletar_expande_pasta_e_ignora_extensao(tmp_path: Path) -> None:
    (tmp_path / "um.pdf").write_bytes(b"conteudo-1")
    (tmp_path / "dois.txt").write_text("conteudo-2", encoding="utf-8")
    (tmp_path / "tres.exe").write_bytes(b"x")

    arquivos, ignorados = coletar([tmp_path])

    assert [a.titulo for a in arquivos] == ["dois.txt", "um.pdf"]
    assert len(ignorados) == 1
    assert ignorados[0][0].name == "tres.exe"


def test_coletar_nao_repete_mesmo_conteudo(tmp_path: Path) -> None:
    (tmp_path / "original.pdf").write_bytes(b"igual")
    (tmp_path / "copia.pdf").write_bytes(b"igual")

    arquivos, ignorados = coletar([tmp_path])

    assert len(arquivos) == 1
    assert "conteúdo idêntico" in ignorados[0][1]


def test_planejar_envia_arquivo_novo_para_primeiro_alvo() -> None:
    plano = planejar([_arquivo("novo.pdf")], [NB1, NB2], {"nb1": [], "nb2": []}, {})

    assert len(plano.acoes) == 1
    assert plano.acoes[0].tipo == "enviar"
    assert plano.acoes[0].notebook.id == "nb1"


def test_planejar_pula_titulo_existente() -> None:
    fontes = {"nb1": [SourceInfo(id="s1", titulo="Novo.pdf")], "nb2": []}

    plano = planejar([_arquivo("novo.pdf")], [NB1, NB2], fontes, {})

    assert plano.acoes[0].tipo == "existente"
    assert plano.acoes[0].motivo == "já presente no notebook (conteúdo não verificável)"


def test_planejar_reconhece_mesmo_conteudo_com_outro_nome() -> None:
    manifesto = _manifesto("abc", "nb1", "s1")
    fontes = {"nb1": [SourceInfo(id="s1", titulo="nome-antigo.pdf")], "nb2": []}

    plano = planejar([_arquivo("nome-novo.pdf")], [NB1, NB2], fontes, manifesto)

    assert plano.acoes[0].tipo == "existente"
    assert plano.acoes[0].motivo == "mesmo conteúdo já enviado"


def test_planejar_acusa_conflito_quando_conteudo_mudou() -> None:
    manifesto = _manifesto("antigo", "nb1", "s1")
    fontes = {"nb1": [SourceInfo(id="s1", titulo="norma.pdf")], "nb2": []}

    plano = planejar([_arquivo("norma.pdf", sha="novo")], [NB1], fontes, manifesto)

    assert plano.acoes[0].tipo == "conflito"
    assert plano.acoes[0].fonte_id == "s1"


def test_planejar_substitui_quando_pedido() -> None:
    manifesto = _manifesto("antigo", "nb1", "s1")
    fontes = {"nb1": [SourceInfo(id="s1", titulo="norma.pdf")], "nb2": []}

    plano = planejar(
        [_arquivo("norma.pdf", sha="novo")], [NB1], fontes, manifesto, substituir=True
    )

    assert plano.acoes[0].tipo == "substituir"
    assert plano.acoes[0].fonte_id == "s1"


def test_planejar_respeita_teto_e_transborda() -> None:
    fontes = {"nb1": [SourceInfo(id="s1", titulo="a.pdf")], "nb2": []}

    plano = planejar(
        [_arquivo("b.pdf", sha="b"), _arquivo("c.pdf", sha="c")],
        [NB1, NB2],
        fontes,
        {},
        teto=2,
    )

    assert [(a.arquivo.titulo, a.notebook.id, a.tipo) for a in plano.acoes] == [
        ("b.pdf", "nb1", "enviar"),
        ("c.pdf", "nb2", "enviar"),
    ]


def test_planejar_avisa_quando_todos_estao_no_teto() -> None:
    fontes = {"nb1": [SourceInfo(id="s1", titulo="a.pdf")], "nb2": []}

    plano = planejar([_arquivo("b.pdf")], [NB1], fontes, {}, teto=1)

    assert plano.acoes[0].tipo == "limite"


def test_planejar_substitui_mesmo_com_notebook_cheio() -> None:
    manifesto = _manifesto("antigo", "nb1", "s1")
    fontes = {"nb1": [SourceInfo(id="s1", titulo="norma.pdf")]}

    plano = planejar(
        [_arquivo("norma.pdf", sha="novo")], [NB1], fontes, manifesto, teto=1, substituir=True
    )

    assert plano.acoes[0].tipo == "substituir"


def test_planejar_sem_alvos_falha() -> None:
    with pytest.raises(ValueError):
        planejar([_arquivo("a.pdf")], [], {}, {})


class FakeEngine:
    def __init__(self, falhar: tuple[str, ...] = ()) -> None:
        self.enviados: list[tuple[str, str]] = []
        self.apagados: list[tuple[str, str]] = []
        self._falhar = falhar

    async def list_sources(self, notebook_id: str) -> list[SourceInfo]:
        return []

    async def upload_file(self, notebook_id, caminho, titulo=None, timeout=300.0, esperar=True):
        if caminho.name in self._falhar:
            raise RuntimeError("falha simulada")
        self.enviados.append((notebook_id, caminho.name))
        return SourceInfo(id=f"f{len(self.enviados)}", titulo=titulo or caminho.name)

    async def delete_source(self, notebook_id: str, source_id: str) -> None:
        self.apagados.append((notebook_id, source_id))


def test_aplicar_envia_e_registra_manifesto(tmp_path: Path) -> None:
    plano = planejar([_arquivo("novo.pdf", sha="abc")], [NB1], {"nb1": []}, {})
    engine = FakeEngine()
    manifesto: dict[str, object] = {}
    caminho = tmp_path / "manifest.json"

    resultados = asyncio.run(aplicar(plano, engine, manifesto, _persistir_em(caminho)))

    assert [r.ok for r in resultados] == [True]
    assert engine.enviados == [("nb1", "novo.pdf")]
    salvo = json.loads(caminho.read_text(encoding="utf-8"))
    assert salvo["arquivos"]["abc"]["notebooks"]["nb1"]["fonte_id"] == "f1"
    assert carregar_manifesto(caminho)["abc"]["nome"] == "novo.pdf"


def test_aplicar_substitui_apagando_antes(tmp_path: Path) -> None:
    manifesto = _manifesto("antigo", "nb1", "s1")
    fontes = {"nb1": [SourceInfo(id="s1", titulo="norma.pdf")]}
    plano = planejar(
        [_arquivo("norma.pdf", sha="novo")], [NB1], fontes, manifesto, substituir=True
    )
    engine = FakeEngine()

    resultados = asyncio.run(
        aplicar(plano, engine, manifesto, _persistir_em(tmp_path / "m.json"))
    )

    assert resultados[0].ok
    assert engine.apagados == [("nb1", "s1")]
    assert engine.enviados == [("nb1", "norma.pdf")]


def test_aplicar_continua_apos_falha(tmp_path: Path) -> None:
    plano = planejar(
        [_arquivo("ruim.pdf", sha="1"), _arquivo("bom.pdf", sha="2")],
        [NB1, NB2],
        {"nb1": [], "nb2": []},
        {},
    )
    engine = FakeEngine(falhar=("ruim.pdf",))

    resultados = asyncio.run(aplicar(plano, engine, {}, _persistir_em(tmp_path / "m.json")))

    assert [r.ok for r in resultados] == [False, True]
    assert "falha simulada" in resultados[0].erro
