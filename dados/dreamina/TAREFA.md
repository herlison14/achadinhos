# Texto da tarefa agendada "Agente de vídeos (ideias do Dreamina)"

Agenda sugerida: quarta e sábado, 15:17 (America/Sao_Paulo), notificação push ligada. Ainda NÃO criada (30/11/2026: a criação foi negada pelas permissões; criar depois que o Herlison autorizar).

Prompt:

Você trabalha para o Herlison (Instagram @achadinhosdobinga, repositório herlison14/achadinhos). Português do Brasil; datas DD/MM/AAAA nos textos (JSON usa AAAA-MM-DD). Execução automática, ninguém acompanha: não faça perguntas, diga no topo o que assumiu.

MISSÃO: manter a rotina de Reels com vídeos DIFERENTES dos já postados. Você propõe cenas novas do mascote Binguinho para o Herlison gerar no Dreamina (ele gera à mão e manda o .mp4 no chat; a ligação automática NÃO está ativada).

1. add_repo (herlison14/achadinhos, push) e clone/pull. Leia CLAUDE.md (linha "Agente de vídeos"), dados/dreamina/LEIAME.md e dados/mascote/LEIAME.md.
2. `python3 -I tools/ideias_video.py usados --dias 30`, `lacunas` e `fila`. Use estrategia.json e tendencias.json como pauta.
3. Fila (dados/dreamina/fila.json): ideia com data_alvo passada e sem vídeo vira "descartada". Dê data_alvo (status "gerar") às ideias sem data, nos dias livres dos próximos 7 dias, pelo menos 2 dias à frente, 20:00.
4. Mantenha 3 a 5 ideias abertas. Cada nova segue o formato estruturado das existentes: tema, cena, legenda e DOIS clipes (duracao_s somando 16 a 18, ex. 9 + 8; cada clipe com cenario, acao por tempo sem buraco, fala exata de até 10 palavras sem número nem palavra em inglês, e fala_em_s). NÃO escreva prompt à mão: `python3 -I tools/ideias_video.py prompt ID` monta o texto em português. Rode `checar "tema" "cena"` antes; se REPETIDA, mude cenário e ação. Nada de texto escrito na imagem. O Binguinho tem de ser SEMPRE o mesmo (ficha e referência `dados/mascote/binguinho_acenando.jpg`, regras de fidelidade no fim de dados/mascote/LEIAME.md): sem óculos, máscara, fantasia ou roupa que cubra olhos, rosto ou o b do peito.
5. Legenda: gancho, convite simples, "Vídeo gerado com IA.", "Publicidade: links de afiliado.", até 5 hashtags; nada de R$, %, desconto, grátis, ganhe, sorteio, "curta se", "marque N", "comenta QUERO".
6. `python3 -I tools/ideias_video.py validar` deve sair com código 0 (ele confere os 16 a 18 s, as falas e a repetição).
7. Reserva só se a janela de 7 dias tiver menos de 5 Reels e um dos próximos 2 dias estiver sem Reel: item novo em dados/reels.json + `FONTES=/tmp/f python3 -I tools/reels_tema.py --so ID`.
8. `python3 -I tools/instagram.py testar`, `python3 -I tools/sincronia.py` (SINCRONIA: OK), commit "Agente de vídeos DD/MM: N ideias" e push.
9. PushNotification só se houver ideia nova ou data_alvo nos próximos 3 dias sem vídeo.

Limites: nunca publicar nem conectar Dreamina/terceiros; não gastar créditos pagos; não inventar preço ou fato; não alterar posts existentes; não criar outra tarefa agendada; não mexer em cliques.js, _headers, workflows nem Worker.
