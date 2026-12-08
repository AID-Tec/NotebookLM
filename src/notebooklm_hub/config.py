"""Caminhos e ambiente local do projeto."""

from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DADOS = PROJECT_ROOT / "dados"
NOTEBOOKLM_HOME = DADOS / "notebooklm"
REGISTRY_PATH = PROJECT_ROOT / "notebooks.yaml"
STORAGE_PATH = NOTEBOOKLM_HOME / "profiles" / "default" / "storage_state.json"


def registry_path() -> Path:
    """Registro efetivo: ``HUB_REGISTRY`` vence o arquivo do projeto."""
    override = os.environ.get("HUB_REGISTRY")
    return Path(override).expanduser() if override else REGISTRY_PATH


def prepare_environment() -> None:
    """Aponta o motor para as credenciais locais do projeto, se existirem.

    Sem isso, o ``notebooklm-py`` procuraria ``~/.notebooklm`` e o hub não
    acharia o login feito pelo ``Login.bat``. Variável já definida vence.
    """
    if NOTEBOOKLM_HOME.is_dir():
        os.environ.setdefault("NOTEBOOKLM_HOME", str(NOTEBOOKLM_HOME))
