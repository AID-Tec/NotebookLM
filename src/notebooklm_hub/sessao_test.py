"""A sessão renovada pelo Google não pode voltar à credencial original."""

from __future__ import annotations

import asyncio
import base64

import pytest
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
