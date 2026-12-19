# Muse (Meta) — prompts para o Achadinhos do Binga (19/12/2026)

Uso manual: o Herlison gera no app Meta AI / Muse e manda o arquivo no chat. Eu monto card, Reel ou Story
(Nº do produto, preço conferido, "Publicidade"). Regras: imagem de IA só para fundo ou mascote; foto de produto
é sempre a real da loja; todo vídeo do Binguinho parte de uma imagem de referência (`dados/mascote/`).
Antes de usar, conferir se o Muse está liberado no Brasil e se a licença permite uso comercial.

## 1. Fundo de Natal (vertical 9:16, sem texto)
Fundo vertical 9:16 de Natal, roxo escuro profundo (#291258) com brilho suave, luzes de pisca-pisca amarelas
desfocadas no alto, neve caindo devagar, algumas bolas de Natal douradas e amarelas nas bordas, espaço livre e
limpo no centro para colocar produtos. Estilo 3D suave e moderno, sem texto, sem letras, sem logotipos, sem pessoas.

## 2. Binguinho de Natal (anexar PRIMEIRO binguinho_acenando.jpg, depois binguinho_referencia.jpg)
Use o mesmo personagem das imagens anexas, sem mudar nada nele: uma sacola de compras amarela com duas alças
roxas, rosto desenhado no corpo (olhos grandes castanhos, bochechas rosadas, sorriso aberto), um "b" roxo no peito,
braços e pernas curtos e grossos. Só acrescente um gorro de Papai Noel vermelho na parte de cima da sacola. Pose:
acenando com uma mão, de frente. Fundo roxo escuro liso com neve e luzes amarelas desfocadas. Estilo 3D, vertical 9:16,
sem texto, sem letras.

## 3. Binguinho comemorando (anexar binguinho_comemorando.jpg)
Mesmo personagem da imagem anexa, sem alterar rosto, cores ou proporções, comemorando de braços para o alto com
confete amarelo e roxo caindo, fundo roxo escuro liso. Estilo 3D, vertical 9:16, sem texto.

## 4. Mensagem para colar no Muse (analisar a situação dos vídeos)
Quero criar vídeos curtos de Reels e Stories com um mascote 3D (uma sacola amarela com alças roxas e rosto) para o
Instagram de uma conta de ofertas no Brasil. Antes de gerar qualquer coisa, analise e me diga, de forma objetiva:
1) Você gera vídeo ou só imagem? Qual formato (9:16), duração máxima e resolução?
2) Consegue manter o mesmo personagem em vários vídeos a partir de imagens de referência?
3) Está disponível no Brasil, no meu plano? Quais são os limites de uso e o custo?
4) Posso usar o resultado comercialmente em perfil de afiliado? Há marca-d'água?
5) Gera áudio ou fala em português do Brasil?
6) Qual a melhor forma de pedir para o personagem não mudar entre os vídeos?
Responda em tópicos curtos.


---
## Atualização 19/12/2026 — ficha fixa e rotina diária (Muse)

**Ficha fixa:** o texto oficial está em `dados/muse/FICHA.txt` (e na constante `FICHA_MUSE` de `tools/ideias_video.py`, que monta os prompts). Em conversa nova no Muse: colar a ficha, anexar a imagem-mestra e começar todo pedido com "Aplique a FICHA FIXA DO BINGUINHO". Se o Muse só guardar por conversa, colar de novo a cada vez.

**O que aprendemos no teste de 19/12/2026 (2 clipes de 10 s, 1080x1920, 24 fps):**
- Cada clipe é uma geração nova: o desenho muda entre clipes (alças finas com ilhós, pernas longas, punhos, olhos menores no clipe 2). Clipe 1 foi o mais fiel (alças roxas largas e achatadas, pernas curtas e grossas, mãos com dedos).
- Por isso: clipe 2 sempre parte do ÚLTIMO QUADRO do clipe 1 (anexar a imagem) e eu confiro alças, pernas, mãos, olhos e o b do peito contra a ficha antes de unir. Se mudou, pedir o clipe de novo; nunca juntar clipes de designs diferentes.
- Sem cílios, sem fala, sem texto na imagem, sem "Pixar" nem estilo de marca de terceiros.
- Áudio do Muse não é usado (não dá para eu ouvir e chegou perto de estourar): a montagem troca por trilha original (`unir --trilha`, `tools/reel_audio.py`) e o post entra com `--audio mudo`.
- Os primeiros ~2 s do clipe 2 saem com o personagem pequeno e fora do centro: cortar com `unir --corte-b 2`.
- Texto na tela é nosso (`unir --texto`, fonte Baloo, embaixo, do 0,8 s ao fim); personagem fica no terço de cima.
- A licença de uso comercial, a marca d'água e a exigência de rótulo de IA do Muse NÃO estão confirmadas: o Herlison confere nos termos do Muse e no rótulo "Feito com IA" do Instagram antes de postar.

**Rotina diária (20:00):** a tarefa agendada "Prompt diário do Binguinho (Muse)" roda às 20:26 e manda o par de prompts do dia seguinte (`ideias_video.py prompt ID`, padrão Muse). O Herlison gera os 2 clipes no Muse (manual, não há API) e manda os `.mp4` no chat; eu confiro, junto (`unir ... --trilha --corte-b 2 --texto "..."`) e registro com `registrar ... --audio mudo --origem muse`. O Reel só vira `agendado` com o OK dele; se os clipes não chegarem a tempo, sai o Reel de reserva sem preço das 20:00.
