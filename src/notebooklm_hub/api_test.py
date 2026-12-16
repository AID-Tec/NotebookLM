"""Testes da API HTTP: token e vigia de credencial."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from . import api
from .models import Citation, HubAnswer, NotebookAnswer, NotebookEntry, NotebookInfo, SourceInfo

TOKEN = "token-de-teste"


class FakeEngine:
    def __init__(self, falha: Exception | None = None, fontes: dict | None = None) -> None:
        self._falha = falha
        self.fontes = fontes or {}
        self.enviados: list[tuple[str, str]] = []
        self.apagados: list[tuple[str, str]] = []

    async def list_notebooks(self) -> list[NotebookInfo]:
        if self._falha:
            raise self._falha
        return [NotebookInfo(id="a", titulo="A")]

    async def list_sources(self, notebook_id: str) -> list[SourceInfo]:
        if self._falha:
            raise self._falha
        return list(self.fontes.get(notebook_id, ()))

    async def upload_file(self, notebook_id, caminho, titulo=None, timeout=300.0, esperar=True):
        self.enviados.append((notebook_id, caminho.name))
        return SourceInfo(id="f1", titulo=titulo or caminho.name)

    async def delete_source(self, notebook_id: str, source_id: str) -> None:
        self.apagados.append((notebook_id, source_id))


class FakeOpenEngine:
    def __init__(self, falha: Exception | None = None, fontes: dict | None = None) -> None:
        self.engine = FakeEngine(falha, fontes)

    def __call__(self):  # devolve o context manager usado por `async with`
        return self

    async def __aenter__(self) -> FakeEngine:
        return self.engine

    async def __aexit__(self, *_: object) -> None:
        return None


@pytest.fixture(autouse=True)
def _token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HUB_API_TOKEN", TOKEN)
    monkeypatch.setattr(api, "prepare_environment", lambda: None)
    monkeypatch.setattr(api, "_manifesto", lambda: {})
    monkeypatch.setattr(api, "_persistir_manifesto", lambda dados: None)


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


class FakeRegistry:
    notebooks = [NotebookEntry(id="a", titulo="A", destinos=("d",))]

    def for_destination(self, destino: str, limite: int = 3) -> list[NotebookEntry]:
        return [n for n in self.notebooks if destino in n.destinos]


def test_notebooks_sem_online_nao_chama_a_conta(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(api, "_registry", lambda: FakeRegistry())

    resposta = TestClient(api.app).get("/notebooks", headers={"x-hub-token": TOKEN})

    assert resposta.status_code == 200
    assert resposta.json()["visiveis"] is None


def test_notebooks_online_lista_o_que_a_conta_ve(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(api, "_registry", lambda: FakeRegistry())
    monkeypatch.setattr(api, "open_engine", FakeOpenEngine())

    resposta = TestClient(api.app).get(
        "/notebooks", headers={"x-hub-token": TOKEN}, params={"online": "true"}
    )

    assert resposta.status_code == 200
    assert resposta.json()["visiveis"] == [{"id": "a", "titulo": "A"}]


def test_raiz_serve_a_interface() -> None:
    resposta = TestClient(api.app).get("/")

    assert resposta.status_code == 200
    assert "NotebookLM Hub" in resposta.text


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
    # Campos planos: integrações que não leem array (AppSheet) usam estes.
    assert resposta.json()["ok"] is True
    assert resposta.json()["resposta"] == "resposta"
    assert resposta.json()["citacoes"] == ""
    assert resposta.json()["erro"] == ""


class _RegistroDois:
    notebooks = [
        NotebookEntry(id="a", titulo="A", destinos=("d",)),
        NotebookEntry(id="b", titulo="B", destinos=("d",)),
    ]

    def for_destination(self, destino: str, limite: int = 3) -> list[NotebookEntry]:
        return [n for n in self.notebooks if destino in n.destinos]


def test_ask_resume_citacoes_e_falhas_em_texto(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_ask(self, pergunta, alvos, destino=None):
        return HubAnswer(
            pergunta=pergunta,
            destino=destino,
            respostas=(
                NotebookAnswer(
                    notebook=alvos[0],
                    resposta="resposta ok",
                    conversa_id="c1",
                    citacoes=(Citation(numero=1, fonte="a.pdf", trecho="trecho " * 60),),
                ),
                NotebookAnswer(
                    notebook=alvos[1],
                    resposta="",
                    conversa_id="",
                    erro="sessão caiu",
                ),
            ),
        )

    monkeypatch.setattr(api, "_registry", lambda: _RegistroDois())
    monkeypatch.setattr(api, "open_engine", FakeOpenEngine())
    monkeypatch.setattr(api.HubRouter, "ask", fake_ask)

    resposta = TestClient(api.app).post(
        "/ask",
        headers={"x-hub-token": TOKEN},
        json={"pergunta": "oi", "destino": "d"},
    )

    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["ok"] is True
    assert corpo["resposta"] == "resposta ok"
    assert corpo["citacoes"].startswith("1) a.pdf — trecho")
    assert "…" in corpo["citacoes"]
    assert corpo["erro"] == "B: sessão caiu"


def test_sources_exige_token() -> None:
    assert TestClient(api.app).get("/sources").status_code == 401


def test_sources_lista_e_conta_vagas(monkeypatch: pytest.MonkeyPatch) -> None:
    fontes = {"abc": [SourceInfo(id="s1", titulo="a.pdf", tipo="pdf", status="READY")]}
    monkeypatch.setattr(api, "open_engine", FakeOpenEngine(fontes=fontes))

    resposta = TestClient(api.app).get(
        "/sources", headers={"x-hub-token": TOKEN}, params={"notebook": "abc"}
    )

    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["teto"] == 50
    assert corpo["notebooks"][0]["total"] == 1
    assert corpo["notebooks"][0]["vagas"] == 49
    assert corpo["notebooks"][0]["fontes"][0]["titulo"] == "a.pdf"


def test_ingest_sessao_invalida_vira_503(monkeypatch: pytest.MonkeyPatch) -> None:
    from notebooklm.exceptions import AuthError

    monkeypatch.setattr(
        api, "open_engine", FakeOpenEngine(AuthError("Authentication expired or invalid."))
    )

    resposta = TestClient(api.app).post(
        "/ingest",
        headers={"x-hub-token": TOKEN},
        data={"notebook": "abc"},
        files=[("arquivos", ("nota.txt", b"conteudo", "text/plain"))],
    )

    assert resposta.status_code == 503
    assert resposta.json()["status"] == "invalida"
    assert "Authentication expired" in resposta.json()["erro"]


def test_ingest_simula_sem_enviar(monkeypatch: pytest.MonkeyPatch) -> None:
    motor = FakeOpenEngine()
    monkeypatch.setattr(api, "open_engine", motor)

    resposta = TestClient(api.app).post(
        "/ingest",
        headers={"x-hub-token": TOKEN},
        data={"notebook": "abc", "simular": "true"},
        files=[("arquivos", ("nota.txt", b"conteudo", "text/plain"))],
    )

    assert resposta.status_code == 200
    assert resposta.json()["acoes"][0]["tipo"] == "enviar"
    assert motor.engine.enviados == []


def test_ingest_envia_e_devolve_fonte(monkeypatch: pytest.MonkeyPatch) -> None:
    motor = FakeOpenEngine()
    monkeypatch.setattr(api, "open_engine", motor)

    resposta = TestClient(api.app).post(
        "/ingest",
        headers={"x-hub-token": TOKEN},
        data={"notebook": "abc"},
        files=[("arquivos", ("nota.txt", b"conteudo", "text/plain"))],
    )

    assert resposta.status_code == 200
    assert resposta.json()["resultados"][0]["fonte_id"] == "f1"
    assert motor.engine.enviados == [("abc", "nota.txt")]


def test_ingest_conflito_devolve_409(monkeypatch: pytest.MonkeyPatch) -> None:
    import hashlib

    antigo = hashlib.sha256(b"versao-antiga").hexdigest()
    manifesto = {
        antigo: {
            "nome": "nota.txt",
            "tamanho": 12,
            "notebooks": {"abc": {"fonte_id": "s1", "sha256": antigo}},
        }
    }
    fontes = {"abc": [SourceInfo(id="s1", titulo="nota.txt")]}
    monkeypatch.setattr(api, "_manifesto", lambda: manifesto)
    monkeypatch.setattr(api, "open_engine", FakeOpenEngine(fontes=fontes))

    resposta = TestClient(api.app).post(
        "/ingest",
        headers={"x-hub-token": TOKEN},
        data={"notebook": "abc"},
        files=[("arquivos", ("nota.txt", b"versao-nova", "text/plain"))],
    )

    assert resposta.status_code == 409
    assert resposta.json()["acoes"][0]["tipo"] == "conflito"


def test_delete_source_remove(monkeypatch: pytest.MonkeyPatch) -> None:
    motor = FakeOpenEngine()
    monkeypatch.setattr(api, "open_engine", motor)

    resposta = TestClient(api.app).delete(
        "/sources/abc/s1", headers={"x-hub-token": TOKEN}
    )

    assert resposta.status_code == 200
    assert resposta.json() == {"removido": "s1"}
    assert motor.engine.apagados == [("abc", "s1")]
