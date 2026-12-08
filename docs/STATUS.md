# STATUS — NOTEBOOKLM

> Ler no início da sessão; atualizar no fim.

**Atualizado em:** 2026-12-08

## Estado atual

- F0 verde no PC: `notebooklm list` mostrou o notebook público de teste, `hub ask`
  devolveu resposta citada e `usage` respondeu. Conta dedicada
  `notebooklmtoolagent@gmail.com` funcionando naquele momento.
- Hub implementado: registro `notebooks.yaml` (destinos M:N), roteador com
  isolamento de falhas (fan-out até 3 notebooks), adaptador `notebooklm-py`,
  CLI `hub notebooks|ask|doctor` e API HTTP (`/health`, `/notebooks`, `/ask`).
- Testes: 15 passando. `ruff check src` limpo.
- Repositório publicado: `https://github.com/AID-Tec/NotebookLM` (público),
  branch `main`, deploy key com escrita no PC.
- Serviço no Render free criado (`notebooklm-hub`, Oregon) e no ar em
  `https://notebooklm-hub.onrender.com`; `/health` responde 200.

## Achado que muda a arquitetura

A credencial do NotebookLM é **presa à origem de rede**. Evidência:

1. Com o token exportado, o Render serviu `Authentication expired or invalid`
   (`notebook.google.com` devolveu página deslogada).
2. Pouco depois, a **mesma sessão no PC também caiu** — o Google revogou os
   cookies ao ver o token usado de outro IP.
3. `notebooklm auth refresh` no PC: `perform_oauth rejected the master token`.

Conclusão: não dá para hospedar o motor em Render free (IP de datacenter
compartilhado). O hub precisa rodar na mesma máquina/rede onde o login é feito.

## Bloqueio

- Sessão inválida: é preciso refazer o login com navegador (`Login.bat`, Edge)
  na conta dedicada. O master token antigo morreu e não há como reemiti-lo sem
  esse passo.
- `AGENTS.md` ainda tem campos indefinidos (tipo, escopo, usuários, dados,
  autonomia, rotinas) e exige commit próprio.

## Próximos passos

1. Refazer o login no PC e confirmar `auth check --test` + `hub doctor --online`.
2. Rodar o hub local e publicar por Tailscale Funnel (saída de rede = IP do PC),
   em vez de Render.
3. Rotacionar `HUB_API_TOKEN` (o valor atual apareceu em saída de terminal) e
   limpar as credenciais mortas do Render.
4. F1: ingestão de documentos locais nos notebooks, respeitando o teto de 50
   fontes por notebook.
