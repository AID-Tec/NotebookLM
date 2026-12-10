# STATUS — NOTEBOOKLM

> Ler no início da sessão; atualizar no fim.

**Atualizado em:** 2026-12-10

## Estado atual

- **Produção**: `https://notebooklm-hub.onrender.com` responde `/health`. A sessão
  da conta dedicada `notebooklmtoolagent@gmail.com` foi **renovada** a partir da
  sessão local válida e aplicada no Render em 2026-12-10; `/auth/check` responde
  `status: ok` com 2 notebooks.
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
- **Rotina CGIBS (resoluções)**: 24 resoluções capturadas,
  `CGIBS/volumes/CGIBS-Resolucoes-Vol01.md` com **206.798 palavras** (41% do
  limite de 500 mil). O **primeiro envio real** foi concluído em 2026-12-10:
  fonte `f7fb8402-1703-4e2e-88a4-0581ab42d9e8`, estado `READY`; o notebook
  Reforma Tributária ficou com **46/50 fontes** (4 vagas).
  - Workflow `.github/workflows/cgibs-resolucoes.yml`: 08:00 e 16:00 de
    Brasília (11:00 e 19:00 UTC), `workflow_dispatch` com opção de simular.
  - Fluxo GitHub → Render (`POST /ingest`) → NotebookLM, com
    `substituir=true`; o GitHub é só o agendador.
  - Commit do robô com `[skip render]` para não disparar deploy do hub.
- Testes: 60 passando. `ruff check src` e `ruff check scripts` limpos.
- Repositório: `https://github.com/AID-Tec/NotebookLM` (público), branch `main`.
- `AGENTS.md` completo, com commit próprio. Histórico do repositório limpo do
  arquivo que continha o token antigo (backup em `dados/`).

## Regras que não podem ser quebradas

1. A nuvem recebe **só cookies** (`NOTEBOOKLM_AUTH_B64`), nunca o master token:
   o Google rejeita a reemissão de outro IP e revoga a sessão inteira.
2. Não usar a mesma credencial no PC e na nuvem ao mesmo tempo.
3. Ao subir credencial nova, atualizar também `NOTEBOOKLM_AUTH_VERSAO` — é o que
   faz o ambiente vencer o banco.
4. Para `hub ingest`, a conta precisa ser **Editora** no notebook de destino;
   os demais continuam **Visualizador**.
5. O disparo da rotina CGIBS é **só pelo GitHub**; a tarefa local do Windows
   não deve rodar em paralelo.

## Pendências

- **Publicar o workflow**: push na `main` e rodar primeiro com "Só simular".
  Depois confirmar que o commit do robô mantém `volumes.json` com
  `enviado: true`.
- **Desativar a tarefa local** `CGIBS Resolucoes` (o primeiro envio pelo hub já
  foi validado; falta confirmar o disparo pelo GitHub).
- **Rotacionar segredos expostos** na consulta ao Render: `HUB_API_TOKEN`
  (Render + segredo do GitHub + `dados/hub_api_token.txt`) e senha do Neon
  (`DATABASE_URL` no Render).
- **Roadmap CGIBS**: replicar a rotina para `regulamentos`, `portarias`,
  `portarias-direx`, `portarias-conjuntas`, `atos-conjuntos` e
  `atos-tecnicos-conjuntos`, cada uma com seu documento e `substituir=true`.
- O re-login no Google continua humano por desenho; a automação cobre detecção
  (e-mail) e continuidade da sessão (persistência + rotação).

## Próximos passos

1. Publicar o workflow e validar uma execução pelo GitHub.
2. Desativar a tarefa local e rotacionar os segredos.
3. Implementar as cinco varreduras seguintes do CGIBS.
4. Configurar o MCP em outros agentes/máquinas (neste projeto já está pronto).
5. Portal multi-tenant (F4) por último.
