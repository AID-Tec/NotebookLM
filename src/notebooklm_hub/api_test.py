"""Testes da API HTTP: token e vigia de credencial."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from . import api
from .models import HubAnswer, NotebookAnswer, NotebookInfo

TOKEN = "token-de-teste"


class FakeEngine:
    def __init__(self, falha: Exception | None = None) -> None:
        self._falha = falha

    async def list_notebooks(self) -> list[NotebookInfo]:
        if self._falha:
            raise self._falha
        return [NotebookInfo(id="a", titulo="A")]


class FakeOpenEngine:
    def __init__(self, falha: Exception | None = None) -> None:
        self._falha = falha

    def __call__(self):  # devolve o context manager usado por `async with`
        return self

    async def __aenter__(self) -> FakeEngine:
        return FakeEngine(self._falha)

    async def __aexit__(self, *_: object) -> None:
        return None


@pytest.fixture(autouse=True)
def _token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HUB_API_TOKEN", TOKEN)
    monkeypatch.setattr(api, "prepare_environment", lambda: None)


def test_sem_token_recusa() -> None:
    cliente = TestClient(api.app)
    assert cliente.get("/notebooks").status_code == 401
    assert cliente.get("/auth/check").status_code == 401


def test_auth_check_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(api, "open_engine", FakeOpenEngine())

    resposta = TestClient(api.app).get("/auth/check", headers={"x-hub-token": TOKEN})

    assert resposta.status_code == 200
    assert resposta.json() == {"status": "ok", "notebooks": 1}


def test_auth_check_invalida_vira_503(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(api, "open_engine", FakeOpenEngine(RuntimeError("sessão caiu")))

    resposta = TestClient(api.app).get("/auth/check", headers={"x-hub-token": TOKEN})

    assert resposta.status_code == 503
    assert resposta.json()["status"] == "invalida"
    assert "sessão caiu" in resposta.json()["erro"]


def test_ask_exige_destino_ou_notebook(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(api, "open_engine", FakeOpenEngine())

    resposta = TestClient(api.app).post(
        "/ask", headers={"x-hub-token": TOKEN}, json={"pergunta": "oi"}
    )

    assert resposta.status_code == 422


def test_ask_notebook_avulso_usa_motor(monkeypatch: pytest.MonkeyPatch) -> None:
    vistos: list[tuple[str, str | None]] = []

    async def fake_ask(self, pergunta, alvos, destino=None):
        vistos.append((pergunta, destino))
        return HubAnswer(
            pergunta=pergunta,
            destino=destino,
            respostas=(
                NotebookAnswer(
                    notebook=alvos[0],
                    resposta="resposta",
                    conversa_id="c1",
                ),
            ),
        )

    monkeypatch.setattr(api, "open_engine", FakeOpenEngine())
    monkeypatch.setattr(api.HubRouter, "ask", fake_ask)

    resposta = TestClient(api.app).post(
        "/ask",
        headers={"x-hub-token": TOKEN},
        json={"pergunta": "oi", "notebook": "abc"},
    )

    assert resposta.status_code == 200
    assert resposta.json()["respostas"][0]["resposta"] == "resposta"
    assert vistos == [("oi", None)]
