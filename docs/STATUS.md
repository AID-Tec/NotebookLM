# STATUS — NOTEBOOKLM

> Ler no início da sessão; atualizar no fim.

**Atualizado em:** 2026-12-08

## Estado atual

- **Produção funcionando**: `https://notebooklm-hub.onrender.com` responde
  `/health`, `/notebooks`, `/auth/check` e `/ask` com a conta dedicada
  `notebooklmtoolagent@gmail.com` e devolve citações.
- **Deploy automático**: app do GitHub instalado em `AID-Tec`; push na `main`
  gera deploy (`trigger=new_commit`), testado e `live`.
- **Keep-alive**: `keepalive.yml` a cada 10 min em `/health`.
- **Vigia de credencial**: `vigia-credencial.yml` a cada 6h em `/auth/check`;
  sessão inválida faz o job falhar e o GitHub avisa o dono.
- **Credencial persistida no Neon** (projeto `NotebookLM`): semeada no boot,
  restaurada após restart (comprovado: `credencial restaurada do banco`) e
  regravada quando o Google rotaciona cookies.
- **F1 concluída e validada em produção**: `hub sources` listou **44 fontes**
  (6 vagas) e `POST /ingest` enviou um arquivo de teste em **9s**, que apareceu
  como `READY`; o reenvio do mesmo arquivo voltou `existente: mesmo conteúdo já
  enviado`; o arquivo foi removido e o notebook voltou a 44/50.
- **F2 concluída**: servidor MCP (`hub mcp`, stdio) expõe `catalogo`, `consultar`,
  `fontes` e `ingerir`; fala só com a API HTTP. Registrado no `opencode.json` do
  projeto, conectado ao vivo. Validado nesta sessão pelo próprio agente:
  `catalogo` (1 notebook), `fontes` (44/50) e `consultar` com **34 citações**.
- `GET /notebooks?online=true` lista o que a conta enxerga (inclusive notebooks
  recém-compartilhados), para descobrir o ID sem usar a credencial do PC.
- **Notebook de suporte registrado e validado**: "Isa. Transformando sua dívida
  em solução." (`f7be0876…`) atende o destino `SuporteIsa` como **viewer** — 34/50
  fontes; pergunta real via MCP voltou com **15 citações**.
- **Interface web entregue**: página em `/` (mobile-first) com escolha de
  destino, resposta e citações; login por chave na versão hospedada e proxy
  local (`scripts/ui_local.py`) para abrir no celular pela Tailscale sem chave.
- `/ask` devolve também campos planos `ok`, `resposta`, `citacoes` e `erro` —
  é o que o AppSheet consegue mapear no Return Value (ver README).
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

## Pendências

- **Testar o envio local** (`hub ingest` no PC): o fluxo pela API está validado;
  o comando local usa a mesma lógica, mas só pode rodar com credencial recém-
  logada no PC, para não derrubar a sessão da nuvem.
- O re-login no Google continua humano por desenho; a automação cobre detecção
  (e-mail) e continuidade da sessão (persistência + rotação).
- Serviço n8n segue no ar sem uso, mantido acordado por um cron do cron-job.org.

## Próximos passos

1. Se quiser enviar documentos ao notebook de suporte, dar **Editora** à conta
   dedicada e usar `hub ingest --destino SuporteIsa`.
2. Configurar o MCP em outros agentes/máquinas (neste projeto já está pronto).
3. Portal multi-tenant (F4) por último.
