# Plano de troca: Render para Railway

Situação em 2026-12-30: **em andamento**. O Render suspendeu o serviço por falta de horas
em 2026-12-29 à noite. A conta do Railway está vazia (há projeto livre). Passos 1 a 5
feitos: serviço no ar, login do Google aceito. Faltam uma pergunta real, publicar a Cobrança
com o endereço novo, achar o endereço usado pela Reforma e manter o Render suspenso.

## Quando usar

| Sinal | Causa | O que fazer |
|---|---|---|
| `/health` não responde nem depois de 2 min, e o painel do Render mostra o serviço suspenso ou as horas grátis esgotadas | Limite de horas | Este plano |
| `/health` responde 200 e `/auth/check` dá 503 | Login do Google | Não é o limite: ver a sessão em `STATUS.md`. Trocar de serviço não resolve |
| Primeira resposta leva até 1 min e depois funciona | Serviço acordando | Nada, é o normal do plano grátis |

O Render dá 750 h por mês, somadas entre todos os serviços da conta. Em 2026-12-29 já
eram 710,68 h, e podem acabar em 30 ou 31/12 (estimativa). Voltam a 750 no dia 1º. O
maior gasto parece ser o `n8n-aid`, que fica ligado direto (a confirmar no painel).
Fazer ele dormir, ou tirá-lo da conta, também resolve sem trocar a ajuda de lugar.

## Por que o Railway

Consultado em 2026-12-29; reconferir antes de trocar.

- [Plano grátis](https://docs.railway.com/pricing/free-plan): US$ 5 de uso por mês, sem
  cartão. Quando acaba, o serviço para até o mês seguinte.
- Limites: **1 projeto**, 3 serviços, 1 vCPU e 0,5 GB por serviço, sem escolher a região.
- Dorme após 5 a 10 min **sem tráfego de saída** e acorda no próximo pedido.
- Descartados: GitHub Actions (proíbe uso como servidor), Cloudflare grátis (10 ms de
  processamento), Vercel grátis (só uso não comercial). Reserva: Google Cloud Run, que
  pede cartão.

Não confirmado: o plano da conta do dono e se o projeto grátis está livre; os termos
completos sobre uso por empresa; se 0,5 GB basta; se o Google aceita o login de lá.

## Passos

1. O dono entra no Railway. Conferir o plano e se há projeto livre. Ocupado: parar e avisar.
2. No código: `renovar_sessao()` roda a cada 10 min e é tráfego de saída, então pode
   impedir o serviço de dormir. Trocar por conferência ao acordar e antes da pergunta,
   com testes.
3. Criar o serviço a partir deste repositório, com os comandos do `render.yaml` e a
   opção de dormir ligada. O banco continua no Neon.
4. O dono cola os valores (nunca pela conversa): `DATABASE_URL`, `HUB_API_TOKEN`,
   `HUB_SOURCE_LIMIT`, `NOTEBOOKLM_AUTH_B64`, `NOTEBOOKLM_AUTH_VERSAO`,
   `NOTEBOOKLM_MASTER_TOKEN_B64`, `PYTHON_VERSION`.
5. A sessão fica no banco e não pode ser usada nos dois lugares. Suspender o Render
   durante o teste; a ajuda fica fora do ar nesse tempo.
6. Testar no endereço novo: `/health`, `/auth/check`, `POST /auth/recriar` e uma pergunta
   real. Se o Google recusar: suspender o Railway e religar o Render.
7. Trocar o endereço em: `keepalive.yml` (desligar), `vigia-credencial.yml`,
   `src/notebooklm_hub/mcp_server.py`, `scripts/ui_local.py`, `CGIBS/`, `README.md`,
   `docs/COMANDOS.md`, `CobrancaAnDes/wrangler.toml` (publicar) e na ajuda da Reforma
   Tributária (endereço usado por ela a localizar).
8. Deixar o serviço do Render suspenso, sem apagar, até a ajuda passar uma semana bem.
