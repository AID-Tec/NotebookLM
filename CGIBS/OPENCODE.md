# Instruções — rotina CGIBS no GitHub Actions

> Público: agente OpenCode e dono do projeto. A rotina está publicada no próprio
> repositório `AID-Tec/NotebookLM`, na pasta `CGIBS/`.

## 1. O que é esta rotina

Duas vezes por dia (08:00 e 16:00 de Brasília) ela:

1. lê https://cgibs.gov.br/resolucoes;
2. baixa só as resoluções **novas** (memória em `estado.json`);
3. junta tudo em **um único documento** `volumes/CGIBS-Resolucoes-Vol01.md`;
4. envia esse documento ao notebook "Reforma Tributária" pela API do hub
   (`POST https://notebooklm-hub.onrender.com/ingest`) com `substituir=true`:
   a versão nova **troca** a antiga e ocupa só 1 fonte.

O GitHub é só o agendador. A sessão do Google vive no Render, porque é presa ao
IP; um runner do GitHub não consegue mantê-la.

Regra do limite: o NotebookLM aceita até 500 mil palavras (ou 200 MB) por fonte.
Ao passar de **400 mil palavras (80%)**, o script abre o `Vol02` sozinho.
Hoje o Vol01 tem 24 resoluções e cerca de 207 mil palavras (41%).
O notebook está perto do teto de 50 fontes, então **não crie fontes extras**.

## 2. Arquivos desta pasta

| Arquivo | Vai para o repo? | Papel |
| --- | --- | --- |
| `cgibs_resolucoes.py` | sim | o script (só biblioteca padrão + PyMuPDF) |
| `requirements.txt` | sim | `pymupdf` |
| `estado.json` | **sim** | memória do que já foi capturado; sem ele tudo é baixado de novo |
| `volumes.json` | **sim** | tamanho de cada volume e se já foi enviado |
| `volumes/` | **sim** | o documento que vai para o NotebookLM |
| `textos/` | **sim** | texto de cada PDF; é usado para remontar o volume |
| `execucoes.log` | sim | histórico das execuções |
| `.gitignore` | sim | ignora `pdfs/`, `*.bat`, `__pycache__/` |
| `LEIAME.md`, `OPENCODE.md` | sim | documentação |
| `pdfs/`, `rodar.bat` | não | só para uso local no Windows |
| `github-actions/` | não | rascunho antigo; o workflow oficial é `.github/workflows/cgibs-resolucoes.yml` |

O workflow fica em `.github/workflows/cgibs-resolucoes.yml`, na raiz do repo.

## 3. Estado atual da publicação

- Repositório: `AID-Tec/NotebookLM`, branch `main`.
- Segredo `HUB_API_TOKEN` já existe no repositório.
- Agendamento: `0 11 * * *` e `0 19 * * *` (08:00 e 16:00 em Brasília).
- `workflow_dispatch` habilitado para rodar na mão, com a opção "Só simular".
- O commit do robô usa `[skip render]` para não disparar deploy do hub.
- A tarefa local do Windows não deve rodar em paralelo.

## 4. Como funciona no dia a dia

- Sem novidade: o script registra "Sem novidades", mas ainda envia o volume se
  `volumes.json` estiver com `enviado: false` (primeira execução ou tentativa
  anterior que falhou).
- Com novidade: o Vol01 é reescrito com a resolução nova e reenviado com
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
| `tipo: limite` | notebook com 50 fontes | o usuário libera uma vaga ou adiciona um 2º notebook ao destino no `notebooks.yaml` do hub |
| `tipo: existente` e conteúdo velho no notebook | o manifesto do hub não tem o hash da fonte | apagar a fonte antiga pelo hub e reenviar |
| "Nenhuma resolucao encontrada" | o site mudou de layout | ajustar `ler_lista()` no script |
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
pip install -r requirements.txt
$env:HUB_API_TOKEN = Get-Content "D:\AIDSoluções\tools\NotebookLM\dados\hub_api_token.txt"
python cgibs_resolucoes.py --enviar --simular
```

Sem `HUB_API_TOKEN`, o script usa o hub local (`hub.exe ingest`) no lugar da API.

## 8. Próximas etapas

Duplicar a mesma ideia, nesta ordem:

1. https://cgibs.gov.br/regulamentos
2. https://cgibs.gov.br/portarias
3. https://cgibs.gov.br/portarias-direx
4. https://cgibs.gov.br/portarias-conjuntas
5. https://cgibs.gov.br/atos-conjuntos
6. https://cgibs.gov.br/atos-tecnicos-conjuntos

Cada uma gera um documento próprio e envia ao mesmo notebook. Antes de codar,
conferir a estrutura da página e o teto de 50 fontes; cada rotina deve ocupar
**uma** fonte por documento, com `substituir=true`.
