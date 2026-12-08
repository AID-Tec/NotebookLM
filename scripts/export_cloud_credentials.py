"""Exporta a credencial local em base64 para uso em host remoto.

Uso:
    python scripts/export_cloud_credentials.py [--com-master]

Grava ``dados/cloud/auth_b64.txt`` (e, só com ``--com-master``,
``dados/cloud/master_b64.txt``) e imprime apenas tamanhos — nunca o conteúdo.

Regra aprendida na prática: o host remoto recebe **somente os cookies**. O
master token (``aas_et``) é rejeitado quando reemite de outro IP e o Google
revoga a sessão inteira. Além disso, não use a mesma credencial no PC e na
nuvem ao mesmo tempo.
"""

from __future__ import annotations

import base64
import sys
from datetime import UTC, datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from notebooklm_hub.config import STORAGE_PATH  # noqa: E402

DESTINO = RAIZ / "dados" / "cloud"
MASTER_PATH = STORAGE_PATH.parent / "master_token.json"


def _gravar(origem: Path, destino: Path) -> int:
    if not origem.exists():
        return 0
    dados = origem.read_bytes()
    destino.write_text(base64.b64encode(dados).decode("ascii"), encoding="ascii")
    return len(dados)


def main() -> int:
    com_master = "--com-master" in sys.argv[1:]
    DESTINO.mkdir(parents=True, exist_ok=True)
    storage = _gravar(STORAGE_PATH, DESTINO / "auth_b64.txt")
    if not storage:
        print(f"credencial ausente: {STORAGE_PATH}")
        return 1
    print(f"storage: {storage} bytes -> {DESTINO / 'auth_b64.txt'}")
    if com_master:
        master = _gravar(MASTER_PATH, DESTINO / "master_b64.txt")
        print(f"master:  {master} bytes -> (não envie para a nuvem)")
    else:
        print("master: ignorado (não enviar para a nuvem)")
    versao = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"NOTEBOOKLM_AUTH_VERSAO={versao}  (declare no Render ao subir esta credencial)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
