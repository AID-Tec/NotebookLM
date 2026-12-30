# STATUS — NOTEBOOKLM

> Ler no início da sessão; atualizar no fim.

**Atualizado em:** 2026-12-29

## Estado atual

- **2026-12-29, sessão que caía sozinha**: corrigidos dois defeitos que faziam o hub
  voltar à credencial original (a cada pedido e a cada reinício). Agora ele renova a
  sessão ao iniciar e a cada 10 min (`renovar_sessao` em `api.py`). Não está provado
  que era a única causa: acompanhar o `vigia-credencial.yml` por alguns dias. Se
  ainda cair, avaliar o PC enviar a credencial renovada.
- **Credencial aplicada em 2026-12-29** (`NOTEBOOKLM_AUTH_VERSAO=2026-12-29T10:24:43Z`):
  `/auth/check` ok, manual do AnDesCOB trocado e 6 perguntas respondidas. Ela é cópia do
  `storage_state.json` do PC: não usar o CLI no PC com ela, porque duas cópias em uso ao
  mesmo tempo se derrubam. Para usar o PC, criar antes uma sessão própria
  (`notebooklm login --master-token-refresh`).
- **Login de reserva ligado em 2026-12-29** (decisão do dono): `NOTEBOOKLM_MASTER_TOKEN_B64`
  no Render, como o `notebooklm-py` recomenda para servidor. O motor recria a sessão
  sozinho quando ela vence. Provado em produção: `POST /auth/recriar` respondeu `ok` com
  3 notebooks. Ainda não aconteceu uma queda real para ver a recriação automática.
  Para cancelar a chave: remover o dispositivo na segurança da conta Google dedicada
  (trocar a senha não basta) e apagar a variável no Render.
- **Limite de horas do Render:** decidido em 2026-12-29 ficar no Render e testar. Se o
  serviço parar por falta de horas, seguir `docs/PLANO-RAILWAY.md`.
- **CobrancaAnDes** usa o hub na Ajuda (notebook AnDesCOB).
- **Não aumentar o keep-alive**: as 750 h grátis do Render são da conta inteira e
  outro serviço usa quase todas. Ao dormir, o hub guarda a sessão no banco e a renova
  quando acorda.
- `notebooklm auth check --test` no PC pode criar uma sessão nova pelo
  `master_token.json`: não serve para saber se a credencial da nuvem ainda vale.
- **Produção desde 2026-12-30**: `https://notebooklm-hub-production.up.railway.app` (Railway, teste de 30 dias; depois escolher o
  plano Free). Render suspenso por horas até 2027-01-01: mantê-lo suspenso, porque a
  sessão não pode rodar nos dois. Falta uma pergunta real pelo site da Cobrança.
- **Histórico (Render)**: `https://notebooklm-hub.onrender.com` respondia `/health`. A sessão
  da conta dedicada `notebooklmtoolagent@gmail.com` foi **renovada** a partir da
  sessão local válida e aplicada no Render em 2026-12-10, e de novo em
  2026-12-16 (`NOTEBOOKLM_AUTH_VERSAO=2026-12-16T20:28:42Z`); `/auth/check`
  responde `status: ok` com 2 notebooks.
- **Deploy automático**: app do GitHub instalado em `AID-Tec`; push na `main`
  gera deploy (`trigger=new_commit`).
- **Keep-alive**: `keepalive.yml` a cada 10 min em `/health`. O agendador do
  GitHub está instável em 2026 (só 3 execuções em 2 dias), então o horário não é
  garantido.
- **Vigia de credencial**: `vigia-credencial.yml` a cada 6h em `/auth/check`;
  sessão inválida faz o job falhar e o GitHub avisa o dono.
- **Credencial persistida no Neon** (projeto `NotebookLM`): semeada no boot,
  restaurada após restart e regravada quando o Google rotaciona cookies.
- **F1 concluída e validada em produção**: `hub sources` listou **44 fontes**
  (6 vagas) e `POST /ingest` enviou um arquivo de teste em **9s**, que apareceu
  como `READY`; o reenvio voltou `existente`; o arquivo foi removido e o notebook
  voltou a 44/50.
- **F2 concluída**: servidor MCP (`hub mcp`, stdio) com `catalogo`, `consultar`,
  `fontes` e `ingerir`; fala só com a API HTTP. Registrado no `opencode.json`.
- **Notebook de suporte** "Isa. Transformando sua dívida em solução."
  (`f7be0876…`) atende o destino `SuporteIsa` como **viewer** — 34/50 fontes.
