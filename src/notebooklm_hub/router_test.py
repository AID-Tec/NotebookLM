import asyncio

import pytest

from notebooklm_hub.models import Citation, EngineAnswer, NotebookEntry
from notebooklm_hub.router import HubRouter


class FakeEngine:
    def __init__(self, respostas=None, falhas=()):
        self.respostas = respostas or {}
        self.falhas = set(falhas)
        self.chamadas = []

    async def ask(self, notebook_id, pergunta):
        self.chamadas.append((notebook_id, pergunta))
        if notebook_id in self.falhas:
            raise RuntimeError("motor indisponível")
        return self.respostas.get(
            notebook_id,
            EngineAnswer(resposta=f"resposta de {notebook_id}", conversa_id="c-1"),
        )


def _notebook(notebook_id, titulo, destinos=("suporte",)):
    return NotebookEntry(id=notebook_id, titulo=titulo, destinos=destinos)


def test_fan_out_consulta_todos_os_notebooks_mapeados():
    engine = FakeEngine()
    router = HubRouter(engine)
    alvos = (_notebook("a", "A"), _notebook("b", "B"))

    resposta = asyncio.run(router.ask("pergunta", alvos, destino="suporte"))

    assert [r.notebook.id for r in resposta.respostas] == ["a", "b"]
    assert all(r.resposta for r in resposta.sucessos)
    assert engine.chamadas == [("a", "pergunta"), ("b", "pergunta")]


def test_falha_de_um_notebook_nao_derruba_os_demais():
    engine = FakeEngine(falhas={"b"})
    router = HubRouter(engine)

    resposta = asyncio.run(
        router.ask("pergunta", (_notebook("a", "A"), _notebook("b", "B")), destino="suporte")
    )

    assert len(resposta.sucessos) == 1
    assert len(resposta.falhas) == 1
    assert resposta.falhas[0].notebook.id == "b"
    assert "motor indisponível" in (resposta.falhas[0].erro or "")


def test_preserva_citacoes_do_motor():
    engine = FakeEngine(
        respostas={
            "a": EngineAnswer(
                resposta="com citação",
                conversa_id="conv",
                citacoes=(Citation(numero=1, fonte="fonte-1", trecho="trecho"),),
            )
        }
    )

    resposta = asyncio.run(HubRouter(engine).ask("pergunta", (_notebook("a", "A"),)))

    assert resposta.respostas[0].citacoes[0].fonte == "fonte-1"


def test_to_dict_serializa_resposta_e_erros():
    engine = FakeEngine(falhas={"b"})
    resposta = asyncio.run(
        HubRouter(engine).ask("pergunta", (_notebook("a", "A"), _notebook("b", "B")), destino="x")
    )

    dados = resposta.to_dict()

    assert dados["destino"] == "x"
    assert dados["respostas"][0]["titulo"] == "A"
    assert dados["respostas"][1]["erro"]


def test_sem_notebooks_falha_antes_de_chamar_o_motor():
    engine = FakeEngine()

    with pytest.raises(ValueError, match="nenhum notebook"):
        asyncio.run(HubRouter(engine).ask("pergunta", ()))

    assert engine.chamadas == []


def test_pergunta_vazia_falha():
    with pytest.raises(ValueError, match="pergunta vazia"):
        asyncio.run(HubRouter(FakeEngine()).ask("   ", (_notebook("a", "A"),)))
