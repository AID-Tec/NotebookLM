# STATUS — NOTEBOOKLM

> Ler no início da sessão; atualizar no fim.

**Atualizado em:** 2026-12-08

## Estado atual

- **Nuvem validada.** `https://notebooklm-hub.onrender.com` respondeu duas
  perguntas reais (HTTP 200 em 37s e 41s) com resposta e citações, usando a
  conta dedicada `notebooklmtoolagent@gmail.com`.
- Hub completo: registro `notebooks.yaml` (destinos M:N), roteador com
  isolamento de falhas (fan-out até 3 notebooks), adaptador `notebooklm-py`,
  CLI `hub notebooks|ask|doctor` e API HTTP (`/health`, `/notebooks`, `/ask`).
- Testes: 15 passando. `ruff check src` e `ruff check scripts` limpos.
- Repositório: `https://github.com/AID-Tec/NotebookLM` (público), branch `main`.
- Local também funciona (validado antes do teste na nuvem).

## Regra que evita o erro que custou uma sessão

O master token (`aas_et`) **não** pode ir para a nuvem: o Google rejeita a
reemissão de cookies a partir de outro IP e revoga a sessão inteira. A nuvem
recebe só cookies (`NOTEBOOKLM_AUTH_B64`). Não usar PC e nuvem ao mesmo tempo
com a mesma credencial.

## Pendências

- Rotacionar `HUB_API_TOKEN` (o valor atual apareceu em saída de terminal).
- `AGENTS.md` com campos indefinidos (tipo, escopo, usuários, dados, autonomia,
  rotinas) — mudança exige commit próprio.
- Auto-deploy do Render não dispara (app do GitHub não instalado no repo):
  publicar é manual.
- Cookies expiram um dia; refazer `Login.bat` + exportar + atualizar
  `NOTEBOOKLM_AUTH_B64` + deploy. Sem master token.

## Próximos passos

1. F1: ingestão de documentos locais nos notebooks, respeitando o teto de 50
   fontes por notebook e sem re-subir o que já existe.
2. Registro de mais notebooks e destinos em `notebooks.yaml` (começar por
   suporte).
3. Portal multi-tenant (F4) só depois da ingestão.