- **Interface web** em `/` (mobile-first) com escolha de destino, resposta e
  citações; login por chave na versão hospedada e proxy local
  (`scripts/ui_local.py`) para o celular pela Tailscale.
- **Rotina CGIBS (publicações)**: duas frentes, cada uma ocupando **1 fonte** no
  notebook:
  - **Resoluções** (`/resolucoes`): 24 capturadas,
    `CGIBS/volumes/CGIBS-Resolucoes-Vol01.md` com **206.798 palavras** (41% do
    limite de 500 mil). Fonte `f7fb8402-1703-4e2e-88a4-0581ab42d9e8`, `READY`.
  - **Acervo** (`/regulamentos`, `/portarias`, `/portarias-direx`,
    `/portarias-conjuntas`, `/atos-conjuntos`, `/atos-tecnicos-conjuntos`): 53
    documentos em `CGIBS/acervo/volumes/CGIBS-Legislacao-Vol01.md` com **234.135
    palavras** (47%). Fonte `26e81b93-ea99-4a86-9a64-461b2d499c82`, `READY`.
  - Workflow `.github/workflows/cgibs-resolucoes.yml` (nome **CGIBS Acervo**):
    08:00 e 16:00 de Brasília (11:00 e 19:00 UTC), `workflow_dispatch` com opção
    de simular; roda os dois scripts em sequência.
  - Fluxo GitHub → Render (`POST /ingest`) → NotebookLM, com
    `substituir=true` e `teto=100`; o GitHub é só o agendador.
  - Commit do robô com `[skip render]` para não disparar deploy do hub.
- **Teto de fontes**: o notebook Reforma Tributária foi atualizado para o plano
  de **100 fontes**; `HUB_SOURCE_LIMIT=100` no Render e `teto=100` nas chamadas.
  Hoje: **53/100** (47 vagas) — o dono também adiciona fontes à mão.
- **Incidente de 2026-12-16**: a sessão do Google na nuvem expirou e o run
  agendado `49892791402` falhou (`/auth/check` 503; `/ingest` 500). A sessão
  local ainda valia: cookies exportados, `NOTEBOOKLM_AUTH_B64` e
  `NOTEBOOKLM_AUTH_VERSAO=2026-12-16T20:28:42Z` aplicados no Render e deploy
  feito. O run `49898805412` substituiu o volume com sucesso (53 documentos) e
  a fonte antiga `389e8b32…` virou `26e81b93…`. `/ingest` agora devolve **503**
  para sessão inválida (`AuthError`), não 500.
- **Workflow validado em 2026-12-10**: simulação `success` (run `48633620995`) e
  execução real `success` (run `48634860946`), rodando os dois scripts em
  sequência; o robô commitou `3fd2222` ("CGIBS: atualiza acervo ... [skip
  render]") na `main` e as duas fontes seguem `READY`.
- **Segredos rotacionados** em 2026-12-10: `HUB_API_TOKEN` (Render, segredo do
  GitHub e `dados/hub_api_token.txt`) e senha do Neon (`DATABASE_URL` no Render,
  deploy refeito).
- Testes: 72 passando. `ruff check src` e `ruff check scripts` limpos.
- Repositório: `https://github.com/AID-Tec/NotebookLM` (público), branch `main`.
- `AGENTS.md` completo, com commit próprio. Histórico do repositório limpo do
  arquivo que continha o token antigo (backup em `dados/`).

## Regras que não podem ser quebradas

1. O master token fica **só no cofre do Render e em `dados/` no PC**. Ele abre a conta
   Google dedicada inteira. (Até 2026-12-29 a regra era nunca enviá-lo à nuvem.)
2. Não usar a mesma credencial no PC e na nuvem ao mesmo tempo.
3. Ao subir credencial nova, atualizar também `NOTEBOOKLM_AUTH_VERSAO` — é o que
   faz o ambiente vencer o banco.
4. Para `hub ingest`, a conta precisa ser **Editora** no notebook de destino;
   os demais continuam **Visualizador**.
5. O disparo da rotina CGIBS é **só pelo GitHub**; a tarefa local do Windows
   não deve rodar em paralelo.

## Pendências

- O re-login no Google continua humano por desenho; a automação cobre detecção
  (e-mail) e continuidade da sessão (persistência + rotação).

## Próximos passos

1. Conferir se o CGIBS publicar uma seção nova: acrescentar em `SECOES` no
   `cgibs_acervo.py`.
2. Configurar o MCP em outros agentes/máquinas (neste projeto já está pronto).
3. Portal multi-tenant (F4) por último.
