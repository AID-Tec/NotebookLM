"""Persistência da credencial rotacionada, para sobreviver a restarts.

No plano free do Render não há disco: cada cold start recria o container e o
``storage_state.json`` volta ao valor da variável de ambiente. Só que o Google
rotaciona cookies a cada uso — e o valor rotacionado se perderia.

Aqui o conteúdo vai para o Postgres (Neon) e volta no boot. Sem ``DATABASE_URL``
tudo continua funcionando como antes (credencial só em disco).
"""

from __future__ import annotations

import hashlib
import logging
import os

from .config import STORAGE_PATH

logger = logging.getLogger(__name__)

TABELA = """
CREATE TABLE IF NOT EXISTS credencial (
    id TEXT PRIMARY KEY,
    conteudo TEXT NOT NULL,
    versao TEXT NOT NULL DEFAULT '0',
    atualizado_em TIMESTAMPTZ NOT NULL DEFAULT now()
)
"""

CHAVE = "notebooklm"

_ultimo_hash: str | None = None
_versao_em_uso = "0"


def url() -> str:
    return os.environ.get("DATABASE_URL", "").strip()


def ativo() -> bool:
    return bool(url())


def versao_ambiente() -> str:
    """Versão declarada pelo operador ao subir uma credencial nova."""
    return (os.environ.get("NOTEBOOKLM_AUTH_VERSAO", "") or "0").strip()


def escolher(
    conteudo_ambiente: str | None,
    versao_ambiente_atual: str,
    registro: tuple[str, str] | None,
) -> tuple[str | None, bool]:
    """Decide qual credencial usar no boot.

    Devolve ``(conteudo_escolhido, precisa_gravar_no_banco)``.

    - banco vazio: usa o ambiente e grava (semente).
    - versão do ambiente maior que a do banco: o operador subiu credencial nova,
      então o ambiente vence e sobrescreve o banco.
    - caso contrário: o banco vence, porque tem os cookies já rotacionados.
    """
    if not conteudo_ambiente:
        return (registro[0] if registro else None), False
    if registro is None:
        return conteudo_ambiente, True
    if versao_ambiente_atual > registro[1]:
        return conteudo_ambiente, True
    return registro[0], False


def _conectar():  # pragma: no cover - depende do banco real
    import psycopg

    return psycopg.connect(url(), connect_timeout=10)


def garantir_tabela() -> None:  # pragma: no cover - depende do banco real
    with _conectar() as conn, conn.cursor() as cur:
        cur.execute(TABELA)


def carregar() -> tuple[str, str] | None:  # pragma: no cover - depende do banco real
    with _conectar() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT conteudo, versao FROM credencial WHERE id = %s", (CHAVE,)
        )
        linha = cur.fetchone()
    return (linha[0], linha[1]) if linha else None


def salvar(conteudo: str, versao: str) -> None:  # pragma: no cover - depende do banco real
    """Grava a credencial, exceto se o banco já tiver uma versão mais nova.

    No deploy, a instância antiga ainda roda por um tempo ao lado da nova e não
    pode gravar os cookies velhos por cima.
    """
    with _conectar() as conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO credencial (id, conteudo, versao, atualizado_em)
            VALUES (%s, %s, %s, now())
            ON CONFLICT (id) DO UPDATE
               SET conteudo = EXCLUDED.conteudo,
                   versao = EXCLUDED.versao,
                   atualizado_em = now()
             WHERE credencial.versao <= EXCLUDED.versao
            """,
            (CHAVE, conteudo, versao),
        )


def restaurar_no_boot() -> None:
    """Coloca em disco a credencial mais nova entre banco e ambiente."""
    global _ultimo_hash, _versao_em_uso

    _versao_em_uso = versao_ambiente()
    conteudo_ambiente = (
        STORAGE_PATH.read_text(encoding="utf-8") if STORAGE_PATH.exists() else None
    )
    if not ativo():
        _ultimo_hash = _hash(conteudo_ambiente)
        return

    try:
        garantir_tabela()
        registro = carregar()
    except Exception as exc:  # noqa: BLE001 - banco fora não pode derrubar o hub
        logger.warning("banco indisponível no boot (%s); usando credencial do ambiente", exc)
        _ultimo_hash = _hash(conteudo_ambiente)
        return

    escolhido, gravar = escolher(conteudo_ambiente, versao_ambiente(), registro)
    if registro and not gravar:
        _versao_em_uso = registro[1]
    if escolhido and escolhido != conteudo_ambiente:
        STORAGE_PATH.parent.mkdir(parents=True, exist_ok=True)
        STORAGE_PATH.write_text(escolhido, encoding="utf-8")
        logger.info("credencial restaurada do banco (%d bytes)", len(escolhido))
    if gravar and conteudo_ambiente:
        try:
            salvar(conteudo_ambiente, _versao_em_uso)
            logger.info("credencial do ambiente gravada no banco")
        except Exception as exc:  # noqa: BLE001
            logger.warning("falha ao gravar credencial inicial: %s", exc)
    _ultimo_hash = _hash(escolhido)


def sincronizar_se_mudou() -> None:
    """Grava no banco quando o motor rotacionou os cookies em disco."""
    global _ultimo_hash

    if not ativo() or not STORAGE_PATH.exists():
        return
    conteudo = STORAGE_PATH.read_text(encoding="utf-8")
    atual = _hash(conteudo)
    if atual == _ultimo_hash:
        return
    try:
        salvar(conteudo, _versao_em_uso)
        _ultimo_hash = atual
        logger.info("cookies rotacionados persistidos no banco")
    except Exception as exc:  # noqa: BLE001
        logger.warning("falha ao persistir rotação: %s", exc)


def _hash(conteudo: str | None) -> str | None:
    if not conteudo:
        return None
    return hashlib.sha256(conteudo.encode("utf-8")).hexdigest()


TABELA_ESTADO = """
CREATE TABLE IF NOT EXISTS estado (
    id TEXT PRIMARY KEY,
    conteudo JSONB NOT NULL,
    atualizado_em TIMESTAMPTZ NOT NULL DEFAULT now()
)
"""


def carregar_json(chave: str) -> dict[str, object]:
    """Lê um estado JSON arbitrário (ex.: manifesto de ingestão)."""
    try:
        with _conectar() as conn, conn.cursor() as cur:
            cur.execute("SELECT conteudo FROM estado WHERE id = %s", (chave,))
            linha = cur.fetchone()
    except Exception as exc:  # noqa: BLE001 - estado ausente não derruba o hub
        logger.warning("estado %s indisponível: %s", chave, exc)
        return {}
    if not linha or not isinstance(linha[0], dict):
        return {}
    return linha[0]


def salvar_json(chave: str, dados: dict[str, object]) -> None:
    """Grava um estado JSON arbitrário (ex.: manifesto de ingestão)."""
    from psycopg.types.json import Jsonb

    with _conectar() as conn, conn.cursor() as cur:
        cur.execute(TABELA_ESTADO)
        cur.execute(
            """
            INSERT INTO estado (id, conteudo, atualizado_em)
            VALUES (%s, %s, now())
            ON CONFLICT (id) DO UPDATE
               SET conteudo = EXCLUDED.conteudo,
                   atualizado_em = now()
            """,
            (chave, Jsonb(dados)),
        )
