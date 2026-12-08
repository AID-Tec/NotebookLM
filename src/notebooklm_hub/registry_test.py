import pytest

from notebooklm_hub.registry import Registry, RegistryError


def _raw(**overrides):
    item = {
        "id": "nb-1",
        "titulo": "Notebook Um",
        "destinos": ["suporte"],
        "papel": "viewer",
        "tags": ["tema"],
    }
    item.update(overrides)
    return {"notebooks": [item]}


def test_carrega_item_minimo():
    registry = Registry.from_mapping(_raw())

    assert len(registry.notebooks) == 1
    notebook = registry.notebooks[0]
    assert notebook.id == "nb-1"
    assert notebook.titulo == "Notebook Um"
    assert notebook.destinos == ("suporte",)
    assert notebook.papel == "viewer"


def test_um_notebook_pode_servir_varios_destinos():
    registry = Registry.from_mapping(_raw(destinos=["suporte", "comercial"]))

    assert registry.for_destination("suporte")[0].id == "nb-1"
    assert registry.for_destination("comercial")[0].id == "nb-1"
    assert registry.destinos() == ("comercial", "suporte")


def test_um_destino_pode_reunir_varios_notebooks_e_respeita_limite():
    registry = Registry.from_mapping(
        {
            "notebooks": [
                {"id": "a", "titulo": "A", "destinos": ["suporte"]},
                {"id": "b", "titulo": "B", "destinos": ["suporte"]},
                {"id": "c", "titulo": "C", "destinos": ["suporte"]},
            ]
        }
    )

    assert [n.id for n in registry.for_destination("suporte", limite=2)] == ["a", "b"]
    assert [n.id for n in registry.for_destination("suporte", limite=3)] == ["a", "b", "c"]


def test_destino_desconhecido_devolve_vazio():
    registry = Registry.from_mapping(_raw())

    assert registry.for_destination("inexistente") == ()


def test_id_repetido_falha():
    with pytest.raises(RegistryError, match="repetido"):
        Registry.from_mapping(
            {
                "notebooks": [
                    {"id": "x", "titulo": "X", "destinos": ["a"]},
                    {"id": "x", "titulo": "Outro", "destinos": ["b"]},
                ]
            }
        )


def test_item_sem_destinos_falha():
    with pytest.raises(RegistryError, match="sem 'destinos'"):
        Registry.from_mapping(_raw(destinos=[]))


def test_lista_vazia_falha():
    with pytest.raises(RegistryError, match="ao menos um"):
        Registry.from_mapping({"notebooks": []})


def test_arquivo_ausente_falha(tmp_path):
    with pytest.raises(RegistryError, match="não encontrado"):
        Registry.load(tmp_path / "nao-existe.yaml")


def test_carrega_yaml_do_disco(tmp_path):
    caminho = tmp_path / "notebooks.yaml"
    caminho.write_text(
        "notebooks:\n"
        "  - id: nb-1\n"
        "    titulo: Notebook Um\n"
        "    destinos: [suporte]\n",
        encoding="utf-8",
    )

    registry = Registry.load(caminho)

    assert registry.notebooks[0].id == "nb-1"
    assert registry.notebooks[0].papel == "viewer"
