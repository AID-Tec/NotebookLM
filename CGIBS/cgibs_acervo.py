"""Acervo do CGIBS -> volumes consolidados para o NotebookLM.

Captura as secoes que ainda nao tinham rotina (regulamentos, portarias,
portarias-direx, portarias-conjuntas, atos-conjuntos e atos-tecnicos-conjuntos)
e monta volumes de ate 400 mil palavras (80% do limite de 500 mil por fonte).

As resolucoes continuam no `cgibs_resolucoes.py` e no `CGIBS-Resolucoes-Vol01.md`.

Uso:
  python cgibs_acervo.py                      # so captura e remonta os volumes
  python cgibs_acervo.py --enviar             # captura e envia/substitui no NotebookLM
  python cgibs_acervo.py --enviar --simular   # mostra o que enviaria
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

import fitz  # PyMuPDF

BASE = "https://cgibs.gov.br"
PASTA = Path(__file__).resolve().parent / "acervo"
ESTADO = PASTA / "estado.json"
VOLUMES = PASTA / "volumes.json"
PASTA_VOL = PASTA / "volumes"
TEXTOS = PASTA / "textos"
PDFS = PASTA / "pdfs"
LOG = PASTA / "execucoes.log"

HUB_API_PADRAO = "https://notebooklm-hub-production.up.railway.app"
DESTINO = os.environ.get("HUB_DESTINO", "reforma-tributaria")
SALVAR_PDFS = os.environ.get("CGIBS_SALVAR_PDFS", "1") != "0"
UA = {"User-Agent": "Mozilla/5.0 (rotina-acervo-cgibs)"}

LIMITE_PALAVRAS = 500_000
MARGEM = 0.80
LIMITE_MB = 200

SECOES = [
    ("regulamentos", "/regulamentos", "Regulamentos"),
    ("portarias", "/portarias", "Portarias"),
    ("portarias-direx", "/portarias-direx", "Portarias DIREX"),
    ("portarias-conjuntas", "/portarias-conjuntas", "Portarias Conjuntas"),
    ("atos-conjuntos", "/atos-conjuntos", "Atos Conjuntos"),
    ("atos-tecnicos-conjuntos", "/atos-tecnicos-conjuntos", "Atos Técnicos Conjuntos"),
]
ORDEM = {slug: i for i, (slug, _, _) in enumerate(SECOES)}
NOMES = {slug: nome for slug, _, nome in SECOES}


def log(msg: str) -> None:
    PASTA.mkdir(parents=True, exist_ok=True)
    linha = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {msg}"
    print(linha)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(linha + "\n")


def ler_json(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def gravar_json(p: Path, dados: dict) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")


def baixar(url: str) -> bytes:
    for tentativa in range(1, 4):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=180) as r:
                return r.read()
        except OSError:
            if tentativa == 3:
                raise
            time.sleep(10 * tentativa)
    raise RuntimeError("inalcancavel")


def limpar(texto: str) -> str:
    texto = re.sub(r"<[^>]+>", " ", texto)
    return re.sub(r"\s+", " ", html.unescape(texto)).strip()


def ler_lista(url: str) -> list[dict]:
    bruto = baixar(url)
    try:
        pagina = bruto.decode("utf-8")
    except UnicodeDecodeError:
        pagina = bruto.decode("cp1252", errors="replace")
    pagina = re.sub(r"<script.*?</script>|<style.*?</style>", "", pagina, flags=re.S)
    itens: list[dict] = []
    vistos: set[str] = set()
    for bloco in re.split(r'class="panel-group accordion"', pagina)[1:]:
        m = re.search(r'href="([^"]+\.pdf)"[^>]*>(.*?)</a>', bloco, flags=re.I | re.S)
        if not m:
            continue
        link = m.group(1).strip()
        if link.startswith("/"):
            link = BASE + link
        if link in vistos:
            continue
        vistos.add(link)
        corpo = bloco[m.end():]
        cab = re.search(r'class="panel-title"[^>]*>(.*?)</(?:h\d|p)>', bloco, flags=re.S)
        titulo = (limpar(cab.group(1)) if cab else "") or limpar(m.group(2)) or Path(link).stem
        titulo = re.sub(r"\s*\(\.pdf[^)]*\)\s*", " ", titulo).strip()
        em = re.search(r"<(?:strong|b)>(.*?)</(?:strong|b)>", corpo, flags=re.S)
        publicado = re.search(
            r"Publicad[oa][^.<]{0,160}?em\s*(\d{2}/\d{2}/\d{4})", limpar(corpo), flags=re.I
        )
        itens.append(
            {
                "titulo": titulo,
                "ementa": limpar(em.group(1)) if em else "",
                "publicada": publicado.group(1) if publicado else "",
                "pdf": link,
            }
        )
    return itens


def texto_pdf(dados: bytes) -> str:
    with fitz.open(stream=dados, filetype="pdf") as doc:
        texto = "\n".join(p.get_text() for p in doc)
    texto = re.sub(r"[ \t]+\n", "\n", texto)
    return re.sub(r"\n{3,}", "\n\n", texto).strip()


def nome_volume(n: int) -> str:
    return f"CGIBS-Legislacao-Vol{n:02d}.md"


def palavras(texto: str) -> int:
    return len(texto.split())


def nome_arquivo_pdf(link: str) -> str:
    return re.sub(r"[^\w.-]", "_", link.rsplit("/", 1)[-1])[:150]


def secao_documento(it: dict) -> str:
    caminho = TEXTOS / f"{it['sha256']}.txt"
    texto = caminho.read_text(encoding="utf-8") if caminho.exists() else ""
    return "\n".join(
        [
            "---", "",
            f"## {it['titulo']}", "",
            f"- **Seção:** {NOMES.get(it['secao'], it['secao'])}",
            f"- **Ementa:** {it['ementa'] or '—'}",
            f"- **Publicado no site em:** {it['publicada'] or '—'}",
            f"- **PDF original:** {it['pdf']}",
            "", "### Texto integral", "",
            texto or "(PDF sem texto extraível — pode ser imagem escaneada)", "",
        ]
    )


def montar_volume(n: int, itens: list[dict]) -> str:
    por_secao: dict[str, list[dict]] = {}
    for it in itens:
        por_secao.setdefault(it["secao"], []).append(it)
    cab = [
        f"# Legislação do CGIBS — Volume {n:02d}",
        "",
        f"Fonte: {BASE}",
        f"Atualizado em {dt.datetime.now():%d/%m/%Y %H:%M}. "
        f"Contém {len(itens)} documento(s), sem repetição.",
        "",
        "## Índice",
        "",
    ]
    for slug in sorted(por_secao, key=lambda s: ORDEM.get(s, 99)):
        cab.append(f"### {NOMES.get(slug, slug)}")
        cab.append("")
        cab += [
            f"- {it['titulo']}" + (f" (publicado em {it['publicada']})" if it["publicada"] else "")
            for it in por_secao[slug]
        ]
        cab.append("")
    return "\n".join(cab) + "\n" + "\n".join(secao_documento(i) for i in itens)


def capturar() -> bool:
    estado = ler_json(ESTADO)
    houve_novidade = False

    for slug, caminho, _nome in SECOES:
        try:
            itens = ler_lista(BASE + caminho)
        except Exception as exc:  # noqa: BLE001
            log(f"ERRO ao ler {slug}: {exc!r}")
            continue
        log(f"{slug}: {len(itens)} documento(s) listado(s).")
        shas = {v.get("sha256") for v in estado.values()}
        for it in itens:
            chave = f"{slug}|{it['pdf']}"
            if chave in estado:
                continue
            dados = baixar(it["pdf"])
            sha = hashlib.sha256(dados).hexdigest()
            if sha in shas:
                estado[chave] = {
                    **it,
                    "secao": slug,
                    "sha256": sha,
                    "obs": "duplicado de outro link",
                    "capturado_em": dt.date.today().isoformat(),
                }
                houve_novidade = True
                continue
            shas.add(sha)
            TEXTOS.mkdir(parents=True, exist_ok=True)
            if SALVAR_PDFS:
                PDFS.mkdir(parents=True, exist_ok=True)
                (PDFS / nome_arquivo_pdf(it["pdf"])).write_bytes(dados)
            (TEXTOS / f"{sha}.txt").write_text(texto_pdf(dados), encoding="utf-8")
            estado[chave] = {
                **it,
                "secao": slug,
                "sha256": sha,
                "capturado_em": dt.date.today().isoformat(),
            }
            houve_novidade = True

    if not houve_novidade:
        gravar_json(ESTADO, estado)
        log("Sem novidades no acervo.")
        return False

    volumes = remontar(estado)
    gravar_json(ESTADO, estado)
    gravar_json(VOLUMES, volumes)
    return True


def remontar(estado: dict) -> dict:
    """Remonta todos os volumes do zero e devolve o volumes.json."""
    itens = sorted(
        estado.values(),
        key=lambda i: (
            ORDEM.get(i.get("secao", ""), 99),
            i.get("publicada", ""),
            i.get("titulo", ""),
        ),
    )
    PASTA_VOL.mkdir(parents=True, exist_ok=True)
    for antigo in PASTA_VOL.glob("CGIBS-Legislacao-Vol*.md"):
        antigo.unlink()

    volumes: dict[str, dict] = {}
    atual = 1
    dentro: list[dict] = []
    for it in itens:
        tentativa = dentro + [it]
        conteudo = montar_volume(atual, tentativa)
        if dentro and (
            palavras(conteudo) > LIMITE_PALAVRAS * MARGEM
            or len(conteudo.encode()) > LIMITE_MB * MARGEM * 1024 ** 2
        ):
            conteudo = montar_volume(atual, dentro)
            (PASTA_VOL / nome_volume(atual)).write_text(conteudo, encoding="utf-8")
            volumes[str(atual)] = {
                "arquivo": nome_volume(atual),
                "documentos": len(dentro),
                "palavras": palavras(conteudo),
                "enviado": False,
                "atualizado_em": dt.datetime.now().isoformat(timespec="seconds"),
            }
            log(
                f"{nome_volume(atual)}: {len(dentro)} documento(s), "
                f"{volumes[str(atual)]['palavras']} palavras."
            )
            atual += 1
            dentro = [it]
        else:
            dentro = tentativa

    if dentro:
        conteudo = montar_volume(atual, dentro)
        (PASTA_VOL / nome_volume(atual)).write_text(conteudo, encoding="utf-8")
        volumes[str(atual)] = {
            "arquivo": nome_volume(atual),
            "documentos": len(dentro),
            "palavras": palavras(conteudo),
            "enviado": False,
            "atualizado_em": dt.datetime.now().isoformat(timespec="seconds"),
        }
        log(
            f"{nome_volume(atual)}: {len(dentro)} documento(s), "
            f"{volumes[str(atual)]['palavras']} palavras."
        )

    return volumes


def enviar_api(arq: Path, simular: bool) -> bool:
    url = os.environ.get("HUB_API_URL", HUB_API_PADRAO).rstrip("/") + "/ingest"
    fronteira = uuid.uuid4().hex
    partes = []
    for nome, valor in (
        ("destino", DESTINO),
        ("substituir", "true"),
        ("teto", "100"),
        ("simular", "true" if simular else "false"),
    ):
        partes.append(
            (
                f'--{fronteira}\r\nContent-Disposition: form-data; name="{nome}"'
                f"\r\n\r\n{valor}\r\n"
            ).encode()
        )
    partes.append(
        (
            f'--{fronteira}\r\nContent-Disposition: form-data; name="arquivos"; '
            f'filename="{arq.name}"\r\nContent-Type: text/markdown\r\n\r\n'
        ).encode()
    )
    partes.append(arq.read_bytes() + b"\r\n")
    partes.append(f"--{fronteira}--\r\n".encode())
    req = urllib.request.Request(
        url,
        data=b"".join(partes),
        method="POST",
        headers={
            "x-hub-token": os.environ["HUB_API_TOKEN"],
            "Content-Type": f"multipart/form-data; boundary={fronteira}",
            **UA,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            codigo, corpo = r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        codigo, corpo = exc.code, exc.read().decode("utf-8", "replace")
    log(f"API /ingest {arq.name} -> HTTP {codigo}\n{corpo}")
    if codigo != 200:
        return False
    acoes = json.loads(corpo).get("acoes", [])
    return all(a.get("tipo") in ("enviar", "substituir", "existente") for a in acoes)


def enviar(simular: bool) -> None:
    vols = ler_json(VOLUMES)
    pendentes = [
        k for k, v in sorted(vols.items(), key=lambda kv: int(kv[0])) if not v.get("enviado")
    ]
    if not pendentes:
        log("Nada pendente para enviar ao NotebookLM.")
        return
    if not os.environ.get("HUB_API_TOKEN"):
        log("ERRO: HUB_API_TOKEN ausente; o acervo só envia pela API do hub.")
        sys.exit(2)
    falhou = False
    for k in pendentes:
        ok = enviar_api(PASTA_VOL / vols[k]["arquivo"], simular)
        if ok and not simular:
            vols[k]["enviado"] = True
            gravar_json(VOLUMES, vols)
        falhou |= not ok
    if falhou:
        sys.exit(3)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--enviar", action="store_true", help="enviar/substituir no NotebookLM")
    ap.add_argument("--simular", action="store_true", help="com --enviar: só mostra, não envia")
    a = ap.parse_args()
    try:
        capturar()
    except Exception as exc:  # noqa: BLE001
        log(f"ERRO na captura: {exc!r}")
        sys.exit(1)
    if a.enviar:
        enviar(a.simular)


if __name__ == "__main__":
    main()
