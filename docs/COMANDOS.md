# COMANDOS — NOTEBOOKLM

> Única fonte de comandos deste projeto. Nunca chutar comando: só entra aqui o que
> já existe e foi executado com sucesso. Rodar sempre a partir da raiz do projeto.

## Ambiente

```powershell
# criar/atualizar o ambiente (Python 3.14 do sistema)
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

## Qualidade

```powershell
.\.venv\Scripts\python.exe -m pytest -q      # testes (ao lado dos módulos)
.\.venv\Scripts\python.exe -m ruff check src
```

## Login e credencial

```powershell
# login único com navegador (abre o Edge; concluir na conta dedicada)
.\Login.bat

# conferir a sessão e listar as cotas
.\.venv\Scripts\notebooklm.exe auth check --test
.\.venv\Scripts\notebooklm.exe usage
```

> A credencial é presa à origem onde o login foi feito. Não copiar
> `dados/notebooklm` para outro host/IP: o Google revoga a sessão. Na nuvem, os
> cookies rotacionados ficam no Postgres (Neon).

## CLI do hub

```powershell
.\.venv\Scripts\hub.exe notebooks
.\.venv\Scripts\hub.exe notebooks --online
.\.venv\Scripts\hub.exe ask "pergunta" --destino reforma-tributaria
.\.venv\Scripts\hub.exe ask "pergunta" --destino reforma-tributaria --json
.\.venv\Scripts\hub.exe sources --destino reforma-tributaria
.\.venv\Scripts\hub.exe sources --destino reforma-tributaria --json
.\.venv\Scripts\hub.exe ingest .\dados\entrada --destino reforma-tributaria --dry-run
.\.venv\Scripts\hub.exe ingest .\dados\entrada --destino reforma-tributaria
.\.venv\Scripts\hub.exe doctor --online
```

## Servidor MCP

```powershell
# listar as ferramentas sem subir o servidor
.\.venv\Scripts\hub.exe mcp --listar

# subir por stdio (é o processo que o cliente MCP executa)
.\.venv\Scripts\hub.exe mcp

# fumaça real: cliente MCP por stdio chama catalogo e fontes
.\.venv\Scripts\python.exe scripts\smoke_mcp.py
```

Ferramentas: `catalogo`, `consultar`, `fontes`, `ingerir`. O servidor fala só
com a API HTTP; o token vem do ambiente ou, no PC, de
`dados/hub_api_token.txt`. `HUB_API_URL` ausente usa a URL do Render.

Configuração no cliente (`opencode.json` do projeto já tem esta entrada):

```json
{
  "mcp": {
    "servers": {
      "notebooklm-hub": {
        "type": "local",
        "command": ["D:\\AIDSoluções\\tools\\NotebookLM\\.venv\\Scripts\\hub.exe", "mcp"]
      }
    }
  }
}
```

No PC, o token sai do cofre local (`dados/hub_api_token.txt`); fora do PC,
`HUB_API_TOKEN` e `HUB_API_URL` vão no ambiente do cliente. O servidor está
registrado em `opencode.json` deste projeto (criado com `opencode mcp add`).

## Interface web

```powershell
# interface local para o celular pela Tailscale (injeta o token no repasse)
.\.venv\Scripts\python.exe scripts\ui_local.py --bind 100.115.133.109 --port 8787
# abrir http://100.115.133.109:8787/
```

A interface hospedada fica em `https://notebooklm-hub.onrender.com/` e pede a
chave da API (a mesma de `dados/hub_api_token.txt`); ela fica só na aba do
navegador.

## Ingestão

```powershell
# simular o plano (lista o que seria enviado, pulado ou barrado pelo teto)
.\.venv\Scripts\hub.exe ingest .\dados\entrada --destino reforma-tributaria --dry-run

# enviar de verdade, distribuindo entre os notebooks do destino
.\.venv\Scripts\hub.exe ingest .\dados\entrada --destino reforma-tributaria

# trocar a fonte quando o mesmo nome mudou de conteúdo
.\.venv\Scripts\hub.exe ingest .\dados\entrada\norma.pdf --destino reforma-tributaria --substituir

# conferir o manifesto local (fora do git)
Get-Content -LiteralPath dados\ingest_manifest.json -Raw
```

O teto padrão é 50; `HUB_SOURCE_LIMIT` ou `--teto N` mudam o valor. Na nuvem
está **100** (plano pago do NotebookLM) e os scripts do CGIBS mandam `teto=100`.
A conta precisa ser **Editora** no notebook que recebe documentos.

## API local

