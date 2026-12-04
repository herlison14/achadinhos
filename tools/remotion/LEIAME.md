# Template Remotion dos Reels de ofertas

Usado por `tools/reel_remotion.py` (não precisa rodar nada aqui à mão).

- Requisitos: Node 18+ e, uma vez, `cd tools/remotion && npm install`.
- O Python manda as ofertas por `--props` (nome, loja, preço, foto), o Nº do produto e a data de conferência.
- Tempos alinhados a 120 bpm: abertura 2,0 s, cada oferta 2,5 s, final 3,0 s (2 a 4 ofertas = 10 a 15 s).
- O áudio NÃO é feito aqui: o Python sintetiza a trilha (`tools/reel_audio.py`) e junta ao vídeo com ffmpeg.
- Chrome: o Remotion baixa sozinho. Se a rede bloquear, aponte um Chrome já instalado com `REEL_CHROME=caminho`.
