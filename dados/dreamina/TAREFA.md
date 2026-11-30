# Tarefa agendada "Prompt diário do Dreamina (Binguinho)"

CRIADA em 30/11/2026 (pedido do Herlison): todos os dias às 20:26 (America/Sao_Paulo), na nuvem, notificação push ligada, sem exigir o computador dele. Id da tarefa: trig_01FJoGNppG2HHhQzVDqudgGg.

O que faz a cada execução:
1. Escolhe a próxima ideia de `fila.json` sem `enviado_em` (por data_alvo) e descarta ideia vencida sem vídeo.
2. Repõe o estoque: mantém 3 ou mais ideias abertas além da do dia, sempre com `checar` (não repetir) e `validar` (2 clipes somando 16 a 18 s, fala sem número nem inglês, Binguinho sem acessório que cubra o rosto, nada de texto escrito pela IA).
3. Monta o arquivo `prompt_dreamina_AAAA-MM-DD.txt` com `ideias_video.py prompt ID` (prompts em português), entrega com SendUserFile e avisa por notificação; grava `enviado_em`.
4. Reserva: só cria Reel temático sem preço se a janela de 7 dias tiver menos de 5 Reels e um dos próximos 2 dias estiver vazio (a tarefa de domingo "Reels da semana" já completa 5 por semana).
5. `instagram.py testar`, `sincronia.py`, commit e push.

Para mudar o horário ou pausar: editar a tarefa no app (ou `update_trigger`). O texto completo do prompt da tarefa está salvo na própria tarefa.
