# CHANGELOG — NOTEBOOKLM

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/).
Datas em `AAAA-MM-DD`.

## [Não versionado]

### Corrigido

- A sessão renovada pelo Google não é mais trocada pela credencial original a cada
  pedido nem a cada reinício.
- Durante o deploy, a instância antiga não apaga mais a credencial nova no banco.

### Alterado

- O hub passou do Render para o Railway; `keepalive.yml` não roda mais sozinho.

### Adicionado

- `Dockerfile`: montagem do serviço no Railway (o montador padrão perdia o `uvicorn`).
- `HUB_DORME=1`: renova a sessão só ao acordar, para o serviço poder dormir no Railway.
- Renovação da sessão ao iniciar e a cada 10 min.
- Login de reserva opcional (`NOTEBOOKLM_MASTER_TOKEN_B64`) e `POST /auth/recriar` para prová-lo.
- Interface web em `/` (mobile-first): destinos, pergunta, resposta com citações
  e aviso de fontes/vagas. Login por chave na versão hospedada.
- `scripts/ui_local.py`: interface local com o token injetado no repasse, para
  abrir no celular pela Tailscale sem carregar segredo no aparelho.
- `hub sources --destino|--notebook`: lista fontes já presentes e vagas até o teto.
- `hub ingest`: envia arquivos e pastas distribuindo entre os notebooks do
  destino, sem reenviar o que já existe e respeitando o teto de 50.
- Deduplicação por título normalizado e por SHA-256 (`dados/ingest_manifest.json`).
- `--dry-run`, `--substituir`, `--teto`, `--timeout` e `--json` na ingestão.
- `GET /sources` e `POST /ingest` (multipart) na API, com manifesto no Postgres.
- `GET /notebooks?online=true`: lista o que a conta do NotebookLM enxerga.
- `DELETE /sources/{notebook_id}/{source_id}` para remover envio errado.
- Servidor MCP (`hub mcp`, `hub mcp --listar`) com as ferramentas `catalogo`,
  `consultar`, `fontes` e `ingerir`, falando só com a API HTTP. No PC, o token
  sai de `dados/hub_api_token.txt`; o `opencode.json` do projeto registra o
  servidor sem segredo.
- `scripts/smoke_mcp.py`: cliente MCP por stdio para teste de fumaça.
- `.env.example` com os nomes das variáveis (sem valores).
- `/auth/check` na API: valida a sessão do NotebookLM sem gastar cota de resposta.
- Persistência da credencial rotacionada no Postgres (Neon), com restauração no boot.
- Workflows `keepalive.yml` (10 min) e `vigia-credencial.yml` (6h) no GitHub Actions.
- `docs/STATUS.md`, `docs/DECISOES.md`, `docs/COMANDOS.md` e `AGENTS.md` completos.
- `/ask` devolve também campos planos `ok`, `resposta`, `citacoes` (texto) e
  `erro`, para integrações que não navegam array (AppSheet).
- Rotina `CGIBS/` + workflow `.github/workflows/cgibs-resolucoes.yml`: captura as
  resoluções do CGIBS, remonta um volume único e envia ao notebook Reforma
  Tributária com `substituir=true`, duas vezes ao dia (08:00 e 16:00 de
  Brasília), sem disparo local.
- Primeiro envio real do `CGIBS-Resolucoes-Vol01.md` ao notebook Reforma
  Tributária em 2026-12-10: fonte `f7fb8402-1703-4e2e-88a4-0581ab42d9e8`,
  estado `READY`; notebook com 46/50 fontes.
- `CGIBS/cgibs_acervo.py`: captura as seis seções restantes do CGIBS
  (`regulamentos`, `portarias`, `portarias-direx`, `portarias-conjuntas`,
  `atos-conjuntos`, `atos-tecnicos-conjuntos`) e remonta um volume consolidado
  de até 400 mil palavras, com deduplicação por SHA-256 entre seções.
- Envio real do `CGIBS-Legislacao-Vol01.md` (47 documentos, 195.358 palavras)
  em 2026-12-10: fonte `389e8b32-454e-4ee1-be5a-9fa47aff33c7`, `READY`.
- O workflow CGIBS passou a rodar as duas frentes (resoluções + acervo) em
  sequência, com `teto=100`.
- Sessão da nuvem renovada a partir da sessão local e aplicada no Render;
  `/auth/check` voltou a responder `status: ok`.
- Commit do robô com `[skip render]` para não redeployar o hub a cada execução.
- `CGIBS/execucoes.log` e `CGIBS/acervo/execucoes.log` versionados por exceção
  no `.gitignore`.

### Alterado

- O disparo oficial da rotina CGIBS passa a ser o GitHub Actions; a tarefa
  local do Windows será desativada.
- `CGIBS/LEIAME.md` e `CGIBS/OPENCODE.md` reescritos para as duas frentes
  (resoluções + acervo), o teto de 100 fontes e a cobertura de todas as seções.
- `HUB_SOURCE_LIMIT=100` no Render e `teto=100` nas chamadas de ingestão.
- `CGIBS/cgibs_resolucoes.py` e `CGIBS/cgibs_acervo.py` limpos para o `ruff`
  (`E501`, `F841`, `I001`).
- `HUB_API_TOKEN` e senha do Neon rotacionados; `DATABASE_URL` atualizada no
  Render.

- `notebooks.yaml` agora registra o notebook de suporte
  ("Isa. Transformando sua dívida em solução.") no destino `SuporteIsa`.
- `Login.bat` deixou de usar `--master-token`.
- `scripts/export_cloud_credentials.py` exporta só cookies por padrão e imprime
  o `NOTEBOOKLM_AUTH_VERSAO` para o operador.
- Deploy passou a ser automático pelo app do GitHub no Render.

### Corrigido

- `UnicodeEncodeError` no console do Windows (cp1252) ao imprimir respostas com emoji.
- Sessão revogada ao usar o master token na nuvem: a nuvem recebe apenas cookies.
- `AuthError` do `notebooklm-py` agora tem handler global na API e vira HTTP
  **503** com `status: invalida` em qualquer rota; antes o `/ingest` devolvia
  `500 Internal Server Error` sem detalhe quando a sessão expirava.
- Credencial da nuvem renovada em 2026-12-16 a partir da sessão local
  (`NOTEBOOKLM_AUTH_VERSAO=2026-12-16T20:28:42Z`) e volume do acervo
  substituído com 53 documentos.

### Removido

- Rascunho `CGIBS/github-actions/cgibs-resolucoes.yml` (untracked); o workflow
  oficial é `.github/workflows/cgibs-resolucoes.yml`.

## [0.1.0] — 2026-12-08

### Alterado

- O hub passou do Render para o Railway; `keepalive.yml` não roda mais sozinho.

### Adicionado

- Registro versionado `notebooks.yaml` com destinos M:N.
- CLI `hub notebooks|ask|doctor`, com fan-out por destino e citações.
- API HTTP FastAPI com `x-hub-token` em `/notebooks` e `/ask`.
- Adaptador `notebooklm-py` 0.8.7 e testes com motor falso.
