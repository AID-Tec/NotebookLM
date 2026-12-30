"""Rotina diaria: Resolucoes do CGIBS -> UM documento acumulado para o NotebookLM.

Como funciona (simples):
1. Le https://cgibs.gov.br/resolucoes e pega cada resolucao (titulo, ementa, data, PDF).
2. Compara com o que ja foi capturado (estado.json). So baixa o que e novo.
3. Junta tudo num UNICO documento: volumes/CGIBS-Resolucoes-Vol01.md.
   - Novidade entra no mesmo documento (o nome nao muda).
   - No NotebookLM, a versao nova SUBSTITUI a antiga: continua ocupando 1 fonte.
   - So quando o volume chegar perto do limite do NotebookLM (500 mil palavras
     por fonte) abre o Vol02. A margem de seguranca e 400 mil palavras (80%).
4. Com --enviar, manda ao NotebookLM pelo hub (D:\\AIDSoluções\\tools\\NotebookLM),
   usando `hub ingest --substituir`. Nada e alterado no projeto do hub.

Uso:
  python cgibs_resolucoes.py                      # so captura e atualiza o documento
  python cgibs_resolucoes.py --enviar             # captura e envia/substitui no NotebookLM
  python cgibs_resolucoes.py --enviar --simular   # mostra o que enviaria
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

import fitz  # PyMuPDF

BASE = "https://cgibs.gov.br"
URL = f"{BASE}/resolucoes"
PASTA = Path(__file__).resolve().parent
ESTADO = PASTA / "estado.json"        # o que ja foi capturado (por link do PDF)
VOLUMES = PASTA / "volumes.json"      # controle de cada volume (palavras, enviado)
PASTA_VOL = PASTA / "volumes"
TEXTOS = PASTA / "textos"             # texto extraido de cada PDF
PDFS = PASTA / "pdfs"
LOG = PASTA / "execucoes.log"
HUB = Path(r"D:\AIDSoluções\tools\NotebookLM\.venv\Scripts\hub.exe")
HUB_API_PADRAO = "https://notebooklm-hub-production.up.railway.app"
DESTINO = os.environ.get("HUB_DESTINO", "reforma-tributaria")
SALVAR_PDFS = os.environ.get("CGIBS_SALVAR_PDFS", "1") != "0"  # no GitHub: 0 (repo leve)
UA = {"User-Agent": "Mozilla/5.0 (rotina-resolucoes-cgibs)"}

# Limite oficial do NotebookLM por fonte: 500.000 palavras (ou 200 MB).
LIMITE_PALAVRAS = 500_000
MARGEM = 0.80                         # quebra ao passar de 80% (400 mil palavras)
LIMITE_MB = 200


def log(msg: str) -> None:
    linha = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {msg}"
    print(linha)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(linha + "\n")


def ler_json(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def gravar_json(p: Path, dados: dict) -> None:
    p.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")


def baixar(url: str) -> bytes:
    for tentativa in range(1, 4):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except OSError:
            if tentativa == 3:
                raise
            time.sleep(10 * tentativa)
    raise RuntimeError("inalcancavel")


def limpar(texto: str) -> str:
    texto = re.sub(r"<[^>]+>", " ", texto)
    return re.sub(r"\s+", " ", html.unescape(texto)).strip()


def ler_lista() -> list[dict]:
    """Extrai as resolucoes da pagina (cada uma num bloco 'accordion')."""
    bruto = baixar(URL)
    try:
        pagina = bruto.decode("utf-8")
    except UnicodeDecodeError:
        pagina = bruto.decode("cp1252", errors="replace")
    pagina = re.sub(r"<script.*?</script>|<style.*?</style>", "", pagina, flags=re.S)
    itens: list[dict] = []
    vistos: set[str] = set()
    for bloco in re.split(r'class="panel-group accordion"', pagina)[1:]:
        m = re.search(
            r'href="(/upload/arquivos/[^"]+\.pdf)"[^>]*>(.*?)</a>', bloco, flags=re.I | re.S
        )
        if not m:
            continue
        link = BASE + m.group(1)
        if link in vistos:
            continue
        vistos.add(link)
        corpo = bloco[m.end():]
        cab = re.search(r'class="panel-title"[^>]*>(.*?)</(?:h\d|p)>', bloco, flags=re.S)
        titulo = (limpar(cab.group(1)) if cab else "") or limpar(m.group(2)) or Path(link).stem
        em = re.search(r"<strong>(.*?)</strong>", corpo, flags=re.S)
        pub = re.search(
            r"Publicada e disponibilizada no site do CGIBS em\D*(\d{2}/\d{2}/\d{4})", limpar(corpo)
        )
        itens.append({"titulo": titulo, "ementa": limpar(em.group(1)) if em else "",
                      "publicada": pub.group(1) if pub else "", "pdf": link})
    if not itens:
        raise RuntimeError("Nenhuma resolucao encontrada: o site pode ter mudado de layout.")
    return itens


def texto_pdf(dados: bytes) -> str:
    with fitz.open(stream=dados, filetype="pdf") as doc:
        texto = "\n".join(p.get_text() for p in doc)
    texto = re.sub(r"[ \t]+\n", "\n", texto)
    return re.sub(r"\n{3,}", "\n\n", texto).strip()


def nome_volume(n: int) -> str:
    return f"CGIBS-Resolucoes-Vol{n:02d}.md"


def secao(it: dict) -> str:
    texto = (TEXTOS / f"{it['sha256']}.txt").read_text(encoding="utf-8")
    return "\n".join([
        "---", "",
        f"## {it['titulo']}", "",
        f"- **Ementa:** {it['ementa'] or '—'}",
        f"- **Publicada no site em:** {it['publicada'] or '—'}",
        f"- **PDF original:** {it['pdf']}",
        "", "### Texto integral", "",
        texto or "(PDF sem texto extraível — pode ser imagem escaneada)", "",
    ])


def palavras(texto: str) -> int:
    return len(texto.split())


def montar_volume(n: int, itens: list[dict]) -> str:
    cab = [
        f"# Resoluções do CGIBS — Volume {n:02d}",
        "",
        f"Fonte: {URL}",
        f"Atualizado em {dt.datetime.now():%d/%m/%Y %H:%M}. "
        f"Contém {len(itens)} resolução(ões), sem repetição.",
        "",
        "## Índice",
        "",
    ]
    cab += [f"- {i['titulo']}" + (f" (publicada em {i['publicada']})" if i["publicada"] else "")
            for i in itens]
    return "\n".join(cab) + "\n\n" + "\n".join(secao(i) for i in itens)


def capturar() -> bool:
    """Captura novidades e reescreve o volume atual. Devolve True se mudou algo."""
    estado = ler_json(ESTADO)
    vols = ler_json(VOLUMES)
    itens = ler_lista()
    log(f"Site lido: {len(itens)} resolucoes listadas; {len(estado)} ja capturadas.")

    novos = []
    shas = {v.get("sha256") for v in estado.values()}
    for it in itens:
        if it["pdf"] in estado:
            continue  # ja capturada
        dados = baixar(it["pdf"])
        sha = hashlib.sha256(dados).hexdigest()
        if sha in shas:  # mesmo PDF com outro link: registra, mas nao duplica
            estado[it["pdf"]] = {**it, "sha256": sha, "obs": "duplicado de outro link",
                                 "capturado_em": dt.date.today().isoformat()}
            continue
        shas.add(sha)
        TEXTOS.mkdir(exist_ok=True)
        if SALVAR_PDFS:
            PDFS.mkdir(exist_ok=True)
            (PDFS / re.sub(r"[^\w.-]", "_", it["pdf"].rsplit("/", 1)[-1])[:150]).write_bytes(dados)
        (TEXTOS / f"{sha}.txt").write_text(texto_pdf(dados), encoding="utf-8")
        novos.append({**it, "sha256": sha, "capturado_em": dt.date.today().isoformat()})

    if not novos:
        gravar_json(ESTADO, estado)
        log("Sem novidades.")
        return False

    # Volume atual = o de maior numero. Cabe a novidade? Senao abre o proximo.
    atual = max((int(k) for k in vols), default=1)
    teto = int(LIMITE_PALAVRAS * MARGEM)
    for it in novos:
        do_vol = [v for v in estado.values() if v.get("volume") == atual]
        tentativa = montar_volume(atual, do_vol + [it])
        grande = (
            palavras(tentativa) > teto
            or len(tentativa.encode()) > LIMITE_MB * MARGEM * 1024 ** 2
        )
        if grande and do_vol:
            log(
                f"Volume {atual:02d} perto do limite "
                f"({palavras(montar_volume(atual, do_vol))} palavras). "
                f"Abrindo volume {atual + 1:02d}."
            )
            atual += 1
        it["volume"] = atual
        estado[it["pdf"]] = it

    PASTA_VOL.mkdir(exist_ok=True)
    for n in sorted({i["volume"] for i in novos}):
        do_vol = [v for v in estado.values() if v.get("volume") == n]
        conteudo = montar_volume(n, do_vol)
        (PASTA_VOL / nome_volume(n)).write_text(conteudo, encoding="utf-8")
        vols[str(n)] = {"arquivo": nome_volume(n), "resolucoes": len(do_vol),
                        "palavras": palavras(conteudo), "enviado": False,
                        "atualizado_em": dt.datetime.now().isoformat(timespec="seconds")}
        log(
            f"{nome_volume(n)} atualizado: {len(do_vol)} resolucoes, "
            f"{vols[str(n)]['palavras']} palavras "
            f"({vols[str(n)]['palavras'] * 100 // LIMITE_PALAVRAS}% do limite)."
        )
    gravar_json(ESTADO, estado)
    gravar_json(VOLUMES, vols)
    return True


def enviar_api(arq: Path, simular: bool) -> bool:
    """Envia pela API do hub na nuvem (POST /ingest). Usado no GitHub Actions."""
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
    req = urllib.request.Request(url, data=b"".join(partes), method="POST", headers={
        "x-hub-token": os.environ["HUB_API_TOKEN"],
        "Content-Type": f"multipart/form-data; boundary={fronteira}", **UA})
    try:
        # O Render gratuito pode estar "dormindo": o 1o acesso demora.
        with urllib.request.urlopen(req, timeout=300) as r:
            codigo, corpo = r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        codigo, corpo = e.code, e.read().decode("utf-8", "replace")
    log(f"API /ingest {arq.name} -> HTTP {codigo}\n{corpo}")
    if codigo != 200:
        return False
    acoes = json.loads(corpo).get("acoes", [])
    # "limite" = notebook sem vagas: nao conta como enviado.
    return all(a.get("tipo") in ("enviar", "substituir", "existente") for a in acoes)


def enviar(simular: bool) -> None:
    """Envia (ou substitui) no NotebookLM os volumes que mudaram e ainda nao subiram.

    Com HUB_API_TOKEN no ambiente usa a API na nuvem; senao, o hub local.
    """
    vols = ler_json(VOLUMES)
    pendentes = [
        k for k, v in sorted(vols.items(), key=lambda kv: int(kv[0])) if not v.get("enviado")
    ]
    if not pendentes:
        log("Nada pendente para enviar ao NotebookLM.")
        return
    if os.environ.get("HUB_API_TOKEN"):
        falhou = False
        for k in pendentes:
            ok = enviar_api(PASTA_VOL / vols[k]["arquivo"], simular)
            if ok and not simular:
                vols[k]["enviado"] = True
                gravar_json(VOLUMES, vols)
            falhou |= not ok
        if falhou:
            sys.exit(3)  # faz o GitHub Actions marcar a execucao como falha (e avisar)
        return
    if not HUB.exists():
        log(f"ERRO: hub nao encontrado em {HUB}")
        sys.exit(2)
    for k in pendentes:
        arq = PASTA_VOL / vols[k]["arquivo"]
        cmd = [str(HUB), "ingest", str(arq), "--destino", DESTINO, "--substituir"]
        if simular:
            cmd.append("--dry-run")
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           cwd=HUB.parents[2])
        log(f"hub ingest {arq.name} -> codigo {r.returncode}\n{r.stdout}{r.stderr}")
        if r.returncode == 0 and not simular:
            vols[k]["enviado"] = True
            gravar_json(VOLUMES, vols)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--enviar", action="store_true", help="enviar/substituir no NotebookLM")
    ap.add_argument("--simular", action="store_true", help="com --enviar: so mostra, nao envia")
    a = ap.parse_args()
    try:
        capturar()
    except Exception as e:  # noqa: BLE001
        log(f"ERRO na captura: {e!r}")
        sys.exit(1)
    if a.enviar:
        enviar(a.simular)


if __name__ == "__main__":
    main()
