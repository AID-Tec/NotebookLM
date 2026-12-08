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
- **F1 concluída (ingestão)**: `hub sources` lista fontes e vagas; `hub ingest`
  envia arquivos sem duplicar (título normalizado + manifesto SHA-256) e
  distribui entre os notebooks do destino até o teto de 50.
- Testes: 39 passando. `ruff check src` e `ruff check scripts` limpos.
- Repositório: `https://github.com/AID-Tec/NotebookLM` (público), branch `main`.
- `AGENTS.md` completo, com commit próprio.

## Regras que não podem ser quebradas

1. A nuvem recebe **só cookies** (`NOTEBOOKLM_AUTH_B64`), nunca o master token:
   o Google rejeita a reemissão de outro IP e revoga a sessão inteira.
2. Não usar a mesma credencial no PC e na nuvem ao mesmo tempo.
3. Ao subir credencial nova, atualizar também `NOTEBOOKLM_AUTH_VERSAO` — é o que
   faz o ambiente vencer o banco.
4. Para `hub ingest`, a conta precisa ser **Editora** no notebook de destino;
   os demais continuam **Visualizador**.

## Pendências

- **Validar a ingestão na conta real**: a CLI foi testada com motor falso e a
  fiação conferida, mas o teste ao vivo não pode rodar enquanto a credencial do
  PC estiver "gasta" pela nuvem. Na próxima rotação (`Login.bat`), rodar
  `hub sources` e um `hub ingest --dry-run`, depois um envio pequeno.
- Dar à conta dedicada permissão de **Editora** nos notebooks que vão receber
  documentos (hoje o notebook de teste é `viewer`).
- O re-login no Google continua humano por desenho; a automação cobre detecção
  (e-mail) e continuidade da sessão (persistência + rotação).
- Serviço n8n segue no ar sem uso, mantido acordado por um cron do cron-job.org.

## Próximos passos

1. Validar `hub sources` / `hub ingest` na conta real (após rotação de login).
2. F2: servidor MCP expondo `ask`, `sources` e `ingest` para agentes.
3. Registrar mais notebooks/destinos em `notebooks.yaml` (começar por suporte).
4. Portal multi-tenant (F4) depois do MCP.