```powershell
# HUB_API_TOKEN precisa estar no ambiente; /health é público
$env:HUB_API_TOKEN = (Get-Content -LiteralPath dados\hub_api_token.txt -Raw).Trim()
.\.venv\Scripts\python.exe -m uvicorn notebooklm_hub.api:app --host 127.0.0.1 --port 8799

# exemplos de chamada
curl.exe -s http://127.0.0.1:8799/health
curl.exe -s -H "x-hub-token: $env:HUB_API_TOKEN" http://127.0.0.1:8799/notebooks
curl.exe -s -H "x-hub-token: $env:HUB_API_TOKEN" "http://127.0.0.1:8799/notebooks?online=true"
curl.exe -s -H "x-hub-token: $env:HUB_API_TOKEN" http://127.0.0.1:8799/auth/check
curl.exe -s -H "x-hub-token: $env:HUB_API_TOKEN" "http://127.0.0.1:8799/sources?destino=reforma-tributaria"
curl.exe -s -X POST http://127.0.0.1:8799/ask -H "x-hub-token: $env:HUB_API_TOKEN" -H "Content-Type: application/json" -d '{\"pergunta\":\"...\",\"destino\":\"reforma-tributaria\"}'

# ingestão por multipart (simular e enviar)
curl.exe -s -X POST http://127.0.0.1:8799/ingest -H "x-hub-token: $env:HUB_API_TOKEN" -F "destino=reforma-tributaria" -F "simular=true" -F "arquivos=@dados\entrada\nota.pdf"
curl.exe -s -X POST http://127.0.0.1:8799/ingest -H "x-hub-token: $env:HUB_API_TOKEN" -F "destino=reforma-tributaria" -F "arquivos=@dados\entrada\nota.pdf"

# remover uma fonte enviada por engano
curl.exe -s -X DELETE "http://127.0.0.1:8799/sources/<notebook_id>/<source_id>" -H "x-hub-token: $env:HUB_API_TOKEN"
```

## Ciclo de credencial (quando o vigia avisar)

```powershell
# 1. login novo na conta dedicada (Edge)
.\Login.bat

# 2. exportar só os cookies + versão
.\.venv\Scripts\python.exe scripts\export_cloud_credentials.py
# imprime NOTEBOOKLM_AUTH_VERSAO=<timestamp> — use esse valor no passo 3

# 3. no Render, atualizar NOTEBOOKLM_AUTH_B64 e NOTEBOOKLM_AUTH_VERSAO
#    e reiniciar o serviço
```

A versão é o que faz a credencial nova vencer a que está no banco. Sem
`DATABASE_URL` o hub usa apenas o arquivo local (modo PC).

## Banco (Neon)

| Variável | Uso |
| --- | --- |
| `DATABASE_URL` | URI do projeto Neon `NotebookLM`; liga a persistência |
| `NOTEBOOKLM_AUTH_VERSAO` | marcador de qual credencial é a mais nova |

Conferir o que está guardado:

```sql
SELECT id, versao, length(conteudo) AS bytes, atualizado_em FROM credencial;
```

## Rotinas automáticas (GitHub Actions)

| Workflow | Quando | O que faz |
| --- | --- | --- |
| `keepalive.yml` | a cada 10 min | bate em `/health` para o Render free não dormir |
| `vigia-credencial.yml` | a cada 6h | chama `/auth/check`; se a sessão cair, o job falha e o GitHub avisa |
| `cgibs-resolucoes.yml` | 08:00 e 16:00 (Brasília) | captura resoluções do CGIBS e envia/substitui o volume no notebook Reforma Tributária |

O token usado pelo vigia fica no segredo `HUB_API_TOKEN` do repositório. Para
trocar o token: gerar novo, gravar `dados/hub_api_token.txt`, atualizar a env var
no Render e recriar o segredo do GitHub (cifrado com a chave pública do repo).

### Rotina CGIBS

```powershell
# disparar pela interface do GitHub:
#   Actions -> CGIBS Resolucoes -> Run workflow (marque "So simular" para testar)

# acompanhar as execuções (conta com permissão no repo)
gh run list -R AID-Tec/NotebookLM --workflow cgibs-resolucoes.yml -L 10

# teste local, sem GitHub (não é o disparo oficial)
.\CGIBS\rodar.bat --enviar --simular

# conferir a memória do que já foi capturado
Get-Content .\CGIBS\volumes.json -Raw
Get-Content .\CGIBS\estado.json -Raw
```

O workflow só funciona com `HUB_API_TOKEN` no segredo do repositório. O commit
do robô usa `[skip render]` para não disparar deploy do Render.


## Git

```powershell
$env:GIT_SSH_COMMAND='ssh -i "D:\AIDSoluções\tools\NotebookLM\dados\deploy_key" -o IdentitiesOnly=yes'
git push origin main
```

> O app do GitHub já está instalado em `AID-Tec` para este repositório: **todo
> push na `main` dispara deploy automático** (`trigger=new_commit`). Se o deploy
> não aparecer, confira a instalação do app no Render; o botão manual continua
> disponível no painel.
