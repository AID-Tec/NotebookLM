# [NOTEBOOKLM] — Project Rules
<!-- PT: NOTEBOOKLM — Regras do Projeto -->

Write everything below "PERMANENT RULES" into `D:\AIDSoluções\tools\NotebookLM\AGENTS.md`. In EVERY future session about this project, read AGENTS.md and `docs/STATUS.md` first and follow them strictly.
<!-- PT: Grave tudo abaixo de "REGRAS PERMANENTES" em AGENTS.md na pasta do projeto. Em TODA sessão futura sobre este projeto, leia primeiro o AGENTS.md e o docs/STATUS.md e siga rigorosamente. -->

Global rules (`~/.config/opencode/AGENTS.md`) also apply. This file wins on conflict. If a request conflicts with these rules, ask the owner for explicit authorization; never resolve it by violating them.
<!-- PT: As regras globais também valem. Este arquivo prevalece em conflito. Se um pedido conflitar com estas regras, peça autorização explícita ao dono; nunca resolva violando. -->

## PERMANENT RULES
<!-- PT: REGRAS PERMANENTES -->

### 1. Identity
<!-- PT: 1. Identidade -->
- Project name: **NOTEBOOKLM**. Use only this exact spelling in every file, folder, package, branch, commit and doc.
<!-- PT: Nome do projeto, com esta grafia exata, em todo arquivo, pasta, pacote, branch, commit e documento. -->
- **OBJECTIVE:** Usando o projeto dessa página do GItHub:https://github.com/teng-lin/notebooklm-py ou pesquisando outros projetos MIT do GItHUB, gostaria de realizar a integração com o NotebookLM, para fazer dele um agente de IA que basedo nas fontes de dados dele, possa ser agente de suporte, fonte de consulta, resumo de dados, enfim, servir para aquilo que ele já serve, mas para finalidades distintas dentro de contextos de projetos que eu tiver trabalhando. Ou seja, usar como agente interno de um sistema, criar uma roupagem para apresentar ele e sobretudo, se possível superar o limite gratuito de 50 fontes. Link de um Notebook para testar: https://notebook.google.com/notebook/45ff153b-515d-48c1-bc2d-98776bbeeabc/preview ou https://notebook.google.com/notebook/45ff153b-515d-48c1-bc2d-98776bbeeabc
<!-- PT: OBJETIVO: 1 a 3 frases: o que o projeto faz, para quem e por quê. -->
- Single folder: `D:\AIDSoluções\tools\NotebookLM\`
<!-- PT: Pasta única do projeto (caminho completo). -->
- Repository: https://github.com/AID-Tec/NotebookLM (only remote of the project, `origin`).
<!-- PT: Repositório do projeto (único remoto, origin). -->
- Type: "[tool | site | app | automation]" project, following the pattern of https://github.com/bittencourtthulio/expxdev
<!-- PT: Tipo do projeto, no padrão do repositório expxdev. -->

### 2. Pattern: expxdev (never deviate)
<!-- PT: 2. Padrão: expxdev (nunca sair dele) -->
- Pattern repository: https://github.com/bittencourtthulio/expxdev
- In the first session, read it ONCE and record its structure, conventions and templates in `docs/PADRAO.md`. Afterwards, consult only that file; do not re-read the repo.
<!-- PT: Na primeira sessão, ler UMA vez e registrar estrutura, convenções e templates em docs/PADRAO.md. Depois, consultar só esse arquivo. -->
- Apply what the pattern provides: frontmatter, regression tests, documentation, folder structure, naming conventions.
<!-- PT: Aplicar o que o padrão traz: frontmatter, testes de regressão, documentação, estrutura de pastas, convenções de nomes. -->
- If something is not covered by the pattern, ask before inventing. Never invent structures, folders or names outside it.
<!-- PT: Se algo não estiver no padrão, perguntar antes de inventar. Nunca inventar estruturas, pastas ou nomes fora dele. -->

### 3. Squads and reuse
<!-- PT: 3. Squads e reaproveitamento -->
- Before building anything from scratch, search for an existing squad at https://expxagents-marketplace-production.up.railway.app/browse
<!-- PT: Antes de construir qualquer coisa do zero, buscar um squad existente no marketplace. -->
- If a squad covers all or part of the need, evaluate fit, license, maintenance and security, propose reusing it and wait for approval. Record the decision in `docs/DECISOES.md`.
<!-- PT: Se um squad cobrir toda ou parte da necessidade, avaliar adequação, licença, manutenção e segurança, propor o reuso e aguardar aprovação. Registrar a decisão em docs/DECISOES.md. -->
- Search by keyword and read the listing/description first; open details only for relevant results (saves tokens).
<!-- PT: Buscar por palavra-chave e ler primeiro a listagem/descrição; abrir detalhes só dos resultados relevantes (economiza tokens). -->
- Install or copy reused material only INSIDE the project folder. Review third-party code before running it. Record its origin.
<!-- PT: Instalar ou copiar material reaproveitado somente DENTRO da pasta do projeto. Revisar código de terceiros antes de executar. Registrar a origem. -->

### 4. Single folder and mirrors
<!-- PT: 4. Pasta única e espelhos -->
- Everything (code, docs, tests, configs, logs, cache, outputs) stays INSIDE the single folder. Clones or mirrors of other repositories also live inside it, in `espelhos/` (in `.gitignore`).
<!-- PT: Tudo fica DENTRO da pasta única. Clones ou espelhos de outros repositórios também ficam dentro dela, em espelhos/ (no .gitignore). -->
- Forbidden to create, change, move or install anything outside it without explicit authorization. If needed, stop and say: what, where exactly and why.
<!-- PT: Proibido criar, alterar, mover ou instalar algo fora dela sem autorização explícita. Se necessário, pare e diga: o quê, onde exatamente e por quê. -->
- Read-only references (consult only): `D:\AIDSoluções\conexoes` (cofre e preferências) e `D:\AIDSoluções\docs`.
<!-- PT: Referências somente leitura (só consulta): caminhos, ou "nenhuma". -->
- Off-limits folders (never read, edit or copy): `D:\AnDes` (área separada, proibida pela `AREA.md`).
<!-- PT: Pastas proibidas (nunca ler, editar nem copiar): caminhos, ou "nenhuma". -->

### 5. Scope
<!-- PT: 5. Escopo -->
- The project DOES: manter um catálogo de notebooks do NotebookLM com destinos M:N; rotear perguntas por destino e devolver respostas citadas; ingerir documentos locais respeitando o teto de 50 fontes por notebook; expor CLI, API HTTP e MCP; servir de agente de suporte, consulta e resumo sobre fontes próprias.
<!-- PT: O projeto FAZ: lista. -->
- The project does NOT do: hospedar o conteúdo do NotebookLM; burlar cota ou automatizar login do Google; responder sem fonte citada; guardar dado de cliente fora do banco gratuito aprovado.
<!-- PT: O projeto NÃO faz: lista. -->
- Users and access: dono como admin (CLI e API com token). Clientes entram só na F4, pelo portal com login multi-tenant.
<!-- PT: Usuários e acesso: só o dono, equipe ou clientes; precisa de login? quem é o admin? -->
- Coverage and platform: Brasil; CLI no Windows (PC do dono) e API HTTP na nuvem (Railway grátis), com Postgres Neon.
<!-- PT: Abrangência e plataforma: cidade, Brasil ou outra; web, Windows ou linha de comando. -->

### 6. Data and privacy
<!-- PT: 6. Dados e privacidade -->
- Data sources: notebooks do NotebookLM do dono (Google) e documentos locais enviados por ele (PDF, texto, markdown, docx, epub). Nada de scraping de sites públicos. Cada fonte entra registrada em `docs/DECISOES.md`.
<!-- PT: Fontes de dados: lista. Usar somente dados públicos, respeitando os termos de uso e o robots.txt de cada fonte. Registrar toda fonte em docs/DECISOES.md. -->
- Personal or sensitive data (credenciais Google, conteúdo dos notebooks e dos documentos): keep in `dados/` (in `.gitignore`); never push without owner authorization. Never invent data; record the origin of each item.
<!-- PT: Dados pessoais ou sensíveis: ficam em dados/ (no .gitignore); nunca subir sem autorização do dono. Nunca inventar dados; registrar a origem de cada item. -->

### 7. Hosting and resources (optional)
<!-- PT: 7. Hospedagem e recursos (opcional) -->
- Free first: use only free services (APIs, webhooks, hosting) until the owner authorizes otherwise. No paid service without explicit authorization.
<!-- PT: Gratuito primeiro: só serviços gratuitos até o dono autorizar o contrário. Nenhum serviço pago sem autorização explícita. -->
- Design for low resources: lightweight, few dependencies, respect free-tier limits (quotas, sleep, storage, pause after inactivity). Reliability comes before extra features.
<!-- PT: Projetar para poucos recursos: leve, poucas dependências, respeitar limites do plano gratuito (cotas, hibernação, armazenamento, pausa por inatividade). Confiabilidade vem antes de funcionalidades extras. -->
- Jobs idempotent and resumable, with retries and clear logs. Configuration through environment variables; no lock-in to one provider, so migration is simple.
<!-- PT: Rotinas idempotentes e retomáveis, com novas tentativas e logs claros. Configuração por variáveis de ambiente; sem amarrar a um provedor, para a migração ser simples. -->

### 8. Stack and commands
<!-- PT: 8. Stack e comandos -->
- Stack: Python 3.12+ (3.14 no PC), `notebooklm-py` 0.8.7, Typer, PyYAML, FastAPI/Uvicorn, psycopg; testes com pytest e lint com ruff. Nuvem: Railway grátis (`Dockerfile`) + Postgres Neon free; rotinas em GitHub Actions. Do not switch without approval.
<!-- PT: Stack: a definida, ou "não definida: escolher pela regra global 9 após a entrevista". Não trocar sem aprovação. -->
- Commands: `docs/COMANDOS.md` (filled by the AI with commands that already exist; the owner may edit). Never guess a command.
<!-- PT: Comandos: docs/COMANDOS.md (preenchido pela IA só com comandos que já existem; o dono pode editar). Nunca chutar comando. -->

### 9. Secrets and protected files
<!-- PT: 9. Segredos e arquivos protegidos -->
- Secrets live only in `.env` at the project root (in `.gitignore`) and in a vault/environment variable. `.env.example` has names only, with empty values. Docs may contain variable names, never values.
<!-- PT: Segredos ficam só no .env da raiz (no .gitignore) e em cofre/variável de ambiente. O .env.example tem só nomes, com valores vazios. Docs podem ter nomes de variáveis, nunca valores. -->
- Never print, edit, move or commit `.env` and any file with keys or tokens (global rule 13). Also protected: todo o `dados/` (chave de deploy, `storage_state.json`, tokens da API e credenciais exportadas para a nuvem).
<!-- PT: Nunca exibir, editar, mover ou commitar o .env e arquivos com chaves ou tokens (regra global 13). Também protegidos: lista, ou "nenhum". -->
- Never versionable: `.env`, `espelhos/`, `dados/`, `tmp-projeto/`, `.expx/`, `.claude/`, `.opencode/`, `*.log`.
<!-- PT: Nunca versionar: .env, espelhos/, dados/, tmp-projeto/ e outros. -->

### 10. Autonomy
<!-- PT: 10. Autonomia -->
- The AI may act alone and report afterwards: criar e editar arquivos dentro da pasta, rodar testes e lint, instalar dependências no `.venv`, gerar documentação, rodar o hub localmente, consultar em leitura o Neon (SQL de SELECT) e os logs/deploys do Railway, disparar os workflows de verificação (keepalive e vigia).
<!-- PT: A IA pode agir sozinha e avisar depois: lista de ações seguras e repetíveis. -->
- Always ask first: push (autorizado após validação: testes e ruff verdes), deleting files, schema or locked-rule changes, paid services, production actions, anything outside the folder.
<!-- PT: Sempre perguntar antes: push (ou "push autorizado após validação"), apagar arquivos, mudar schema ou regras travadas, serviços pagos, ações em produção, qualquer coisa fora da pasta. -->

### 11. Business and content rules (optional)
<!-- PT: 11. Regras de negócio e conteúdo (opcional) -->
- Locked rules (tone, CTA, what must never be disclosed, proof requirements): nunca revelar valores de segredo; o master token só existe no cofre do Railway, no do Render (suspenso) e em `dados/` no PC, nunca em outro lugar, log ou Git; a mesma sessão (cookies) não pode ser usada no PC e na nuvem ao mesmo tempo; toda resposta do agente precisa de fonte citada.
<!-- PT: Regras travadas (tom, CTA, o que nunca divulgar, exigência de provas): lista. -->
- Forbidden/required terms: nunca afirmar que o limite de 50 fontes por notebook foi removido ou burlado (a estratégia é distribuir em mais notebooks); nunca prometer login automatizado do Google; sempre citar a fonte.
<!-- PT: Termos proibidos ou obrigatórios: lista. -->

### 12. Routines (optional)
<!-- PT: 12. Rotinas (opcional) -->
- Scheduled or automatic jobs: `vigia-credencial.yml` a cada 6h em GitHub Actions (`keepalive.yml` só à mão); deploy automático no Railway a cada push na `main`. Periodic updates: `docs/STATUS.md` a cada sessão; `docs/DECISOES.md` só acrescenta e é atualizado quando há decisão nova.
<!-- PT: Tarefas agendadas ou automáticas: o quê, quando, onde roda. Atualizações periódicas: frequência mínima, quem configura. -->

### 13. Documentation and status
<!-- PT: 13. Documentação e status -->
- Everything documented: README, usage, architecture, `docs/DECISOES.md` (append-only), `docs/COMANDOS.md`, `docs/STATUS.md`, `CHANGELOG.md`. Frontmatter as the pattern defines.
<!-- PT: Tudo documentado: README, uso, arquitetura, DECISOES (só acrescenta), COMANDOS, STATUS, CHANGELOG. Frontmatter conforme o padrão. -->
- Every change updates its docs in the same delivery. "Done" = tests passing + docs and CHANGELOG updated.
<!-- PT: Toda alteração atualiza a doc na mesma entrega. "Pronto" = testes passando + doc e CHANGELOG atualizados. -->
- Volatile information (test counts, blockers, next steps) lives in `docs/STATUS.md`, never in this file.
<!-- PT: Informação que muda (contagem de testes, bloqueios, próximos passos) vive no docs/STATUS.md, nunca neste arquivo. -->

### 14. Behavior in every session
<!-- PT: 14. Comportamento em toda sessão -->
- Recognize the project immediately and apply these rules without exception.
<!-- PT: Reconhecer o projeto de imediato e aplicar estas regras sem exceção. -->
- Changing this file is an owner decision: separate commit saying what changes and why.
<!-- PT: Alterar este arquivo é decisão do dono: commit próprio, dizendo o que muda e por quê. -->
- For tools that do not read `AGENTS.md` automatically, start the session with: "Read and strictly follow the project's AGENTS.md." Keep a `CLAUDE.md` containing only a pointer to this file.
<!-- PT: Para ferramentas que não leem o AGENTS.md sozinhas, começar a sessão com: "Leia e siga rigorosamente o AGENTS.md do projeto." Manter um CLAUDE.md só com um ponteiro para este arquivo. -->

### General principle
<!-- PT: Princípio geral -->
Never leave the pattern. Never create anything outside the folder. Always document. Always prefer tools/scripts over the LLM.
<!-- PT: Nunca sair do padrão. Nunca criar nada fora da pasta. Sempre documentar. Sempre preferir ferramenta/script ao LLM. -->

## FIRST RUN
<!-- PT: PRIMEIRA EXECUÇÃO -->
1. Create the folder and this AGENTS.md (and the `CLAUDE.md` pointer).
<!-- PT: Criar a pasta e este AGENTS.md (e o ponteiro CLAUDE.md). -->
2. Read the expxdev repo once and generate `docs/PADRAO.md`.
<!-- PT: Ler o repo expxdev uma vez e gerar docs/PADRAO.md. -->
3. Search the squads marketplace (section 3) for what the objective needs. Report in up to 15 lines: what exists, license, gaps and recommendation. Record it in `docs/DECISOES.md`.
<!-- PT: Buscar no marketplace de squads (seção 3) o que o objetivo precisa. Reportar em até 15 linhas: o que existe, licença, lacunas e recomendação. Registrar em docs/DECISOES.md. -->
4. Interview the owner (global rule 6) in ONE numbered message, only about what is still [undefined]. Do not ask what is already decided in this file.
<!-- PT: Entrevistar o dono (regra global 6) em UMA mensagem numerada, só sobre o que ainda estiver indefinido. Não perguntar o que já está decidido neste arquivo. -->
5. Only then propose the stack and the plan; wait for approval.
<!-- PT: Só então propor a stack e o plano; aguardar aprovação. -->
6. Create `docs/COMANDOS.md`, `docs/DECISOES.md`, `docs/STATUS.md`.
<!-- PT: Criar docs/COMANDOS.md, docs/DECISOES.md, docs/STATUS.md. -->