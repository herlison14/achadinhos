# Agente de vídeos (Dreamina + reserva) — criado em 30/11/2026

Objetivo (pedido do Herlison): manter a rotina de Reels sem repetir vídeo. O agente propõe cenas NOVAS, ele gera no Dreamina, eu monto e agendo; se o vídeo não chegar a tempo, sai um Reel de reserva renderizado por nós (custo zero).

## Por que o mascote entra primeiro
Dados reais de `dados/metricas.json` (30/11/2026, amostra pequena = pista, não prova): Reels do Binguinho em vídeo tiveram tempo médio assistido de 4,7 a 8,8 s e 59 a 73% de pulo; os Reels de cards com texto, 2,8 a 2,9 s e 87 a 95% de pulo. Exceções: `reel-mascote-bf-daybreak` (87,5% de pulo) e `reel-bf-corre` (90%). Reavaliar a cada 2 semanas com `python3 -I tools/ideias_video.py usados`.

## Ferramentas
`python3 -I tools/ideias_video.py ...`
- `usados`: o que já saiu, com alcance, tempo assistido e % que pulou.
- `lacunas`: dias sem Reel nos próximos 7 (meta: 5 por semana, 20:00).
- `checar "tema" "cena"`: recusa ideia parecida com algo que já saiu (limiar 0,5). Rodar ANTES de pôr ideia na fila.
- `validar`: confere cada ideia aberta (id, legenda, 2 clipes que somam 16 a 18 s, ação por tempo sem buraco, fala sem número/inglês/longa, repetição). Rodar antes do commit.
- `prompt ID`: imprime os prompts em português prontos para colar (1 por clipe).
- `unir A.mp4 B.mp4 --saida X.mp4 [--texto "..."]`: junta os clipes e confere 16 a 18 s.
- `fila`: ideias em `dados/dreamina/fila.json` (status: ideia, gerar, agendado, descartada).
- `registrar ID --video ARQ.mp4 --data AAAA-MM-DD --tema "..." --legenda ARQ_OU_TEXTO [--substitui ID_DA_RESERVA]`: confere 9:16 e 16 a 18 s, valida a legenda, exige `--audio ouvido|mudo` e agenda o Reel. Não publica: quem publica é o `instagram.py`.

## Fluxo
Regra do Herlison (30/11/2026): o vídeo final tem de **16 a 18 segundos**, com prompt bem definido em português do Brasil e sem erro de áudio nem de escrita.

1. **Agente (quarta e sábado, nuvem):** roda `lacunas`, completa a fila (3 a 5 ideias abertas, com `checar`). Cada ideia tem **2 clipes** (ex.: 9 s + 8 s = 17 s) com campos fixos: cenário, ação por tempo (de 0 a 3 s: ...), fala exata (até 10 palavras) e o segundo em que ela começa. Um clipe do Seedance 2.0 gera no máximo 15 s (fonte: invideo, ago/2026), por isso 2 clipes; o limite do Seedance 2.5 não está nas páginas que li.
2. **Prompts:** `python3 -I tools/ideias_video.py prompt ID` monta o texto em português, sempre igual (texto de identidade do Binguinho + imagem `dados/mascote/binguinho_acenando.jpg` anexada como referência de personagem, ação por tempo, fala entre aspas, voz infantil brasileira, "nenhum texto escrito na imagem"). Nunca escrever prompt à mão: o `validar` recusa ideia com buraco de tempo, fala com número, caractere estranho, palavra em inglês ou fala longa.
3. **Herlison:** gera o clipe 1; para o clipe 2 usa o último quadro do clipe 1 como primeiro quadro (ou a opção de estender do Dreamina, se a conta tiver). Baixa os 2 `.mp4`, **ouve a voz** e manda no chat.
4. **Eu (no chat):** `unir A.mp4 B.mp4 --saida X.mp4 [--texto "frase"]` junta em 1080x1920, corta em até 18 s e confere 16 a 18 s; olho quadros do vídeo; depois `registrar ... --audio ouvido|mudo` (confere 9:16, 16 a 18 s, legenda, faixa de áudio), `sincronia.py` e `instagram.py testar`, commit e push.
5. **Reserva:** a tarefa "Reels da semana" (domingo 18:52) já completa 5 Reels por semana; por isso os 1 ou 2 dias livres são os que recebem o vídeo do Dreamina. Só se a janela dos próximos 7 dias tiver MENOS de 5 Reels e um dos próximos 2 dias estiver sem Reel e sem vídeo recebido, o agente cria um Reel temático sem preço (`dados/reels.json` + `tools/reels_tema.py`) com tema novo (`checar` antes). Quando o vídeo do Dreamina chegar depois, a reserva é cancelada pelo `--substitui`.

## Como evitar erro de áudio e de escrita
- **Escrita:** a IA não escreve nada na imagem (o prompt proíbe texto, letras e números; cenário sem placas, portinhas lisas). Qualquer frase na tela é escrita por nós com `unir --texto` (fonte Baloo da marca, acentos corretos, conferido em quadro).
- **Áudio:** uma voz só, uma frase curta por clipe, palavras simples, sem número, sem sigla e sem palavra em inglês; a frase vai entre aspas no prompt, com o segundo exato em que começa e 2 s de folga no fim do clipe. Fontes de terceiros (seedance.tv, 28/08/2026) listam português entre os idiomas do Seedance 2.5 e recomendam um falante por cena, frases curtas e revisão por falante nativo; **português do Brasil não está confirmado como idioma oficial** da Dreamina.
- **Eu não consigo ouvir o áudio.** Por isso `registrar` exige `--audio ouvido` (o Herlison ouviu e a voz diz exatamente a fala da ideia) ou `--audio mudo`. Se a voz sair errada, gerar de novo o clipe (a fala não muda) ou usar mudo: eu entro com a trilha de `tools/reel_audio.py` e o texto na tela.
- Antes de agendar, olho 3 quadros do vídeo final e comparo com a referência (cor do amarelo, alças, "b" do peito, olhos abertos, nenhuma letra solta, sem pessoa). Personagem diferente = gerar de novo.

## Regras do vídeo e da legenda
- Sem texto na imagem gerado pela IA, sem logo ou nome de loja, sem preço, sem pessoa; só o mascote e cenário.
- Legenda com "Vídeo gerado com IA" e "Publicidade: links de afiliado". Nada de R$, %, desconto, sorteio, "comenta QUERO" ou "curta se".
- A Dreamina não lista direitos comerciais como recurso de plano (fonte: WaveSpeed, 30/11/2026): não usar marca, rosto ou personagem de terceiros.

## Ligação automática com o Dreamina (NÃO ativada)
Só existe serviço de terceiros (useapi.net, ~US$ 15/mês, "experimental", sem vínculo com a ByteDance), que usa a conta e os créditos dele. Decisão do Herlison em 30/11/2026: começar manual e sem custo. Não conectar conta, token ou assinatura sem ele pedir.
