"""Caminhos e ambiente local do projeto."""

from __future__ import annotations

import base64
import logging
import os
from pathlib import Path

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DADOS = PROJECT_ROOT / "dados"
NOTEBOOKLM_HOME = DADOS / "notebooklm"
REGISTRY_PATH = PROJECT_ROOT / "notebooks.yaml"
STORAGE_PATH = NOTEBOOKLM_HOME / "profiles" / "default" / "storage_state.json"

_materializada = False


def registry_path() -> Path:
    """Registro efetivo: ``HUB_REGISTRY`` vence o arquivo do projeto."""
    override = os.environ.get("HUB_REGISTRY")
    return Path(override).expanduser() if override else REGISTRY_PATH


def _env_value(nome: str, nome_b64: str) -> str:
    """Lê o valor puro ou a versão base64 (uma linha, sem escapes)."""
    valor = os.environ.get(nome, "").strip()
    if valor:
        return valor
    codificado = os.environ.get(nome_b64, "").strip()
    if not codificado:
        return ""
    return base64.b64decode(codificado).decode("utf-8")


def _materialize_credentials() -> None:
    """Recria a credencial em disco a partir do cofre do host.

    Na nuvem não há disco persistente: o ``storage_state`` e o ``master_token``
    chegam por variável de ambiente e são gravados no perfil antes do primeiro
    uso. Sem o arquivo do master token, o motor não consegue reemitir cookies.

    Só uma vez por processo: depois disso o arquivo tem os cookies que o Google
    renovou, e regravar a credencial original por cima derruba a sessão.
    """
    global _materializada

    if _materializada:
        return
    auth_json = _env_value("NOTEBOOKLM_AUTH_JSON", "NOTEBOOKLM_AUTH_B64")
    if not auth_json:
        logger.debug("sem NOTEBOOKLM_AUTH_JSON/B64: usando credencial já em disco")
        return
    STORAGE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STORAGE_PATH.write_text(auth_json, encoding="utf-8")
    _materializada = True

    master_json = _env_value(
        "NOTEBOOKLM_MASTER_TOKEN_JSON", "NOTEBOOKLM_MASTER_TOKEN_B64"
    )
    if master_json:
        (STORAGE_PATH.parent / "master_token.json").write_text(master_json, encoding="utf-8")

    logger.info(
        "credenciais materializadas: storage=%d bytes, master=%d bytes em %s",
        STORAGE_PATH.stat().st_size,
        (STORAGE_PATH.parent / "master_token.json").stat().st_size
        if (STORAGE_PATH.parent / "master_token.json").exists()
        else 0,
        STORAGE_PATH.parent,
    )

    # Com o arquivo em disco, o motor usa o master token para reemitir cookies.
    os.environ.pop("NOTEBOOKLM_AUTH_JSON", None)


def prepare_environment() -> None:
    """Aponta o motor para as credenciais locais do projeto, se existirem.

    Sem isso, o ``notebooklm-py`` procuraria ``~/.notebooklm`` e o hub não
    acharia o login feito pelo ``Login.bat``. Variável já definida vence.
    """
    _materialize_credentials()
    if NOTEBOOKLM_HOME.is_dir():
        os.environ.setdefault("NOTEBOOKLM_HOME", str(NOTEBOOKLM_HOME))
