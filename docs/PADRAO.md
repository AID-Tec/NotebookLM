# PADRAO — documentação e organização do NOTEBOOKLM

> Destilado do repositório `bittencourtthulio/expxdev`, lido **uma única vez**
> em 2026-12-08 a partir do clone local em `tools/expxdev`. A partir daqui,
> consulte apenas este arquivo — não releia a origem.

## 1. README é a referência completa

Estrutura, de cima para baixo:

1. Banner (`.github/assets/*.svg`) + badges com **números reais** (testes, versões).
2. Uma frase dizendo o que é, em negrito no que difere.
3. Bloco de início rápido (três comandos no máximo).
4. Links internos: contrato, determinações, repositório.
5. **Índice em tabela** — seção → o que responde, em uma linha.
6. Seções nesta ordem: uso (com tabela de flags) → exemplo real de saída →
   inventário de arquivos (quem escreve / quem lê) → como funciona por baixo →
   requisitos → solução de problemas (sintoma → correção) → segurança e limites →
   desenvolvimento e testes → licença → rodapé.

## 2. Regras de forma

- **Tabela vence prosa longa**; toda flag e todo comando têm tabela ou bloco de
  referência.
- Cada decisão traz o **porquê**; regra importante ganha nome (D1–D8, contrato v1...).
- Tom assertivo, frase curta; negrito no que difere.
- **Exemplos reais do projeto**, nunca inventados.
- Aviso que desmente uma expectativa comum entra como citação (`>`).
- Idioma: documentação em pt-BR com acentos; identificadores de código sem acento.

## 3. Estrutura de pastas do repositório

| Pasta | Conteúdo |
| --- | --- |
| `src/` | código de produção, com teste **colocado ao lado** (`*.test.ts`) |
| `ui/` | interface, quando existe, com o próprio `tsconfig` |
| `nucleo/` | peças do método (comandos, hooks) |
| `scripts/` | utilitários de build/release |
| `fixtures/` | projetos de exemplo usados nos testes |
| `docs/` | estado do trabalho (ver seção 4) |
| `docs-site/` | documentação publicada |
| `.github/assets/` | banners, badges e diagramas em SVG |

`node_modules/`, `dist/`, `ui/dist/`, `*.log` e backups de hook ficam no `.gitignore`.

## 4. Arquitetura de documentação

Documento de trabalho de feature (sprintx) em `docs/<trabalho-id>/`:

```
00-BLOQUEIOS.md       # kind: bloqueios
00-DECISOES.md        # kind: decisoes
ORQUESTRADOR.md       # kind: orquestrador
base/00-INDICE.md     # kind: base_indice
base/00-LACUNAS.md
base/<tema>.md        # base de investigação
sprint-NN/sprint.md   # kind: sprint
sprint-NN/fases.md    # kind: fases
sprint-NN/tasks.md    # kind: tasks
```

Ocorrência (runx) em `docs/manutencao/OC-AAAA-NNNN-nome/`:
`00-OCORRENCIA.md`, `01-CAUSA-RAIZ.md`, `BLOQUEIOS.md`, `ORQUESTRADOR.md`,
`QA.md`, `sprint-NN/{sprint,fases,tasks}.md`.

Relatórios em `docs/relatorios/INDICE.md` + `docs/relatorios/AAAA-MM-DD-<trabalho>/`
com `tecnico.md` e `uso.md`.

Contratos em `docs/contrato/CONTRATO-<projeto>-<assunto>-v<N>.md`; mudança
incompatível = contrato novo, o anterior não é editado.

## 5. Frontmatter expx-schema v1

Vale para **artefato de estado** escrito por `sprintx`, `runx` ou `buildx`:

```yaml
---
expx_schema: 1
expx_tool: sprintx        # sprintx | runx | buildx (só esses três)
kind: decisoes
trabalho_id: <id>
atualizado_em: 2026-12-08
decisoes: []
---
```

Regras universais (numeradas de R1 a R14):

| Regra | Conteúdo |
| --- | --- |
| R1 | YAML é a primeira coisa do arquivo, entre `---`, sem linha em branco antes |
| R2 | chave em `snake_case`, minúscula, sem acento |
| R3 | valor de enum minúsculo, sem acento; prosa livre leva acento |
| R4 | data ISO `AAAA-MM-DD`, lida do sistema |
| R5 | booleano `true`/`false`, sem aspas |
| R6 | chave nunca omitida: `[]` para lista vazia, `null` para ausente |
| R7 | frontmatter é a única fonte para a máquina; prosa é para humano |
| R8 | campo de texto no YAML é uma linha |
| R9 | `atualizado_em` reescrito a cada gravação |
| R10 | nenhum caminho absoluto em nenhum valor |
| R11 | ausência em YAML/JSON é `null`; em prosa é `n/a` |
| R12 | ids: task `T-NN.MM`, fase `F-NN.M`, sprint `sprint-NN`, bloqueio `B-NN`, decisão `D-NN`, ocorrência `OC-AAAA-NNNN` |
| R13 | prosa em pt-BR; identificador sem acento |
| R14 | UTF-8 sem BOM |

Enums principais: `status` de trabalho/sprint/fase (`nao_iniciado`, `em_andamento`,
`bloqueado`, `concluido`), de task (`pendente`, `em_andamento`, `concluida`,
`bloqueada`), `suite` (`verde`, `vermelha`, `parcial`, `nao_executada`),
`veredito` (`aprovado`, `reprovado`).

**Documento de projeto não é artefato de estado.** `STATUS.md`, `DECISOES.md`,
`COMANDOS.md` e `PADRAO.md` seguem o formato dos projetos já maduros da área
(Ap7TV, TranscriSon, monitordfe): Markdown puro, título + data, tabelas e registro
append-only — sem `expx_tool`, porque nenhuma skill escreve esses arquivos.

## 6. Testes e comandos

- Runner: `vitest`; teste colocado ao lado do código (`src/**.test.ts`).
- Scripts do `package.json`: `build`, `test` (`vitest run`), `typecheck`, `start`.
- Node `>=20.19`, TypeScript, ESM. Licença MIT.
- Comando novo só entra em `docs/COMANDOS.md` depois de existir e ser verificado.

## 7. Governança e commits

- `AGENTS.md` é a constituição; `CLAUDE.md` só aponta para ele.
- Mudança no `AGENTS.md` é decisão do dono: **commit próprio**, dizendo o que muda e por quê.
- Conventional Commits, assunto em pt-BR, um compromisso lógico por commit.
- Documentação atualizada **no mesmo trabalho** do código — nunca "doc depois".

## 8. Assets

- SVG próprios, texto em fonte do sistema, sem imagem externa nem script.
- Banner legível nos dois temas do GitHub.
- Badge de duas células: rótulo cinza, valor colorido.
