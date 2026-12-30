# NOTEBOOKLM — hub de notebooks com respostas citadas

Cada notebook é um agente com uma finalidade definida pelo dono. O hub registra
os notebooks, mapeia qual atende cada destino e roteia a pergunta para o
designado, devolvendo a resposta com as citações — a persona e o tom vêm do
próprio notebook, não do hub.

> O teto de 50 fontes é **por notebook**, não por conta. O hub contorna o limite
> roteando entre notebooks e consolidando lotes novos — não "furando" o servidor
> do Google.

## Início rápido

```powershell
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
hub doctor --online
```

## Índice

| Seção | Responde |
| --- | --- |
| [Uso](#uso) | quais comandos existem e o que cada um faz |
| [Exemplo real](#exemplo-real) | como é uma resposta roteada com citações |
| [Servidor MCP](#servidor-mcp) | como um agente consome o hub |
| [Interface web](#interface-web) | como uma pessoa pergunta pelo navegador |
| [Arquitetura](#arquitetura) | onde fica cada peça e quem chama quem |
| [Registro](#registro-notebooksyaml) | como mapear notebooks para destinos |
| [Requisitos](#requisitos) | o que precisa estar instalado |
| [Problemas](#problemas-conhecidos) | sintoma → correção |
| [Segurança](#segurança-e-limites) | credencial, isolamento e limites |
| [Desenvolvimento](#desenvolvimento) | testes e convenções |

## Uso

| Comando | O que faz |
| --- | --- |
| `hub notebooks` | lista o registro local |
| `hub notebooks --online` | compara o registro com o que a conta enxerga |
| `hub ask --destino <rótulo> "pergunta"` | consulta em paralelo os notebooks do destino |
| `hub ask --notebook <id> "pergunta"` | consulta um notebook específico |
| `hub sources --destino <rótulo>` | lista as fontes e quantas vagas restam até o teto |
| `hub ingest <arquivo\|pasta> --destino <rótulo>` | envia documentos, sem duplicar e respeitando o teto |
| `hub mcp` | sobe o servidor MCP por stdio para agentes |
| `hub mcp --listar` | mostra as ferramentas MCP sem subir o servidor |
| `hub doctor` | valida registro e credencial local |
| `hub doctor --online` | testa a conta de verdade (rede) |

Opções de `ask`: `--limite N` (fan-out de 1 a 5, padrão 3) e `--json`.

## Ingestão de documentos

```powershell
# ver o que já existe e quanto cabe
hub sources --destino reforma-tributaria

# simular (não envia nada)
hub ingest .\dados\entrada --destino reforma-tributaria --dry-run

# enviar de verdade
hub ingest .\dados\entrada --destino reforma-tributaria

# trocar uma fonte cujo conteúdo mudou (mesmo nome)
hub ingest .\dados\entrada\norma.pdf --destino reforma-tributaria --substituir
```

Como o NotebookLM não tem deduplicação do lado do servidor, o hub controla:

1. **título normalizado** comparado com as fontes já presentes no notebook;
2. **SHA-256** de cada arquivo, guardado em `dados/ingest_manifest.json`, para
   reconhecer o mesmo conteúdo mesmo com nome diferente;
3. **teto de 50** conferido antes do envio; o que não cabe no primeiro notebook
   do destino transborda para o seguinte, na ordem do `notebooks.yaml`.

Formatos aceitos: `.pdf .txt .md .markdown .docx .epub .csv .pptx`. Arquivos com
o mesmo conteúdo são enviados uma vez só. Extensões fora da lista vão para o
relatório de ignorados, sem interromper o lote.

A mesma ingestão existe na API HTTP, para quando a credencial viva estiver na
nuvem: `POST /ingest` (multipart, campos `destino` ou `notebook`, `simular`,
`substituir`, `teto`) e `GET /sources` para conferir. O manifesto fica no
Postgres (Neon), então a deduplicação sobrevive a reinícios.

## Rotina CGIBS (notebook Reforma Tributária)

O workflow `.github/workflows/cgibs-resolucoes.yml` roda **duas vezes por dia**
(08:00 e 16:00 de Brasília) e também pelo botão *Run workflow*. Ele:

1. lê as resoluções em `https://cgibs.gov.br/resolucoes`;
2. baixa só o que é novo, guardando a memória em `CGIBS/estado.json`;
3. remonta `CGIBS/volumes/CGIBS-Resolucoes-Vol01.md` (uma fonte por volume);
4. envia ao destino `reforma-tributaria` pela API do hub com `substituir=true`;
5. commita estado, documento e log com `[skip render]`, sem redeployar o hub.

O GitHub é só o agendador: a sessão do Google fica no Railway, no banco. O
segredo `HUB_API_TOKEN` do repositório é o mesmo configurado no Railway.
Detalhes e solução de problemas: `CGIBS/LEIAME.md` e `CGIBS/OPENCODE.md`.

A mesma ideia será replicada, nesta ordem, para `regulamentos`, `portarias`,
`portarias-direx`, `portarias-conjuntas`, `atos-conjuntos` e
`atos-tecnicos-conjuntos` do CGIBS.

## Servidor MCP

Agentes conversam com o hub por um servidor **MCP** (`hub mcp`) que fala com a
API HTTP — nunca com o Google. A credencial do NotebookLM continua só na nuvem.

| Ferramenta | O que faz |
| --- | --- |
| `catalogo` | lista notebooks, papéis e destinos (mapa M:N) |
| `consultar` | pergunta a um destino ou notebook e devolve citações |
| `fontes` | lista o acervo e as vagas até o teto |
| `ingerir` | envia arquivos ou pastas locais, com `simular` e `substituir` |

```powershell
# ver as ferramentas (não sobe o servidor)
hub mcp --listar

# fumaça real: cliente MCP por stdio chama catalogo e fontes
.\.venv\Scripts\python.exe scripts\smoke_mcp.py
```

O servidor está registrado em `opencode.json` deste projeto. No PC ele lê o
token do cofre local (`dados/hub_api_token.txt`), então o cliente não carrega
segredo. Fora do PC, use `HUB_API_TOKEN` no ambiente (e `HUB_API_URL` se o hub
não for o do Railway).

Configuração equivalente:

```json
{
  "mcp": {
    "servers": {
      "notebooklm-hub": {
        "type": "local",
        "command": ["D:\\AIDSoluções\\tools\\NotebookLM\\.venv\\Scripts\\hub.exe", "mcp"]
      }
    }
  }
}
```


## Interface web

A mesma API serve uma página em `/` (mobile-first): escolha o destino, faça a
pergunta e receba a resposta com as citações. Funciona em qualquer navegador.

- **Hospedada**: `https://notebooklm-hub-production.up.railway.app/` pede a chave de acesso
  (a mesma da API, em `dados/hub_api_token.txt`). A chave fica só na aba.
- **No celular pela Tailscale**: o PC serve a página e injeta a chave no
  repasse, então o aparelho não guarda segredo:

```powershell
.\.venv\Scripts\python.exe scripts\ui_local.py --bind 100.115.133.109 --port 8787
# abrir http://100.115.133.109:8787/
```

O proxy local só repassa `/notebooks`, `/sources` e `/ask` para a nuvem; nada
do NotebookLM roda no PC.

## Exemplo real

```text
$ hub ask --destino reforma-tributaria "Quais são os principais temas?"
Pergunta: Quais são os principais temas?
Destino: reforma-tributaria (1 notebook(s))

== Reforma Tributária (45ff153b-515d-48c1-bc2d-98776bbeeabc) ==
1. Instituição do IVA Dual (CBS e IBS) e do Imposto Seletivo (IS) [1, 2]
2. Cronograma de transição gradual (2026 a 2033) [5-8]
...

Fontes citadas:
  [1] b308b459-... — Liderando a adequação no seu mercado...
  [2] 84ef769c-... — A reforma contempla também a criação do Imposto Seletivo...
```

Cada notebook responde no seu próprio bloco; uma falha em um não derruba os
demais (o comando sai com código 1 e lista as falhas).

## Integração por HTTP (AppSheet e afins)

`POST /ask` com o header `x-hub-token` e corpo
`{"pergunta": "...", "destino": "<rótulo>"}` (ou `"notebook": "<id>"`).

Além de `respostas[]`, a resposta traz campos **planos**, para plataformas que
não navegam array:

| Campo | Conteúdo |
| --- | --- |
| `ok` | `true` quando ao menos um notebook respondeu |
| `resposta` | texto da resposta (com o título do notebook quando há mais de um) |
| `citacoes` | uma citação por linha, `N) fonte — trecho` (trecho de até 200 caracteres) |
| `erro` | falhas no formato `título: motivo`; vazio quando tudo respondeu |

No AppSheet: webhook `POST` com corpo
`{"pergunta": <<[Pergunta]>>, "destino": "SuporteIsa"}` e o passo
**Return Value** mapeando `resposta`, `citacoes` e `erro` como `Text`. O destino
é comparado **exatamente** (maiúsculas contam).

## Arquitetura

| Arquivo | Papel |
| --- | --- |
| `src/notebooklm_hub/config.py` | caminhos do projeto e `NOTEBOOKLM_HOME` local |
| `src/notebooklm_hub/registry.py` | lê e valida `notebooks.yaml` |
| `src/notebooklm_hub/router.py` | destino → notebooks, fan-out e isolamento de falhas |
| `src/notebooklm_hub/ingest.py` | deduplicação, teto e distribuição dos documentos |
| `src/notebooklm_hub/engine.py` | adapta o `notebooklm-py` ao contrato do hub |
| `src/notebooklm_hub/api.py` | API HTTP (saúde, catálogo, pergunta e vigia da sessão) |
| `src/notebooklm_hub/db.py` | persiste a credencial rotacionada no Postgres |
| `src/notebooklm_hub/mcp_server.py` | ferramentas MCP (`catalogo`, `consultar`, `fontes`, `ingerir`) falando com a API |
| `src/notebooklm_hub/cli.py` | comandos `notebooks`, `ask`, `sources`, `ingest`, `mcp`, `doctor` |
| `notebooks.yaml` | mapa M:N entre notebooks e destinos (versionado, sem segredo) |

O motor usa `NotebookLMClient.from_storage()` uma vez por execução e reaproveita
a sessão em todo o fan-out. Nenhum teste unitário chama o Google.

## Registro (`notebooks.yaml`)

```yaml
notebooks:
  - id: 45ff153b-515d-48c1-bc2d-98776bbeeabc
    titulo: Reforma Tributária
    papel: viewer          # viewer lê e pergunta; editor também altera fontes
    destinos: [reforma-tributaria]
    tags: [tributos]
```

- O mesmo notebook pode atender a vários destinos.
- O mesmo destino pode reunir vários notebooks.
- `--limite` controla quantos notebooks entram no fan-out.

## Requisitos

- Python 3.11+ (validado em 3.14.5).
- `notebooklm-py` 0.8.7 com o extra `headless`.
- Conta Google **dedicada** (`notebooklmtoolagent@gmail.com`) com os notebooks
  compartilhados como **Visualizador**. Para `hub ingest`, a conta precisa ser
  **Editora** nos notebooks que vão receber documentos.
- Login único feito por `Login.bat`, que grava a credencial em
  `dados/notebooklm/` (fora do git).

## Problemas conhecidos

| Sintoma | Correção |
| --- | --- |
| `list` devolve 0 notebooks e o chat falha com "not found" | conta nova nunca abriu o app: abra `notebook.google.com` uma vez nessa conta e recarregue |
| notebook existe mas não aparece | confirme o compartilhamento com a conta dedicada e rode `hub notebooks --online` |
| `Playwright's bundled Chromium is not installed` | `Login.bat` já usa o Edge do sistema (`--browser msedge`) |
| `Missing required cookies: __Secure-1PSIDTS` | reexecute `Login.bat` (a sessão expirou) |

## Segurança e limites

- O master token dá acesso à **conta Google inteira**. Por isso a conta é
  dedicada, começa como **Visualizador** e o segredo fica só em `dados/` ou no
  cofre do host — nunca em log, git ou chat.
- Limite do plano gratuito: **50 fontes por notebook**, 100 notebooks. A
  ingestão distribui os documentos entre os notebooks do destino.
- A nuvem está conectada: `https://notebooklm-hub-production.up.railway.app` (Railway grátis +
  Postgres Neon). A credencial rotacionada é persistida no banco; o PC e a nuvem
  nunca usam a mesma sessão ao mesmo tempo.

## Desenvolvimento

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check src
```

Teste unitário fica ao lado do módulo (`*_test.py`), no padrão da área. Teste que
chama o Google é integração e não roda por padrão.

## Licença

MIT.
