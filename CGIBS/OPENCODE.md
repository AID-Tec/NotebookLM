# Instruções — rotina CGIBS no GitHub Actions

> Público: agente OpenCode e dono do projeto. A rotina está publicada no próprio
> repositório `AID-Tec/NotebookLM`, na pasta `CGIBS/`.

## 1. O que é esta rotina

Duas vezes por dia (08:00 e 16:00 de Brasília) ela roda **duas frentes**:

| Frente | Script | Seções cobertas |
| --- | --- | --- |
| Resoluções | `cgibs_resolucoes.py` | `/resolucoes` |
| Acervo | `cgibs_acervo.py` | `/regulamentos`, `/portarias`, `/portarias-direx`, `/portarias-conjuntas`, `/atos-conjuntos`, `/atos-tecnicos-conjuntos` |

Cada frente:

1. lê as páginas do CGIBS;
2. baixa só os documentos **novos** (memória em `estado.json`);
3. junta tudo em **um documento de nome fixo**
   (`volumes/CGIBS-Resolucoes-Vol01.md` e `acervo/volumes/CGIBS-Legislacao-Vol01.md`);
4. envia cada documento ao notebook "Reforma Tributária" pela API do hub
   (`POST https://notebooklm-hub.onrender.com/ingest`) com `substituir=true`:
   a versão nova **troca** a antiga e ocupa só 1 fonte por frente.

O GitHub é só o agendador. A sessão do Google vive no Render, porque é presa ao
IP; um runner do GitHub não consegue mantê-la.

Regra do limite: o NotebookLM aceita até 500 mil palavras (ou 200 MB) por fonte.
Ao passar de **400 mil palavras (80%)**, o script abre o `Vol02` sozinho. Hoje:

- Resoluções: 24 documentos, 206.798 palavras (41%).
- Acervo: 47 documentos, 195.358 palavras (39%).

O notebook está com teto de **100 fontes** (plano pago, `HUB_SOURCE_LIMIT=100` no
Render) e usa **47**. Mesmo assim, a regra continua: **uma fonte por frente**,
consolidada, com `substituir=true`. Não crie uma fonte por documento do site.

## 2. Arquivos desta pasta

| Arquivo | Vai para o repo? | Papel |
| --- | --- | --- |
| `cgibs_resolucoes.py` | sim | captura as resoluções |
| `cgibs_acervo.py` | sim | captura as outras seis seções |
| `requirements.txt` | sim | `pymupdf` |
| `estado.json`, `volumes.json`, `volumes/`, `textos/` | **sim** | memória, tamanho, documento e texto extraído das resoluções |
| `acervo/estado.json`, `acervo/volumes.json`, `acervo/volumes/`, `acervo/textos/` | **sim** | o mesmo, para o acervo |
| `execucoes.log`, `acervo/execucoes.log` | sim | histórico das execuções |
| `.gitignore` | sim | ignora `pdfs/`, `*.bat`, `__pycache__/` |
| `LEIAME.md`, `OPENCODE.md` | sim | documentação |
| `pdfs/`, `acervo/pdfs/`, `rodar.bat` | não | só para uso local no Windows |
| `github-actions/` | não | rascunho antigo; o workflow oficial é `.github/workflows/cgibs-resolucoes.yml` |

O workflow fica em `.github/workflows/cgibs-resolucoes.yml`, na raiz do repo.

## 3. Estado atual da publicação

- Repositório: `AID-Tec/NotebookLM`, branch `main`.
- Segredo `HUB_API_TOKEN` já existe no repositório e foi rotacionado em 2026-12-10.
- Agendamento: `0 11 * * *` e `0 19 * * *` (08:00 e 16:00 em Brasília).
- `workflow_dispatch` habilitado para rodar na mão, com a opção "Só simular".
- O commit do robô usa `[skip render]` para não disparar deploy do hub.
- A tarefa local do Windows não deve rodar em paralelo.
- Fontes no notebook: `CGIBS-Resolucoes-Vol01.md`
  (`f7fb8402-1703-4e2e-88a4-0581ab42d9e8`) e `CGIBS-Legislacao-Vol01.md`
  (`389e8b32-454e-4ee1-be5a-9fa47aff33c7`), ambas `READY`.

## 4. Como funciona no dia a dia

- Sem novidade: o script registra "Sem novidades", mas ainda envia o volume se
  `volumes.json` estiver com `enviado: false` (primeira execução ou tentativa
  anterior que falhou).
- Com novidade: o volume é reescrito com o documento novo e reenviado com
  `substituir=true`; o hub troca a fonte antiga pela nova.
- Se o envio falhar, `enviado` continua `false` e a próxima execução tenta de
  novo. A execução fica vermelha no GitHub e o GitHub manda e-mail.
- O GitHub pausa agendamentos depois de 60 dias **sem commits** no repo. O robô
  commita o log a cada execução, então isso não deve acontecer.

## 5. Problemas comuns

| Sintoma | Causa provável | Correção |
| --- | --- | --- |
| HTTP 401 | segredo errado ou ausente | conferir `HUB_API_TOKEN` no GitHub e no Render |
| Timeout ou HTTP 502/503 no 1º acesso | Render gratuito "acordando" | rodar de novo; a próxima tentativa costuma passar |
| HTTP 409 `conflito` | título igual com conteúdo diferente sem `substituir` | o script já manda `substituir=true`; conferir se a API foi alterada |
| `tipo: limite` | notebook no teto | conferir `HUB_SOURCE_LIMIT` no Render (hoje 100) |
| `tipo: existente` e conteúdo velho no notebook | o manifesto do hub não tem o hash da fonte | apagar a fonte antiga pelo hub e reenviar |
| "Nenhum documento encontrado" | o site mudou de layout | ajustar `ler_lista()` no script |
| PDF sem texto | digitalizado como imagem | o volume registra o aviso; não há OCR nesta rotina |
| push recusado | falta permissão de escrita | Settings → Actions → General → Workflow permissions → Read and write |

## 6. Não fazer

- Não coloque a chave da API em arquivo nenhum do repositório.
- Não apague `estado.json`, `volumes.json` nem `textos/`: isso faria tudo ser
  baixado de novo (mas, como o volume tem nome fixo, ainda não criaria uma fonte
  extra).
- Não edite o volume à mão: ele é remontado a partir de `estado.json` e
  `textos/`.
- Não deixe a tarefa local do Windows rodando junto com o GitHub.

## 7. Testar localmente (opcional)

```powershell
C:\Python314\python.exe .\CGIBS\cgibs_resolucoes.py --enviar --simular
C:\Python314\python.exe .\CGIBS\cgibs_acervo.py     --enviar --simular
```

Use o Python do sistema: o `.venv` não tem o PyMuPDF. Sem `HUB_API_TOKEN`, o
`cgibs_resolucoes.py` usa o hub local; o `cgibs_acervo.py` só envia pela API e
para com erro se o token faltar.

## 8. Cobertura das páginas

Todas as seções de publicações do CGIBS já estão cobertas:

| Seção | Frente |
| --- | --- |
| `/resolucoes` | Resoluções |
| `/regulamentos` | Acervo |
| `/portarias` | Acervo |
| `/portarias-direx` | Acervo |
| `/portarias-conjuntas` | Acervo |
| `/atos-conjuntos` | Acervo |
| `/atos-tecnicos-conjuntos` | Acervo |

Se o CGIBS criar uma seção nova, acrescente uma linha em `SECOES` no
`cgibs_acervo.py` (a chave é o slug da URL) e rode com `--enviar --simular`. Não
crie um documento novo: o acervo é remontado inteiro e substitui a mesma fonte.
