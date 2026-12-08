"""Testes da decisão de qual credencial usar no boot."""

from __future__ import annotations

from .db import escolher


def test_banco_vazio_semeia_com_ambiente():
    escolhido, gravar = escolher('{"a":1}', "0", None)

    assert escolhido == '{"a":1}'
    assert gravar is True


def test_sem_ambiente_usa_banco():
    escolhido, gravar = escolher(None, "0", ('{"b":2}', "0"))

    assert escolhido == '{"b":2}'
    assert gravar is False


def test_banco_vence_quando_versao_nao_mudou():
    escolhido, gravar = escolher('{"a":1}', "2026-12-08T10:00Z", ('{"b":2}', "2026-12-08T10:00Z"))

    assert escolhido == '{"b":2}'
    assert gravar is False


def test_ambiente_novo_sobrescreve_banco():
    escolhido, gravar = escolher('{"a":1}', "2026-12-09T09:00Z", ('{"b":2}', "2026-12-08T10:00Z"))

    assert escolhido == '{"a":1}'
    assert gravar is True


def test_versao_padrao_nao_sobrescreve_banco_existente():
    escolhido, _ = escolher('{"a":1}', "0", ('{"b":2}', "1"))

    assert escolhido == '{"b":2}'
