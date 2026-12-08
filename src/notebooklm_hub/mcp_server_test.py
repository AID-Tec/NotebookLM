"""Testes do servidor MCP: ferramentas falam com a API, sem tocar no Google."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from . import mcp_server


class FakeResposta:
    def __init__(self, status: int = 200, corpo: object | None = None) -> None:
        self.status_code = status
        self._corpo = corpo if corpo is not None else {"ok": True}

    def json(self) -> object:
        return self._corpo

    @property
    def text(self) -> str:
        return json.dumps(self._corpo)


class FakeCliente:
    def __init__(self, resposta: FakeResposta) -> None:
        self.resposta = resposta
        self.chamadas: list[tuple[str, str, dict]] = []

    def __enter__(self) -> FakeCliente:
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def request(self, metodo: str, caminho: str, **kwargs: object) -> FakeResposta:
        self.chamadas.append((metodo, caminho, kwargs))
        return self.resposta


@pytest.fixture(autouse=True)
def _token(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("HUB_API_TOKEN", "token-de-teste")
    monkeypatch.setenv("HUB_API_URL", "https://exemplo.test")
    monkeypatch.setattr(mcp_server, "DADOS", tmp_path)


def _usar(monkeypatch: pytest.MonkeyPatch, resposta: FakeResposta) -> FakeCliente:
    fake = FakeCliente(resposta)
    monkeypatch.setattr(mcp_server, "_cliente", lambda: fake)
    return fake


def test_consultar_devolve_resposta(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _usar(
        monkeypatch,
        FakeResposta(corpo={"respostas": [{"resposta": "ok", "citacoes": []}]}),
    )

    resultado = mcp_server.consultar("o que é IBS?", destino="reforma-tributaria")

    assert resultado["ok"] is True
    assert resultado["respostas"][0]["resposta"] == "ok"
    metodo, caminho, kwargs = fake.chamadas[0]
    assert (metodo, caminho) == ("POST", "/ask")
    assert kwargs["json"]["destino"] == "reforma-tributaria"


def test_consultar_exige_exatamente_um_alvo() -> None:
    assert mcp_server.consultar("x")["ok"] is False
    assert mcp_server.consultar("x", destino="a", notebook="b")["ok"] is False


def test_fontes_monta_parametros(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _usar(monkeypatch, FakeResposta(corpo={"teto": 50, "notebooks": []}))

    resultado = mcp_server.fontes(destino="reforma-tributaria")

    assert resultado["ok"] is True
    assert fake.chamadas[0][2]["params"] == {"destino": "reforma-tributaria"}


def test_catalogo_lista_notebooks(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _usar(monkeypatch, FakeResposta(corpo={"notebooks": [{"id": "a"}]}))

    resultado = mcp_server.catalogo()

    assert resultado["ok"] is True
    assert resultado["notebooks"] == [{"id": "a"}]
    assert fake.chamadas[0][:2] == ("GET", "/notebooks")


def test_ingerir_envia_arquivo(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    arquivo = tmp_path / "norma.txt"
    arquivo.write_text("conteudo", encoding="utf-8")
    fake = _usar(monkeypatch, FakeResposta(corpo={"acoes": [], "resultados": []}))

    resultado = mcp_server.ingerir(
        [str(arquivo)], destino="reforma-tributaria", simular=True
    )

    assert resultado["ok"] is True
    metodo, caminho, kwargs = fake.chamadas[0]
    assert (metodo, caminho) == ("POST", "/ingest")
    assert kwargs["data"]["destino"] == "reforma-tributaria"
    assert kwargs["data"]["simular"] == "true"
    assert kwargs["files"][0][0] == "arquivos"
    assert kwargs["files"][0][1][0] == "norma.txt"


def test_ingerir_recusa_extensao_nao_suportada(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    arquivo = tmp_path / "programa.exe"
    arquivo.write_bytes(b"x")
    fake = _usar(monkeypatch, FakeResposta())

    resultado = mcp_server.ingerir([str(arquivo)], destino="d")

    assert resultado["ok"] is False
    assert fake.chamadas == []


def test_erro_http_vira_ok_false(monkeypatch: pytest.MonkeyPatch) -> None:
    _usar(monkeypatch, FakeResposta(status=409, corpo={"acoes": [{"tipo": "conflito"}]}))

    resultado = mcp_server.consultar("x", notebook="abc")

    assert resultado["ok"] is False
    assert resultado["status"] == 409


def test_sem_token_devolve_erro(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("HUB_API_TOKEN", raising=False)

    resultado = mcp_server.catalogo()

    assert resultado["ok"] is False
    assert "HUB_API_TOKEN" in resultado["erro"]


def test_token_cai_no_cofre_local(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("HUB_API_TOKEN", raising=False)
    (tmp_path / "hub_api_token.txt").write_text("token-do-cofre\n", encoding="utf-8")

    assert mcp_server._token() == "token-do-cofre"


def test_token_do_ambiente_vence_o_cofre(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / "hub_api_token.txt").write_text("token-do-cofre", encoding="utf-8")

    assert mcp_server._token() == "token-de-teste"
