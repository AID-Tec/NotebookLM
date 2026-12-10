# Rotina: CGIBS → NotebookLM

O **GitHub Actions** é o único disparo. Ele roda duas vezes por dia, às **08:00 e
16:00 de Brasília** (11:00 e 19:00 UTC), e também pelo botão **Run workflow**.

O PC não dispara nada. A tarefa antiga do Windows (`CGIBS Resolucoes`) deve
ficar desativada para não rodar em paralelo.

## O que a rotina faz

Cobre **todas as seções de publicações do CGIBS**, em duas frentes:

| Frente | Script | Seções | Documento |
| --- | --- | --- | --- |
| Resoluções | `cgibs_resolucoes.py` | `/resolucoes` | `volumes/CGIBS-Resolucoes-Vol01.md` |
| Acervo | `cgibs_acervo.py` | `/regulamentos`, `/portarias`, `/portarias-direx`, `/portarias-conjuntas`, `/atos-conjuntos`, `/atos-tecnicos-conjuntos` | `acervo/volumes/CGIBS-Legislacao-Vol01.md` |

1. Lê as páginas do CGIBS.
2. Compara com o `estado.json` de cada frente e baixa só o que é novo.
3. Junta tudo em um **documento único por frente**, com o nome fixo.
   - Novidade entra no mesmo documento, e o nome não muda.
   - No NotebookLM a versão nova **substitui** a antiga (`substituir=true`),
     então continua ocupando **1 fonte** por frente.
4. Envia pela API do hub no Render (`POST /ingest`). O hub é quem tem a sessão
   válida do Google; o runner do GitHub só dispara.
5. Salva estado, volumes, documentos e log no próprio repositório, com
   `[skip render]` para não redeployar o hub.

Limite do NotebookLM: 500 mil palavras (ou 200 MB) por fonte. Ao passar de
**400 mil palavras (80%)**, o script abre o volume seguinte sozinho. Hoje:

- `CGIBS-Resolucoes-Vol01.md`: 24 resoluções, 206.798 palavras (41%).
- `CGIBS-Legislacao-Vol01.md`: 47 documentos, 195.358 palavras (39%).

O notebook "Reforma Tributária" está com o teto de **100 fontes** (plano pago) e
usa **47**. As duas frentes ocupam só 2 fontes; o resto é acervo próprio.

## Frente Resoluções (`volumes/`)

| Pasta/arquivo | O que é |
| --- | --- |
| `volumes/` | documento para o NotebookLM |
| `volumes.json` | tamanho de cada volume e se já foi enviado |
| `estado.json` | memória do que já foi capturado |
| `textos/` | texto extraído de cada resolução; usado para remontar o volume |
| `pdfs/` | PDF original (só local; não vai para o git) |
| `execucoes.log` | histórico das execuções (versionado) |

## Frente Acervo (`acervo/`)

| Pasta/arquivo | O que é |
| --- | --- |
| `acervo/volumes/` | documento consolidado das seis seções |
| `acervo/volumes.json` | tamanho de cada volume e se já foi enviado |
| `acervo/estado.json` | memória do acervo (chave = seção + URL do PDF) |
| `acervo/textos/` | texto extraído de cada PDF, nomeado pelo SHA-256 |
| `acervo/execucoes.log` | histórico das execuções (versionado) |

## Comandos

No GitHub: **Actions → CGIBS Acervo → Run workflow**. Marque "Só simular" para
conferir o plano sem enviar.

No PC, só para teste local (não é o disparo oficial):

```powershell
C:\Python314\python.exe .\CGIBS\cgibs_resolucoes.py [--enviar] [--simular]
C:\Python314\python.exe .\CGIBS\cgibs_acervo.py     [--enviar] [--simular]
```

O `C:\Python314\python.exe` é necessário porque o `.venv` não tem o PyMuPDF.

## Segredo

O workflow usa o segredo `HUB_API_TOKEN` do repositório. Ele precisa ser o mesmo
token configurado no Render. Se o token for trocado, atualize os dois lados:
Render → Environment → `HUB_API_TOKEN` e GitHub → Settings → Secrets and
variables → Actions → `HUB_API_TOKEN`.
