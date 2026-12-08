# NOTEBOOKLM — hub de notebooks com respostas citadas

Transforma vários notebooks do NotebookLM em um **agente interno único**: registra
os notebooks existentes, mapeia quais atendem a cada destino e roteia a pergunta
para os certos, devolvendo as citações de cada um.

> O teto de 50 fontes é **por notebook**, não por conta. O hub contorna o limite
> roteando entre notebooks e consolidando lotes novos — não "furando" o servidor
> do Google.

## Início rápido

```powershell
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
hub doctor --online
```

## Índice

| Seção | Responde |
| --- | --- |
| [Uso](#uso) | quais comandos existem e o que cada um faz |
| [Exemplo real](#exemplo-real) | como é uma resposta roteada com citações |
| [Arquitetura](#arquitetura) | onde fica cada peça e quem chama quem |
| [Registro](#registro-notebooksyaml) | como mapear notebooks para destinos |
| [Requisitos](#requisitos) | o que precisa estar instalado |
| [Problemas](#problemas-conhecidos) | sintoma → correção |
| [Segurança](#segurança-e-limites) | credencial, isolamento e limites |
| [Desenvolvimento](#desenvolvimento) | testes e convenções |

## Uso

| Comando | O que faz |
| --- | --- |
| `hub notebooks` | lista o registro local |
| `hub notebooks --online` | compara o registro com o que a conta enxerga |
| `hub ask --destino <rótulo> "pergunta"` | consulta em paralelo os notebooks do destino |
| `hub ask --notebook <id> "pergunta"` | consulta um notebook específico |
| `hub doctor` | valida registro e credencial local |
| `hub doctor --online` | testa a conta de verdade (rede) |

Opções de `ask`: `--limite N` (fan-out de 1 a 5, padrão 3) e `--json`.

## Exemplo real

```text
$ hub ask --destino reforma-tributaria "Quais são os principais temas?"
Pergunta: Quais são os principais temas?
Destino: reforma-tributaria (1 notebook(s))

== Reforma Tributária (45ff153b-515d-48c1-bc2d-98776bbeeabc) ==
1. Instituição do IVA Dual (CBS e IBS) e do Imposto Seletivo (IS) [1, 2]
2. Cronograma de transição gradual (2026 a 2033) [5-8]
...

Fontes citadas:
  [1] b308b459-... — Liderando a adequação no seu mercado...
  [2] 84ef769c-... — A reforma contempla também a criação do Imposto Seletivo...
```

Cada notebook responde no seu próprio bloco; uma falha em um não derruba os
demais (o comando sai com código 1 e lista as falhas).

## Arquitetura

| Arquivo | Papel |
| --- | --- |
| `src/notebooklm_hub/config.py` | caminhos do projeto e `NOTEBOOKLM_HOME` local |
| `src/notebooklm_hub/registry.py` | lê e valida `notebooks.yaml` |
| `src/notebooklm_hub/router.py` | destino → notebooks, fan-out e isolamento de falhas |
| `src/notebooklm_hub/engine.py` | adapta o `notebooklm-py` ao contrato do hub |
| `src/notebooklm_hub/cli.py` | comandos `notebooks`, `ask`, `doctor` |
| `notebooks.yaml` | mapa M:N entre notebooks e destinos (versionado, sem segredo) |

O motor usa `NotebookLMClient.from_storage()` uma vez por execução e reaproveita
a sessão em todo o fan-out. Nenhum teste unitário chama o Google.

## Registro (`notebooks.yaml`)

```yaml
notebooks:
  - id: 45ff153b-515d-48c1-bc2d-98776bbeeabc
    titulo: Reforma Tributária
    papel: viewer          # viewer lê e pergunta; editor também altera fontes
    destinos: [reforma-tributaria]
    tags: [tributos]
```

- O mesmo notebook pode atender a vários destinos.
- O mesmo destino pode reunir vários notebooks.
- `--limite` controla quantos notebooks entram no fan-out.

## Requisitos

- Python 3.11+ (validado em 3.14.5).
- `notebooklm-py` 0.8.7 com o extra `headless`.
- Conta Google **dedicada** (`notebooklmtoolagent@gmail.com`) com os notebooks
  compartilhados como **Visualizador**.
- Login único feito por `Login.bat`, que grava a credencial em
  `dados/notebooklm/` (fora do git).

## Problemas conhecidos

| Sintoma | Correção |
| --- | --- |
| `list` devolve 0 notebooks e o chat falha com "not found" | conta nova nunca abriu o app: abra `notebook.google.com` uma vez nessa conta e recarregue |
| notebook existe mas não aparece | confirme o compartilhamento com a conta dedicada e rode `hub notebooks --online` |
| `Playwright's bundled Chromium is not installed` | `Login.bat` já usa o Edge do sistema (`--browser msedge`) |
| `Missing required cookies: __Secure-1PSIDTS` | reexecute `Login.bat` (o master token reemite o cookie) |

## Segurança e limites

- O master token dá acesso à **conta Google inteira**. Por isso a conta é
  dedicada, começa como **Visualizador** e o segredo fica só em `dados/` ou no
  cofre do host — nunca em log, git ou chat.
- Limite do plano gratuito: **50 fontes por notebook**, 100 notebooks.
- A nuvem (Render + Neon) ainda não está conectada; o hub roda local hoje.

## Desenvolvimento

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check src
```

Teste unitário fica ao lado do módulo (`*_test.py`), no padrão da área. Teste que
chama o Google é integração e não roda por padrão.

## Licença

MIT.
