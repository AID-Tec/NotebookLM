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
- Testes: 25 passando. `ruff check src` e `ruff check scripts` limpos.
- Repositório: `https://github.com/AID-Tec/NotebookLM` (público), branch `main`.

## Regras que não podem ser quebradas

1. A nuvem recebe **só cookies** (`NOTEBOOKLM_AUTH_B64`), nunca o master token:
   o Google rejeita a reemissão de outro IP e revoga a sessão inteira.
2. Não usar a mesma credencial no PC e na nuvem ao mesmo tempo.
3. Ao subir credencial nova, atualizar também `NOTEBOOKLM_AUTH_VERSAO` — é o que
   faz o ambiente vencer o banco.

## Pendências

- `AGENTS.md` com campos indefinidos (tipo, escopo, usuários, dados, autonomia,
  rotinas) — mudança exige commit próprio.
- O re-login no Google continua humano por desenho; a automação cobre detecção
  (e-mail) e continuidade da sessão (persistência + rotação).
- Serviço n8n segue no ar sem uso, mantido acordado por um cron do cron-job.org.

## Próximos passos

1. F1: ingestão de documentos nos notebooks, respeitando o teto de 50 fontes por
   notebook e sem re-subir o que já existe.
2. Registrar mais notebooks/destinos em `notebooks.yaml` (começar por suporte).
3. Portal multi-tenant (F4) depois da ingestão.
