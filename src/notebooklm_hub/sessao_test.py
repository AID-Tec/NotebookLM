"""A sessão renovada pelo Google não pode voltar à credencial original."""

from __future__ import annotations

import asyncio
import base64
import contextlib

import pytest
from fastapi.testclient import TestClient
from notebooklm.auth import MasterTokenError
from notebooklm.exceptions import AuthError

from . import api, config, db


class BancoFalso:
    """Faz o papel do Postgres, com a mesma regra do ``ON CONFLICT`` de ``salvar``."""

    def __init__(self, registro: tuple[str, str] | None = None) -> None:
        self.registro = registro

    def salvar(self, conteudo: str, versao: str) -> None:
        if self.registro is None or self.registro[1] <= versao:
            self.registro = (conteudo, versao)


@pytest.fixture
def nuvem(monkeypatch: pytest.MonkeyPatch, tmp_path):
    arquivo = tmp_path / "perfil" / "storage_state.json"
    banco = BancoFalso()
    monkeypatch.setattr(config, "STORAGE_PATH", arquivo)
    monkeypatch.setattr(db, "STORAGE_PATH", arquivo)
    monkeypatch.setattr(db, "garantir_tabela", lambda: None)
    monkeypatch.setattr(db, "carregar", lambda: banco.registro)
    monkeypatch.setattr(db, "salvar", banco.salvar)
    monkeypatch.setenv("DATABASE_URL", "falso")

    def subir(credencial: str, versao: str) -> None:
        """Simula um processo novo: container recém-criado, sem disco."""
        arquivo.unlink(missing_ok=True)
        monkeypatch.setattr(config, "_materializada", False)
        monkeypatch.setenv("NOTEBOOKLM_AUTH_B64", base64.b64encode(credencial.encode()).decode())
        monkeypatch.setenv("NOTEBOOKLM_AUTH_VERSAO", versao)
        config.prepare_environment()
        db.restaurar_no_boot()

    return arquivo, banco, subir


def test_pedido_seguinte_mantem_a_sessao_renovada(nuvem):
    arquivo, banco, subir = nuvem
    subir("original", "2026-12-29")
    arquivo.write_text("renovada", encoding="utf-8")
    db.sincronizar_se_mudou()

    config.prepare_environment()  # começo do pedido seguinte
    db.sincronizar_se_mudou()

    assert arquivo.read_text(encoding="utf-8") == "renovada"
    assert banco.registro == ("renovada", "2026-12-29")


def test_reinicio_mantem_a_sessao_renovada(nuvem):
    arquivo, banco, subir = nuvem
    banco.registro = ("vencida", "2026-12-16")
    subir("original", "2026-12-29")
    assert banco.registro == ("original", "2026-12-29")
    arquivo.write_text("renovada", encoding="utf-8")
    db.sincronizar_se_mudou()

    subir("original", "2026-12-29")

    assert arquivo.read_text(encoding="utf-8") == "renovada"


def test_instancia_antiga_nao_apaga_a_credencial_nova(nuvem):
    arquivo, banco, subir = nuvem
    subir("original", "2026-12-16")
    banco.registro = ("nova", "2026-12-29")  # a instância nova já subiu durante o deploy
    arquivo.write_text("renovada da antiga", encoding="utf-8")

    db.sincronizar_se_mudou()

    assert banco.registro == ("nova", "2026-12-29")


class Motor:
    def __init__(self, erro: Exception | None = None) -> None:
        self.erro = erro
        self.usos = 0

    def __call__(self):
        return self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_: object) -> None:
        return None

    async def list_notebooks(self):
        self.usos += 1
        if self.erro:
            raise self.erro
        return []


@pytest.mark.parametrize(
    ("erro", "espera"),
    [
        (None, api.INTERVALO_RENOVACAO),
        (RuntimeError("rede"), api.INTERVALO_RENOVACAO),
        (AuthError("caiu"), api.INTERVALO_SESSAO_CAIDA),
    ],
)
def test_renovacao_usa_a_sessao_e_guarda(monkeypatch, erro, espera):
    motor = Motor(erro)
    guardou = []
    monkeypatch.setattr(api, "open_engine", motor)
    monkeypatch.setattr(db, "sincronizar_se_mudou", lambda: guardou.append(1))

    assert asyncio.run(api.renovar_sessao()) == espera
    assert motor.usos == 1
    assert guardou == ([] if erro else [1])


@pytest.mark.parametrize(("dorme", "vezes"), [("1", 1), ("", 3)])
def test_servico_que_dorme_renova_so_ao_acordar(monkeypatch, dorme, vezes):
    usos = []

    async def renovar() -> int:
        usos.append(1)
        if len(usos) == 3:
            raise asyncio.CancelledError
        return 0

    monkeypatch.setenv("HUB_DORME", dorme)
    monkeypatch.setattr(api, "renovar_sessao", renovar)
    with contextlib.suppress(asyncio.CancelledError):
        asyncio.run(api._manter_sessao())
    assert len(usos) == vezes


@pytest.fixture
def reserva(monkeypatch: pytest.MonkeyPatch, tmp_path):
    sessao, chave = tmp_path / "storage_state.json", tmp_path / "master_token.json"
    sessao.write_text("em uso", encoding="utf-8")
    chave.write_text("{}", encoding="utf-8")
    monkeypatch.setenv("HUB_API_TOKEN", "t")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(api, "prepare_environment", lambda: None)
    monkeypatch.setattr(api, "STORAGE_PATH", sessao)
    monkeypatch.setattr(api, "MASTER_PATH", chave)

    def recriar(erro_da_chave=None, erro_da_sessao=None):
        async def remint(caminho):
            if erro_da_chave:
                raise erro_da_chave
            caminho.write_text("recriada", encoding="utf-8")

        monkeypatch.setattr(api, "master_token_remint", remint)
        monkeypatch.setattr(api, "open_engine", Motor(erro_da_sessao))
        return TestClient(api.app).post("/auth/recriar", headers={"x-hub-token": "t"})

    return sessao, chave, recriar


def test_reserva_cria_sessao_nova(reserva):
    sessao, _, recriar = reserva
    assert recriar().json() == {"status": "ok", "notebooks": 0}
    assert sessao.read_text(encoding="utf-8") == "recriada"


@pytest.mark.parametrize(
    "falha",
    [{"erro_da_chave": MasterTokenError("recusada")}, {"erro_da_sessao": AuthError("deslogada")}],
)
def test_reserva_recusada_devolve_a_sessao_em_uso(reserva, falha):
    sessao, _, recriar = reserva
    assert recriar(**falha).status_code == 503
    assert sessao.read_text(encoding="utf-8") == "em uso"


def test_reserva_exige_chave_do_hub_e_configuracao(reserva):
    _, chave, recriar = reserva
    chave.unlink()
    assert recriar().status_code == 409
    assert TestClient(api.app).post("/auth/recriar").status_code == 401


def test_chave_de_reserva_vai_para_o_disco_ao_iniciar(nuvem, monkeypatch, tmp_path):
    _, _, subir = nuvem
    chave = tmp_path / "perfil" / "master_token.json"
    monkeypatch.setattr(config, "MASTER_PATH", chave)
    monkeypatch.setenv("NOTEBOOKLM_MASTER_TOKEN_B64", base64.b64encode(b"reserva").decode())
    subir("original", "2026-12-29")
    assert chave.read_text(encoding="utf-8") == "reserva"
