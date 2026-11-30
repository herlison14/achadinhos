# Agente de vídeos (Dreamina + reserva) — criado em 30/11/2026

Objetivo (pedido do Herlison): manter a rotina de Reels sem repetir vídeo. O agente propõe cenas NOVAS, ele gera no Dreamina, eu monto e agendo; se o vídeo não chegar a tempo, sai um Reel de reserva renderizado por nós (custo zero).

## Por que o mascote entra primeiro
Dados reais de `dados/metricas.json` (30/11/2026, amostra pequena = pista, não prova): Reels do Binguinho em vídeo tiveram tempo médio assistido de 4,7 a 8,8 s e 59 a 73% de pulo; os Reels de cards com texto, 2,8 a 2,9 s e 87 a 95% de pulo. Exceções: `reel-mascote-bf-daybreak` (87,5% de pulo) e `reel-bf-corre` (90%). Reavaliar a cada 2 semanas com `python3 -I tools/ideias_video.py usados`.

## Ferramentas
`python3 -I tools/ideias_video.py ...`
- `usados`: o que já saiu, com alcance, tempo assistido e % que pulou.
- `lacunas`: dias sem Reel nos próximos 7 (meta: 5 por semana, 20:00).
- `checar "tema" "cena"`: recusa ideia parecida com algo que já saiu (limiar 0,5). Rodar ANTES de pôr ideia na fila.
- `validar`: confere cada ideia aberta (id, legenda, prompt com a imagem de referência, repetição). Rodar antes do commit.
- `fila`: ideias em `dados/dreamina/fila.json` (status: ideia, gerar, agendado, descartada).
- `registrar ID --video ARQ.mp4 --data AAAA-MM-DD --tema "..." --legenda ARQ_OU_TEXTO [--substitui ID_DA_RESERVA]`: confere 9:16 e duração (3 a 90 s), valida a legenda e agenda o Reel. Não publica: quem publica é o `instagram.py`.

## Fluxo
1. **Agente (quarta e sábado, nuvem):** roda `lacunas`, completa a fila (até 5 ideias abertas, com `checar`) e escreve para cada uma: cena, prompt em inglês para o Dreamina, fala curta em português e legenda pronta. Ele me avisa (notificação) só quando há ideia nova para gerar.
2. **Herlison:** no Dreamina, usa o prompt do `fila.json` com `binguinho_referencia.jpg` como primeiro quadro (regra do mascote, `dados/mascote/LEIAME.md`), baixa o `.mp4` e manda no chat.
3. **Eu (no chat):** `registrar` com `--substitui` se já houver reserva no dia, depois `sincronia.py` e `instagram.py testar`, commit e push.
4. **Reserva:** a tarefa "Reels da semana" (domingo 18:52) já completa 5 Reels por semana; por isso os 1 ou 2 dias livres são os que recebem o vídeo do Dreamina. Só se a janela dos próximos 7 dias tiver MENOS de 5 Reels e um dos próximos 2 dias estiver sem Reel e sem vídeo recebido, o agente cria um Reel temático sem preço (`dados/reels.json` + `tools/reels_tema.py`) com tema novo (`checar` antes). Quando o vídeo do Dreamina chegar depois, a reserva é cancelada pelo `--substitui`.

## Regras do vídeo e da legenda
- Sem texto na imagem, sem logo ou nome de loja, sem preço, sem pessoa; só o mascote e cenário.
- Legenda com "Vídeo gerado com IA" e "Publicidade: links de afiliado". Nada de R$, %, desconto, sorteio, "comenta QUERO" ou "curta se".
- A fala em português é opcional: se a voz sair estranha no Dreamina, gerar mudo e eu coloco trilha de `tools/reel_audio.py`.
- A Dreamina não lista direitos comerciais como recurso de plano (fonte: WaveSpeed, 30/11/2026): não usar marca, rosto ou personagem de terceiros.

## Ligação automática com o Dreamina (NÃO ativada)
Só existe serviço de terceiros (useapi.net, ~US$ 15/mês, "experimental", sem vínculo com a ByteDance), que usa a conta e os créditos dele. Decisão do Herlison em 30/11/2026: começar manual e sem custo. Não conectar conta, token ou assinatura sem ele pedir.
