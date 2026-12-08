# DECISOES — NOTEBOOKLM

> Registro append-only: decisão nova = linha nova no fim. Decisões antigas nunca
> são editadas.

| Data | Decisão | Motivo |
| --- | --- | --- |
| 2026-12-08 | Padrão `bittencourtthulio/expxdev` lido uma única vez e destilado em `docs/PADRAO.md`; a partir de agora não reler o repositório | Primeira execução, item 2 do `AGENTS.md` |
| 2026-12-08 | Marketplace de squads consultado (`/api/squads?q=notebook` → 0 resultados; `/browse` não lista nada de NotebookLM). Nenhum squad cobre a necessidade; o projeto não reutiliza squad | Item 3 do `AGENTS.md`; evitar construir sobre material sem aderência |
| 2026-12-08 | Motor candidato: `teng-lin/notebooklm-py` (MIT, ~20,5k estrelas, Python 3.10–3.15, CLI + API + servidor MCP). Risco aceito e documentado: usa APIs internas e não oficiais do Google, que podem mudar sem aviso | É a implementação madura que cobre fontes, chat, artefatos e download; reescrever isso do zero violaria "reaproveitar antes de construir". Aprovação da stack fica pendente da entrevista |
| 2026-12-08 | `expx_tool` do frontmatter expx-schema fica restrito a artefatos de `sprintx`/`runx`/`buildx`. `STATUS.md`, `DECISOES.md`, `COMANDOS.md` e `PADRAO.md` são Markdown puro, no formato dos projetos Ap7TV, TranscriSon e monitordfe | O contrato expx-schema v1 aceita apenas esses três valores em `expx_tool`; forçar frontmatter nesses arquivos seria invenção fora do padrão |
| 2026-12-08 | Entrega 1 = biblioteca + CLI + MCP; portal multi-tenant com login entra na F4. O MVP valida com um destino de suporte, mas a arquitetura serve a qualquer destino | Resposta do dono à entrevista: usar para tudo o que for possível, validando primeiro com suporte |
| 2026-12-08 | Conta Google dedicada `notebooklmtoolagent@gmail.com`; começa com permissão **Visualizar** e recebe **Editar** apenas nos notebooks que forem receber documentos novos | Menor raio de dano: o master token não abre a conta pessoal do dono. Confirmado que o Visualizar lê e faz perguntas |
| 2026-12-08 | Hospedagem: Render free + Neon free (Postgres). Cold start de ~1 min aceito no MVP; Oracle Always Free fica como alternativa se o cold start incomodar | Escolha do dono; Render não tem disco persistente, por isso o banco sai do SQLite para o Neon |
| 2026-12-08 | Stack: Python 3.14.5 do sistema em `.venv` local, `notebooklm-py` 0.8.7, FastAPI + Uvicorn, SDK `mcp`, Typer, Postgres/Neon com `psycopg` e SQL puro, Jinja2 + HTMX no portal, pytest + ruff. Testes unitários ao lado do módulo e integração marcada | Ajuste do proposto: 3.14 é a versão instalada e está na faixa suportada (3.10–3.15); o resto segue a stack aprovada |
