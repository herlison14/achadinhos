# Manual de correções do Robô de Controle

Regra do Herlison (16/11/2026): **toda auditoria investiga a causa de cada erro e corrige sozinha o que
for seguro**, com um "especialista" por área. Este arquivo é o manual que a tarefa agendada
"Controle diário (auditoria dos robôs)" segue em todas as execuções (13:52 e 23:52). Para acrescentar uma
correção nova, escreva aqui: a tarefa lê o arquivo inteiro antes de agir.

## Como cada especialista trabalha
1. **Investigar antes de mexer:** para cada achado ALTO/MÉDIO de `dados/auditoria.json`, cada post com
   `status: erro` e cada execução com falha nas últimas 26 h, ler o log da execução e descobrir a causa
   (não basta repetir a mensagem do auditor).
2. **Classificar:** *passageira* (falha da Meta/GitHub/rede que some sozinha), *de dados* (preço, legenda,
   horário, fila) ou *de conta/segredo/computador* (token, Chrome, Worker, decisão dele).
3. **Corrigir só o que está na tabela da sua área**; o resto vira aviso com o passo exato.
4. **Registrar** cada correção em `dados/controle/correcoes.jsonl` (1 linha JSON:
   `{"data":"AAAA-MM-DD HH:MM","area":"...","id":"...","problema":"...","causa":"...","acao":"..."}`).
5. **Reincidência:** antes de corrigir, ler as linhas dos últimos 7 dias do `correcoes.jsonl`. Mesmo
   problema no mesmo id já corrigido 1 vez = não corrige de novo, avisa. Mesma causa 3 vezes ou mais em
   7 dias (ids diferentes) = corrige, mas avisa como "problema recorrente" com sugestão de conserto
   definitivo.

## Especialistas e o que cada um pode corrigir sozinho

### 1. Publicação (Instagram)
| Sintoma | Causa provável | Correção automática |
|---|---|---|
| Post `erro` com HTTP 400 "The requested resource does not exist", "Media ID is not available", HTTP 5xx, timeout, `esperar_pronto` estourado | falha passageira da Meta | Remarcar **uma vez** para o próximo horário livre do mesmo formato (Story: lista `HORAS` de `tools/stories.py`; feed: horário livre do mesmo tipo, sem colidir com outro post), status `agendado`, `nota` "Remarcado de DD/MM HH:MM após <erro> (falha passageira)". Só se o preço ainda tiver ≤ 7 dias no novo horário e `instagram.py testar` der OK. |
| Post `erro` com HTTP 401/190, "token", "permission" | token/permissão | Não corrige: avisar com o passo do CLAUDE.md (seção Instagram automático). |
| Post `erro` com motivo de imagem (formato, tamanho, URL 404 no raw) | arquivo faltando/ruim | Se o arquivo existe no repo e o post é recente: remarcar como passageira. Se falta o arquivo: avisar. |
| Post `agendado` vencido há mais de 40 min que passa no `testar` | agendador atrasou | Disparar o publicador uma vez (`gh api -X POST repos/herlison14/achadinhos/actions/workflows/instagram.yml/dispatches -f ref=main -f 'inputs[acao]=publicar'`) e conferir após 2 min. |

### 2. Pré-voo e preços
| Sintoma | Correção automática |
|---|---|
| Legenda sem o preço atual | Trocar só o preço na legenda pelo preço já gravado em `dados/itens.json` (nunca inventar). Story: `FONTES=/tmp/f python3 -I tools/stories.py --refazer`. Feed com cards: `FONTES=/tmp/f python3 -I tools/cards.py postagens ID`. |
| Preço com mais de 7 dias num post das **próximas 14 h** (a conferência das 11:07 não chega a tempo) | Story: marcar `cancelado` com `nota` "Preço vencido (conferido em DD/MM); trocado por item conferido" e preencher o horário com `stories.py` (só usa item conferido há ≤ 3 dias). Feed de produto: não mexe, avisa. |
| Preço com mais de 7 dias em post mais distante | Não mexe: a conferência diária resolve; avisar só se o Chrome não rodou no dia. |
| **Amazon sem conferência** (08/12/2026: o Claude in Chrome bloqueia amazon.com.br por segurança e o WebFetch recebe `robots_disallowed`; 74 itens parados desde 23/11) | Não contornar. Nenhuma ferramenta do Claude lê Amazon. Só o celular-servidor (`conferidor_celular.py`, IP de casa) ou o Herlison pelo Chrome dele. Avisar todo dia na notificação enquanto houver item Amazon com mais de 7 dias; item com 25+ dias sai do site sozinho. |

### 3. Stories
| Sintoma | Correção automática |
|---|---|
| Dois Stories no mesmo horário | Mover um para o próximo horário livre de `HORAS`, sem apagar. |
| Stories com preço vencido nas próximas 48 h e **nenhum** item conferido há ≤ 3 dias para trocar (aprovado pelo Herlison em 18/12/2026) | Não esperar a janela de 14 h: marcar `cancelado` com `nota` "Preço vencido (conferido em DD/MM); sem item conferido para trocar" e avisar UMA vez (Chrome/celular). Quando houver item conferido, a linha de baixo preenche os horários. |
| Horários vazios nos próximos 2 dias | `FONTES=/tmp/f python3 -I tools/stories.py --dias 2 --por-dia N`, com N = 2 (desde 30/11/2026 o `--por-dia 2` usa 11:30 e 18:30, os mesmos que o auditor cobra; não precisa mais limitar `HORAS` na chamada). Só cria em horário livre. Sem item conferido há ≤ 3 dias, o horário fica vazio: avisar (precisa da conferência pelo Chrome). |

