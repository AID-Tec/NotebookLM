"""Interface local do hub: serve a mesma página e repassa à API da nuvem.

O navegador nunca vê o token: este servidor lê a chave de
``dados/hub_api_token.txt`` e a injeta no repasse para o Render. Serve para
abrir a interface no celular pela rede Tailscale sem carregar segredo no aparelho.

Uso::

    python scripts/ui_local.py --bind 100.115.133.109 --port 8787
"""

from __future__ import annotations

import argparse
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

RAIZ = Path(__file__).resolve().parents[1]
PAGINA = RAIZ / "src" / "notebooklm_hub" / "static" / "index.html"
COFRE = RAIZ / "dados" / "hub_api_token.txt"
API = os.environ.get("HUB_API_URL", "https://notebooklm-hub-production.up.railway.app").rstrip("/")
PREFIXOS_API = ("/notebooks", "/sources", "/auth/check")


def _token() -> str:
    try:
        return COFRE.read_text(encoding="utf-8").strip()
    except OSError:
        return os.environ.get("HUB_API_TOKEN", "").strip()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, formato: str, *args: object) -> None:
        print(f"[ui] {formato % args}")

    def _responder(self, status: int, corpo: bytes, tipo: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(corpo)

    def _json(self, status: int, corpo: object) -> None:
        dados = json.dumps(corpo, ensure_ascii=False).encode("utf-8")
        self._responder(status, dados, "application/json; charset=utf-8")

    def _pagina(self) -> None:
        if not PAGINA.is_file():
            self._json(500, {"detail": "interface não encontrada"})
            return
        self._responder(200, PAGINA.read_bytes(), "text/html; charset=utf-8")

    def _repassar(self, metodo: str) -> None:
        token = _token()
        if not token:
            self._json(503, {"detail": "token ausente no cofre local"})
            return

        corpo = None
        if metodo == "POST":
            tamanho = int(self.headers.get("Content-Length") or 0)
            corpo = self.rfile.read(tamanho)

        pedido = Request(API + self.path, data=corpo, method=metodo)
        pedido.add_header("x-hub-token", token)
        if corpo is not None:
            pedido.add_header(
                "Content-Type",
                self.headers.get("Content-Type", "application/json"),
            )

        try:
            with urlopen(pedido, timeout=300) as resposta:  # noqa: S310 - destino fixo
                self._responder(
                    resposta.status,
                    resposta.read(),
                    resposta.headers.get("Content-Type", "application/json"),
                )
        except HTTPError as exc:
            self._responder(
                exc.code,
                exc.read(),
                exc.headers.get("Content-Type", "application/json"),
            )
        except URLError as exc:
            self._json(502, {"detail": f"falha ao falar com a API: {exc.reason}"})

    def do_GET(self) -> None:  # noqa: N802 - contrato do http.server
        if self.path in ("/", "/index.html"):
            self._pagina()
        elif self.path == "/health":
            self._json(200, {"status": "ok", "ui": "local"})
        elif self.path.startswith(PREFIXOS_API):
            self._repassar("GET")
        else:
            self._json(404, {"detail": "não encontrado"})

    def do_POST(self) -> None:  # noqa: N802 - contrato do http.server
        if self.path.rstrip("/") == "/ask":
            self._repassar("POST")
        else:
            self._json(404, {"detail": "não encontrado"})


def main() -> None:
    parser = argparse.ArgumentParser(description="Interface local do NotebookLM Hub.")
    parser.add_argument("--bind", default="127.0.0.1", help="IP de escuta (ex.: o da Tailscale).")
    parser.add_argument("--port", type=int, default=8787, help="Porta de escuta.")
    args = parser.parse_args()

    if not _token():
        print("Aviso: token não encontrado em dados/hub_api_token.txt nem no ambiente.")

    servidor = ThreadingHTTPServer((args.bind, args.port), Handler)
    print(f"Interface local em http://{args.bind}:{args.port}/")
    servidor.serve_forever()


if __name__ == "__main__":
    main()
