# Rotina: Resoluções do CGIBS → NotebookLM

O **GitHub Actions** é o único disparo. Ele roda duas vezes por dia, às **08:00 e
16:00 de Brasília** (11:00 e 19:00 UTC), e também pelo botão **Run workflow**.

O PC não dispara nada. A tarefa antiga do Windows (`CGIBS Resolucoes`) deve
ficar desativada para não rodar em paralelo.

## O que a rotina faz

1. Lê https://cgibs.gov.br/resolucoes.
2. Compara com `estado.json` e baixa só o que é novo.
3. Junta tudo em **um único documento**: `volumes/CGIBS-Resolucoes-Vol01.md`.
   - Novidade entra no mesmo documento, e o nome não muda.
   - No NotebookLM a versão nova **substitui** a antiga (`substituir=true`),
     então continua ocupando **1 fonte**.
4. Envia pela API do hub no Render (`POST /ingest`). O hub é quem tem a sessão
   válida do Google; o runner do GitHub só dispara.
5. Salva `estado.json`, `volumes.json`, o documento e o log no próprio
   repositório, com `[skip render]` para não redeployar o hub.

Limite do NotebookLM: 500 mil palavras (ou 200 MB) por fonte. Ao passar de
**400 mil palavras (80%)**, o script abre o `Vol02` sozinho. Hoje: Vol01 com 24
resoluções e cerca de 207 mil palavras (41%).

| Pasta/arquivo | O que é |
| --- | --- |
| `volumes/` | documento(s) para o NotebookLM |
| `volumes.json` | tamanho de cada volume e se já foi enviado |
| `estado.json` | memória do que já foi capturado |
| `textos/` | texto extraído de cada resolução; usado para remontar o volume |
| `pdfs/` | PDF original (só local; não vai para o git) |
| `execucoes.log` | histórico das execuções (versionado) |

## Comandos

No GitHub: **Actions → CGIBS Resolucoes → Run workflow**. Marque "Só simular"
para conferir o plano sem enviar.

No PC, só para teste local (não é o disparo oficial):

```powershell
.\rodar.bat                      # só captura
.\rodar.bat --enviar --simular   # mostra o que enviaria
.\rodar.bat --enviar             # captura e envia/substitui
```

## Segredo

O workflow usa o segredo `HUB_API_TOKEN` do repositório. Ele precisa ser o mesmo
token configurado no Render. Se o token for trocado, atualize os dois lados:
Render → Environment → `HUB_API_TOKEN` e GitHub → Settings → Secrets and
variables → Actions → `HUB_API_TOKEN`.