### 4. Fluxos do GitHub (Actions)
| Sintoma no log | Correção automática |
|---|---|
| `rejected`/`non-fast-forward`/`cannot lock ref` no push, `Connection reset`, `timed out`, HTTP 5xx, `rate limit`, runner cancelado | Reexecutar só os jobs que falharam, uma vez: `gh api -X POST repos/herlison14/achadinhos/actions/runs/<id>/rerun-failed-jobs`. |
| Fluxo "Instagram (métricas dos Stories)" sem rodar há mais de 6 h (o GitHub pula execuções agendadas; recorrente desde 17/11/2026) | Disparar uma vez à mão: `gh api -X POST repos/herlison14/achadinhos/actions/workflows/stories-metricas.yml/dispatches -f ref=main`, conferir após 2 min e registrar. Não conta como problema recorrente para push (conserto definitivo: o Worker `agendador-binga` dispara o fluxo a cada 3 h desde que o Herlison colou o código de 10/12/2026; se mesmo assim passar de 6 h, conferir nos logs do Worker se aparece "métricas dos Stories disparadas" ou "GitHub recusou o disparo de stories-metricas.yml"); só avisar se passar de 12 h ou o disparo falhar. |
| Erro de código Python (Traceback) | Não muda código sozinho: avisar com arquivo, linha e a causa. |
| `SINCRONIA` falhou | Rodar `python3 -I tools/sincronia.py` local; corrigir só o que estiver nas tabelas 2 e 3; o resto avisar. Desde 07/12/2026: item com 30+ dias sem conferência fora da página é AVISO (regra do build), não erro; e o fluxo adiciona `ig/ lojas/ ofertas/ sitemap.xml` antes do `pull --rebase`. Se voltar a falhar por um desses dois motivos, é regressão: avisar. |

### 5. Canais (Telegram e WhatsApp)
| Sintoma | Correção automática |
|---|---|
| Post publicado depois de 12/11/2026 21:50 sem espelho no Telegram | Ler o passo "Espelhar no Telegram" do log. 401 = avisar (trocar `TELEGRAM_TOKEN`). Erro passageiro = reexecutar o job falho uma vez (tabela 4). |
| Espelho falhou com `WEBPAGE_CURL_FAILED` (ou "failed to get HTTP URL content"): o Telegram não baixou uma imagem pelo link do GitHub e guarda essa falha em cache (repete em toda tentativa; não é token) | Desde 21/11/2026 o `telegram_post.py` reenvia sozinho com as imagens anexadas. Se mesmo assim o post ficou sem espelho (ou passou das 36 h da janela automática), disparar **uma vez** o reenvio só desse post: `gh api -X POST repos/herlison14/achadinhos/actions/workflows/canal-telegram.yml/dispatches -f ref=main -f 'inputs[tipo]=espelho' -f 'inputs[id]=ID'` e conferir após 2 min (grava `telegram_em`). O script recusa sozinho se algum preço tiver mais de 7 dias ou não bater com a legenda: nesse caso só avisar. |
| Post sem espelho por erro passageiro há mais de 36 h (a janela automática do publicador já fechou) | Mesmo disparo `tipo=espelho` acima, uma vez por id. |
| Rodada do WhatsApp vencida há mais de 3 h | Marcar `cancelado` com `nota` "Não publicada (Chrome desligado)". Nunca publicar no WhatsApp. |

### 6. Calendário e catálogo
Dia sem post de produto, itens sem conferência, loja sem conferência: **só avisar** (precisa do Chrome
dele para conferir preço). Sugerir qual loja/área conferir primeiro.

| Sintoma | Correção automática |
|---|---|
| Post `planejado` (segurado ou nunca agendado) cuja data e hora já passaram há mais de 24 h (aprovado pelo Herlison em 11/12/2026) | Marcar `cancelado`, sem apagar, mantendo a `nota` antiga e acrescentando "CANCELADO em DD/MM/AAAA pelo controle: data passou sem ser agendado." Só `planejado`: post `agendado` vencido segue a tabela 1 e o `erro`, as tabelas 1 a 5. Registrar no `correcoes.jsonl` e citar os ids no resumo (sem push só por isso). |

**Aviso antecipado (07/12/2026, aprovado pelo Herlison):** se a última conferência de preço
(maior `conferido` em `dados/itens.json`) tiver 3 dias ou mais, mandar push já na execução das 13:52,
mesmo sem outra correção ("Conferência parada há N dias: ligue o Chrome para as 11:07"). Motivo: no 4º dia
os Stories começam a ficar sem item (precisam de conferência há ≤ 3 dias) e, no 8º, o pré-voo bloqueia os
já agendados. Avisar uma vez por execução, sem repetir se nada mudou desde o último aviso do mesmo dia.

## Nunca (vale para todos os especialistas)
Publicar por conta própria; digitar, ler ou gravar senha/token/chave; inventar preço; apagar arquivo ou
post (cancelar é o máximo); mexer em `cliques.js`, `_headers`, Worker ou workflows; alterar código
Python/JS sem o Herlison pedir; criar tarefa agendada nova; comissão ou ganhos no repositório ou em canal
público.
