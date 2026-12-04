# Celular-servidor do Achadinhos (Redmi, Termux)

Desde 04/12/2026 o servidor é o **Redmi do Herlison** (antes o plano era o S20 FE antigo). Ele fica ligado 24 h, lê o preço de cada
oferta com o IP de casa (as lojas bloqueiam a nuvem), alimenta o `vigia.py` e é controlado por um bot privado no Telegram.

| Peça | Arquivo | O que faz |
|---|---|---|
| Conferidor de preços | `tools/conferidor_celular.py` | Lê preços, calibra as lojas, grava, `vigia build`, `sincronia`, push |
| Bot de controle | `tools/celular_bot.py` | `/status /fila /auditoria /teste /conferir /log /atualizar /reiniciar`; só atende o seu chat |
| Rotinas | `tools/celular_rotinas.sh` | `guarda` (a cada 30 min), `conferir`, `teste`; trava para não colidir |
| Instalador do servidor | `tools/celular_servidor.sh` | Pacotes, GitHub, bot, serviço, início automático, cron |
| Instalador só do conferidor | `tools/instalar_celular.sh` | Instala e roda o teste; `--agendar` delega ao servidor |

## 1) Preparar o Redmi (uma vez, ~10 min)
1. Instalar **Termux**, **Termux:Boot** e **Termux:API** pelo **F-Droid** (os três da mesma fonte; a versão da Play Store está desatualizada e não mistura).
2. Abrir o **Termux:Boot** uma vez (ele se registra para rodar no boot).
3. Nas configurações do Android/MIUI/HyperOS (o nome muda conforme a versão): Apps > Termux > **Economia de bateria: Sem restrições**, **Inicialização automática: ligada**, e **travar o Termux nos apps recentes** (cadeado no cartão). Repetir para Termux:Boot.
4. Opções do desenvolvedor (Android 12 ou mais): **"Desativar restrições de processos filhos"**, senão o Android encerra o cron e o bot em segundo plano.
5. Bateria: se o aparelho tiver **limite de carga (80%)**, ligar. Celular ligado direto na tomada o tempo todo esquenta e estufa a bateria; tirar a capinha ajuda.
6. Wi-Fi sempre ligado, inclusive com a tela apagada. Não usar "Limpar tudo" nos recentes.

## 2) Instalar o servidor (no Termux)
```
pkg update -y && pkg install -y git
git clone https://github.com/herlison14/achadinhos ~/achadinhos && bash ~/achadinhos/tools/celular_servidor.sh
```
O script pede: (a) login do GitHub (código no navegador); (b) o **token de um bot NOVO** do @BotFather, só de controle, digitado sem aparecer na tela; (c) um `/start` seu para o bot, que pareia o seu chat. O token e o chat ficam em `~/.achadinhos.env` (permissão 600), só no celular.
**Não use o token do bot do canal/site** (@achadinhosbinga_bot): ele tem webhook no Cloudflare e o Telegram não deixa dois ouvirem ao mesmo tempo (o pareamento avisa se for esse).

## 3) Validar a conferência de preços (regra: só agenda depois de validar)
1. No Telegram, mande `/teste`: lê até 150 itens, calibra as lojas e **não grava nada**. O bot devolve o "Resumo por loja".
2. Mande esse resumo ao Claude. Quando ele validar: `bash ~/achadinhos/tools/celular_servidor.sh --agendar-conferidor` liga **07:30 e 17:30** (120 itens por rodada; ~240/dia, o que cobre o catálogo em 2 dias). Para desligar: `--desagendar-conferidor`.
3. Sem o teste, o `--aplicar` se recusa a rodar (proteção do conferidor).

## Dia a dia
- `/status`: último conferidor, idade do log, auditoria (ALTO/MÉDIO), próximo post, último commit local.
- O **vigia** (cron a cada 30 min) puxa o repositório, reinicia o bot se ele parar e avisa **uma vez** quando a auditoria tiver ALTO novo ou o conferidor agendado ficar mais de 30 h parado.
- Depois de reiniciar o celular, o Termux:Boot sobe o serviço sozinho (em alguns aparelhos só depois do primeiro desbloqueio). O bot avisa "Servidor ligado".
- Logs: `~/conferidor.log` (gira em 2 MB), `~/guarda.log`, `~/rotinas.log`. CSVs: `~/achadinhos-saida/`.

## O que o celular NÃO faz (de propósito)
- Shopee, AliExpress (navegador logado) e adidas (termos proíbem leitura automática) continuam na rotina do computador.
- Reels com Remotion (precisa de Node + Chrome), Instagram, Telegram do canal e anúncios continuam nos fluxos do GitHub e nos Workers da Cloudflare.
- Não corrige legenda/card de post agendado: se o preço mudou, o item fica PRESO e a rotina do Claude ajusta.

## Conferidor: uso e proteções (todas verificadas no simulador)
- Teste (calibra; não grava): `python3 -I tools/conferidor_celular.py --limite 150`
- De verdade: `python3 -I tools/conferidor_celular.py --aplicar --limite 120` (grava, `vigia build`, `sincronia`, commit e push; se a sincronia falhar, desfaz).
- **Calibração:** o teste compara a leitura com o preço já registrado e só libera as lojas em que >= 70% batem (até 2%). Loja nova na fila é liberada sozinha para a rodada seguinte se tiver >= 8 leituras e >= 80% fiéis; loja que deixa de bater (< 50%) é travada até novo teste.
- **Item em post/Story agendado:** se o preço mudou fica PRESO; se não mudou, só renova a data.
- **Corrida com outros robôs:** se o push for recusado, refaz tudo sobre a versão nova e descarta linha de item que outro robô acabou de atualizar.
- **Heartbeat:** `dados/celular.json` (só contagens) mostra se o celular está vivo.
- Variação acima de 25% não é gravada (`--limite-variacao 0.4` para ampliar): na Black Friday, quedas grandes legítimas aparecem em "CONFERIR À MÃO".
- Amazon e lojas Awin são lidas pela página da loja (sem clicar no link de afiliado); `meli.la` é aberto uma vez e o destino fica em cache (`~/.achadinhos_cache_urls.json`).

## Simulador (ambiente de teste)
`python3 -I tools/simulador_celular.py` (ou `S2 S5`...): monta GitHub falso, celular, outro escritor e lojas falsas (captcha, 403/429, 500, lento, esgotado, preço de tabela x Pix, variantes) e roda 17 cenários / 53 verificações sobre o código real. Rodar de novo sempre que mexer no conferidor, no `vigia.py` ou no publicador. Ele NÃO prova que as lojas reais aceitam o celular nem que o HTML real bate com os extratores: isso só o teste no celular responde.
O bot e as rotinas (`celular_bot.py`, `celular_rotinas.sh`) foram testados contra um Telegram falso (comandos, chat alheio ignorado, pareamento, 409, aviso sem repetir, trava de rodada); o que só o aparelho responde é o comportamento do Android/HyperOS em segundo plano.

## Segurança
- Segredos (`CONTROLE_TOKEN`, `CONTROLE_CHAT`) só em `~/.achadinhos.env`; nunca no repositório (a `sincronia.py` varre e falha se achar), nunca no chat.
- O bot só atende o chat pareado e só executa uma lista fechada de comandos; texto digitado nunca vira comando de shell.
- O token de push do GitHub fica no `gh` do celular. Se o celular for perdido: revogar em GitHub > Settings > Applications.
