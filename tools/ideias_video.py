#!/usr/bin/env python3 -I
"""Agente de vídeos: memória do que já saiu, lacunas da semana e entrada dos vídeos feitos no Dreamina.

Comandos (tudo local, sem rede, sem preço):
  usados   [--dias N]            lista os vídeos (Reels e Stories em vídeo) já publicados/agendados, com alcance e tempo médio assistido
  lacunas  [--dias N] [--desde AAAA-MM-DD]
                                 dias sem nenhum Reel e Reels por semana (meta: 5/semana, 20:00)
  checar   "tema" ["cena"]       compara uma ideia com tudo que já saiu; sai com código 1 se parecer repetida (>= 0,5)
  fila                           mostra dados/dreamina/fila.json (ideias esperando o vídeo do Herlison)
  validar                        confere cada ideia aberta da fila (id, legenda, prompt, repetição entre elas); código 1 se algo falhar
  prompt   ID [--ferramenta muse|dreamina]
                                 imprime os prompts em português do Brasil (1 por clipe); padrão Muse (ficha fixa, sem fala, 10 s por clipe)
  unir     A.mp4 B.mp4 --saida ARQ.mp4 [--texto "..."] [--pos baixo|topo] [--trilha] [--corte-b S] [--ate 17.5]
                                 junta os 2 clipes em 1080x1920/30 fps, corta em até 18 s e confere 16 a 18 s;
                                 --texto escreve uma frase na tela (fonte da marca) em vez de depender da IA para escrever.
  registrar ID --video ARQ.mp4 --data AAAA-MM-DD [--hora 20:00] --tema "..." --legenda ARQ_OU_TEXTO --audio ouvido|mudo [--substitui ID_RESERVA]
                                 confere o mp4 (9:16, 16 a 18 s), valida a legenda e põe o Reel na fila de publicação.
                                 --audio ouvido = o Herlison ouviu e a voz bate com a fala da ideia; mudo = sem voz (entra trilha).
                                 --substitui cancela o Reel de reserva do mesmo dia (para não sair 2 no mesmo horário).

Regras que o agente segue (CLAUDE.md): nada de preço, desconto, sorteio, isca de engajamento ou "comenta QUERO";
legenda com "Vídeo gerado com IA" e "Publicidade: links de afiliado"; mascote sempre a partir das imagens de
referência em dados/mascote/. Este arquivo NÃO publica nada: quem publica é o tools/instagram.py.
"""
import argparse, datetime as dt, json, os, re, shutil, subprocess, sys, unicodedata

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POSTS = os.path.join(RAIZ, 'dados', 'posts.json')
METR = os.path.join(RAIZ, 'dados', 'metricas.json')
REELS_TEMA = os.path.join(RAIZ, 'dados', 'reels.json')
FILA = os.path.join(RAIZ, 'dados', 'dreamina', 'fila.json')
LIMIAR = 0.5
META_REELS_SEMANA = 5
PROIBIDO = [r'R\$', r'\d\s?%', r'curta se', r'marque \d', r'sorteio', r'ganhe', r'de graça', r'grátis', r'desconto',
            r'imperdível', r'últimas unidades', r'comenta\w*\s+["“]?quero', r'comente\s+["“]?quero']
PARADAS = set('''a o as os um uma uns umas de da do das dos em no na nos nas por para pra pro com sem e ou que se
ao aos à às é ser tem tá ta vai vem como mais muito já so só te seu sua seus suas meu minha video vídeo reel
reels story stories ia dreamina mascote binguinho voz crianca criança trilha gerado gerada'''.split())

DUR_MIN, DUR_MAX = 16.0, 18.0          # duração final do vídeo (pedido do Herlison, 30/11/2026)
CLIPE_MIN, CLIPE_MAX = 4, 15           # um clipe do Seedance 2.0 aceita de 4 a 15 s por geração
FALA_MAX_PALAVRAS = 10
INGLES = set('''the and with scene video link ok okay hello hi wow yeah yes shopping black friday sale click
cool nice love now free'''.split())
IDENTIDADE = ('o Binguinho: uma sacola de compras amarela, de acabamento 3D liso e brilhante, retangular e um pouco mais larga em cima, '
              'com duas alças arredondadas roxo-escuras, olhos grandes e redondos castanhos com brilho branco, sobrancelhas finas e arqueadas, '
              'bochechas rosadas, boca aberta sorrindo com a língua rosa, um b arredondado roxo-escuro no centro do peito, braços curtos '
              'amarelos com mãos simples e pernas curtas amarelas com pés arredondados, sem sapatos')
PREFIXO = ('Use a imagem anexada como referência do personagem e mantenha exatamente o mesmo personagem, ' + IDENTIDADE + '. '
           'Nunca mude as cores, o formato, o rosto nem as proporções, e nunca cubra os olhos nem o b do peito. '
           'Formato vertical 9:16, animação 3D fofa, luz quente e aconchegante, câmera suave.')
PREFIXO_CONT = ('Continue a cena do clipe anterior: o PRIMEIRO QUADRO é o último quadro do clipe 1. Mantenha o mesmo cenário, '
                'a mesma luz e exatamente o mesmo personagem, ' + IDENTIDADE + '. Nunca mude as cores, o formato, o rosto nem as proporções. '
                'Formato vertical 9:16, animação 3D fofa, câmera suave.')
# --- Muse (Meta), ferramenta principal desde 19/12/2026: clipes de ~10 s, sem fala (a trilha e o texto são nossos) ---
CLIPE_MAX_MUSE = 10
FICHA_MUSE = ('FICHA FIXA DO BINGUINHO (nunca mudar): sacola de compras amarela 3D em formato de trapézio, mais larga em cima e um pouco mais estreita '
              'embaixo, com a dobra da sacola visível na lateral; duas alças roxas largas e achatadas, tipo fita grossa (nunca argolas finas, nunca ilhós); '
              'rosto desenhado no corpo, com olhos grandes e redondos castanhos com brilho branco e SEM cílios, sobrancelhas finas e arqueadas, bochechas '
              'rosadas e sorriso aberto com a língua rosa; um b roxo minúsculo no centro do peito, sempre legível; braços curtos e grossos com mãos '
              'arredondadas de dedos curtos e polegar (nunca punho sem polegar); pernas curtas e grossas com pés arredondados, sem sapato; amarelo da marca '
              '(#FFC93B) e roxo escuro (#291258)')
PREFIXO_MUSE = ('Aplique a FICHA FIXA DO BINGUINHO e use a imagem-mestra anexada como referência, sem mudar nada no personagem. ' + FICHA_MUSE + '. '
                'Se o cenário não for descrito, use fundo roxo escuro liso. Proibido: mudar o formato do corpo, trocar as alças, alongar ou afinar as pernas, acrescentar cílios, mudar as cores, virar outro objeto ou bicho, '
                'estilo de marca ou personagem de terceiros. Vertical 9:16 (1080x1920), animação 3D suave e moderna, câmera parada ou com movimento bem leve, '
                'personagem inteiro no quadro.')
PREFIXO_CONT_MUSE = ('Continue exatamente do quadro anexado, que é o último quadro do clipe 1: use-o como primeiro quadro e mantenha o mesmo cenário, a mesma luz e o mesmo '
                     'personagem sem alterar nada, conforme a ficha. ' + FICHA_MUSE + '. Vertical 9:16 (1080x1920), animação 3D suave e moderna.')
SUFIXO_MUSE = ('Restrições: sem nenhuma fala, sem texto escrito na imagem, sem letras, sem números, sem logotipos nem marcas, sem pessoas. '
               'Pode ter música de fundo animada e efeitos sonoros leves (o som será trocado depois). Um movimento principal por vez, sem cortes de cena.')
PROIBIDO_NO_PERSONAGEM = ['óculos', 'oculos', 'máscara', 'mascara', 'capuz', 'fantasia', 'roupa', 'vestido', 'capacete', 'sapato', 'tênis']
SUFIXO = ('Áudio: uma única voz infantil brasileira, alegre e clara, falando português do Brasil, sem cantar, '
          'devagar e bem articulada, dizendo somente a frase indicada. Trilha instrumental suave ao fundo, em volume baixo. '
          'Efeitos sonoros leves e coerentes com a ação. Restrições: nenhum texto escrito na imagem, sem legendas, '
          'sem letras, sem números, sem logotipos nem marcas, sem pessoas, nenhuma outra fala além da frase indicada.')


def montar_prompt(f, n, ferramenta='muse'):
    c = f['clipes'][n]
    if ferramenta == 'muse':
        d = min(c['duracao_s'], CLIPE_MAX_MUSE)
        return '\n'.join([PREFIXO_MUSE if n == 0 else PREFIXO_CONT_MUSE,
                          'Duração: %d segundos (se o Muse entregar 10 s, tudo bem: eu corto na montagem).' % d,
                          'Cenário: %s.' % c['cenario'],
                          'Ação: ' + ' '.join('De %s a %s s: %s.' % (a['de'], a['ate'], a['texto']) for a in c['acao']),
                          'Termine o clipe de frente para a câmera, sorrindo, em posição estável.' if n == 0 else 'Termine de frente, sorrindo e acenando.',
                          SUFIXO_MUSE])
    partes = [PREFIXO if n == 0 else PREFIXO_CONT,
              'Duração: %d segundos.' % c['duracao_s'],
              'Cenário: %s.' % c['cenario'],
              'Ação: ' + ' '.join('De %s a %s s: %s.' % (a['de'], a['ate'], a['texto']) for a in c['acao']),
              'Fala: aos %s s o Binguinho diz, em português do Brasil, exatamente: “%s”' % (c['fala_em_s'], c['fala']),
              SUFIXO]
    return '\n'.join(partes)


def erros_clipes(f):
    e = []
    cl = f.get('clipes') or []
    if len(cl) != 2: return ['precisa de exatamente 2 clipes (ex.: 9 s + 8 s)']
    total = sum(c.get('duracao_s', 0) for c in cl)
    if not DUR_MIN <= total <= DUR_MAX: e.append('clipes somam %s s (precisa de %d a %d s)' % (total, DUR_MIN, DUR_MAX))
    for i, c in enumerate(cl, 1):
        d = c.get('duracao_s', 0)
        if not CLIPE_MIN <= d <= CLIPE_MAX: e.append('clipe %d com %s s (o Dreamina gera de %d a %d s por clipe)' % (i, d, CLIPE_MIN, CLIPE_MAX))
        ac = c.get('acao') or []
        if not ac: e.append('clipe %d sem ação por tempo' % i); continue
        pos = 0
        for a in ac:
            if a.get('de') != pos or a.get('ate', 0) <= a.get('de', 0): e.append('clipe %d: tempos da ação com buraco ou fora de ordem' % i); break
            pos = a['ate']
        else:
            if pos != d: e.append('clipe %d: a ação termina em %s s mas o clipe tem %s s' % (i, pos, d))
        fala = c.get('fala', '')
        if not fala: e.append('clipe %d sem fala (use fala vazia só se o clipe for mudo: informe "fala": "-")' % i); continue
        if fala != '-':
            if re.search(r'\d', fala): e.append('clipe %d: fala com número (escreva por extenso ou tire)' % i)
            if not re.fullmatch(r"[A-Za-zÀ-ÿ ,.!?'-]+", fala): e.append('clipe %d: fala com caractere estranho' % i)
            if len(fala.split()) > FALA_MAX_PALAVRAS: e.append('clipe %d: fala com mais de %d palavras' % (i, FALA_MAX_PALAVRAS))
            if {w for w in re.findall(r'[a-z]+', norm(fala))} & INGLES: e.append('clipe %d: fala com palavra em inglês' % i)
            if not 0 <= c.get('fala_em_s', -1) <= d - 2: e.append('clipe %d: a fala precisa começar até %s s (deixe 2 s para terminar)' % (i, d - 2))
        for k in ('cenario',):
            if not c.get(k): e.append('clipe %d sem %s' % (i, k))
        texto_cena = norm(' '.join([c.get('cenario', '')] + [x.get('texto', '') for x in ac]))
        for w in PROIBIDO_NO_PERSONAGEM:
            if norm(w) in texto_cena: e.append('clipe %d: "%s" muda ou cobre o personagem (acessório só se não cobrir olhos, rosto nem o b do peito)' % (i, w))
    return e


def cmd_prompt(a):
    f = [x for x in carregar(FILA, []) if x['id'] == a.id]
    if not f: print('ideia não encontrada'); return 2
    f = f[0]
    erros = erros_clipes(f)
    if erros: print('Ideia com erro, corrija antes de usar:'); [print('  - ' + e) for e in erros]; return 1
    print('%s — %s (total %s s) — ferramenta: %s\n' % (f['id'], f['tema'], sum(c['duracao_s'] for c in f['clipes']), a.ferramenta))
    if a.ferramenta == 'muse':
        print('ANTES: cole no Muse a FICHA FIXA (dados/muse/FICHA.txt) se for uma conversa nova e anexe a imagem-mestra do Binguinho.\n')
    for n in range(2):
        print('===== CLIPE %d (%s s) =====' % (n + 1, f['clipes'][n]['duracao_s']))
        if a.ferramenta == 'muse' and n == 1: print('(anexe o ÚLTIMO QUADRO do clipe 1 como primeiro quadro)')
        print(montar_prompt(f, n, a.ferramenta)); print()
    if a.ferramenta == 'muse':
        fala = f['clipes'][-1].get('fala', '')
        txt = fala if fala and fala != '-' else f['tema']
        print('Texto sugerido na tela (escrito por nós na montagem): %s' % txt)
        print('Depois: baixe os 2 .mp4 ORIGINAIS e mande aqui. Eu confiro alças, pernas, mãos e rosto contra a ficha; se o desenho mudar, peça o clipe de novo.')
        print('Montagem: python3 -I tools/ideias_video.py unir A.mp4 B.mp4 --saida X.mp4 --texto "..." --trilha --corte-b 2')
    else:
        print('Depois: baixe os 2 clipes e mande aqui. Eu uno (16 a 18 s) e agendo. Ouça a voz antes de mandar.')
    return 0


def carregar(caminho, padrao):
    try:
        with open(caminho, encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return padrao


def gravar(caminho, dados):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, 'w', encoding='utf-8') as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)
        f.write('\n')


def posts():
    p = carregar(POSTS, [])
    return p if isinstance(p, list) else p.get('posts', [])


def ehvideo(p):
    return p.get('formato') == 'reel' or bool(p.get('video'))


def norm(t):
    t = unicodedata.normalize('NFD', t.lower())
    return ''.join(c for c in t if unicodedata.category(c) != 'Mn')


def palavras(t):
    return {w for w in re.findall(r'[a-z0-9]+', norm(t)) if len(w) > 2 and w not in {norm(x) for x in PARADAS}}


def similar(a, b):
    A, B = palavras(a), palavras(b)
    if not A or not B: return 0.0
    return len(A & B) / min(len(A), len(B)) * 0.6 + len(A & B) / len(A | B) * 0.4


def conhecidos():
    """tudo que já saiu ou está na fila: (id, texto, origem)"""
    out = []
    for p in posts():
        if ehvideo(p) and p.get('status') != 'cancelado':
            out.append((p['id'], p.get('tema', ''), 'post ' + str(p.get('status'))))
    for r in carregar(REELS_TEMA, []):
        out.append((r['id'], ' '.join([r.get('tema', ''), ' '.join(r.get('titulo', [])), r.get('sub', ''),
                                       ' '.join(x.get('titulo', '') for x in r.get('pontos', []))]), 'reels.json'))
    for f in carregar(FILA, []):
        if f.get('status') != 'descartada':
            out.append((f['id'], ' '.join([f.get('tema', ''), f.get('cena', '')]), 'fila ' + str(f.get('status'))))
    return out


def cmd_usados(a):
    met = {m['id']: m for m in (carregar(METR, {}).get('posts', []))}
    corte = (dt.date.today() - dt.timedelta(days=a.dias)).isoformat()
    print('data       status     alcance  tempo(s)  pula%  id | tema')
    for p in sorted(posts(), key=lambda p: (p['data'], p.get('hora', ''))):
        if not ehvideo(p) or p['data'] < corte: continue
        m = met.get(p['id'], {})
        seg = m.get('ig_reels_avg_watch_time')
        seg = '-' if seg is None else '%.1f' % (seg / 1000 if seg > 100 else seg)
        print('%s %-10s %7s %9s %6s  %s | %s' % (p['data'], p.get('status', ''), m.get('reach', '-'), seg,
                                                  m.get('reels_skip_rate', '-'), p['id'], p.get('tema', '')))


def cmd_lacunas(a):
    ini = dt.date.fromisoformat(a.desde) if a.desde else dt.date.today()
    dias = [ini + dt.timedelta(days=i) for i in range(a.dias)]
    por_dia = {}
    for p in posts():
        if p.get('formato') == 'reel' and p.get('status') in ('agendado', 'publicado', 'planejado'):
            por_dia.setdefault(p['data'], []).append(p)
    vazios = [d for d in dias if d.isoformat() not in por_dia]
    print('Reels por dia (%s a %s):' % (dias[0].strftime('%d/%m/%Y'), dias[-1].strftime('%d/%m/%Y')))
    for d in dias:
        l = por_dia.get(d.isoformat(), [])
        print('  %s %s  %s' % (d.strftime('%d/%m'), ['seg', 'ter', 'qua', 'qui', 'sex', 'sáb', 'dom'][d.weekday()],
                              ', '.join(p['hora'] + ' ' + p['id'] for p in l) or '--- SEM REEL ---'))
    total = sum(len(por_dia.get(d.isoformat(), [])) for d in dias)
    print('Total na janela: %d Reels (meta %d por semana)' % (total, META_REELS_SEMANA * a.dias // 7))
    print('Dias sem Reel: ' + (', '.join(d.strftime('%d/%m') for d in vazios) or 'nenhum'))
    fila = [f for f in carregar(FILA, []) if f.get('status') in ('gerar', 'recebido')]
    if fila:
        print('Na fila do Dreamina aguardando o vídeo: ' + ', '.join('%s (%s)' % (f['id'], f.get('data_alvo', '?')) for f in fila))


def cmd_checar(a):
    texto = ' '.join([a.tema] + ([a.cena] if a.cena else []))
    melhores = sorted(((similar(texto, t), i, o) for i, t, o in conhecidos()), reverse=True)[:3]
    for s, i, o in melhores:
        print('  %.2f  %s  [%s]' % (s, i, o))
    if melhores and melhores[0][0] >= LIMIAR:
        print('REPETIDA: parece com %s (>= %.1f). Mude a cena, o cenário e a ação.' % (melhores[0][1], LIMIAR))
        return 1
    print('OK: ideia nova (maior semelhança %.2f).' % (melhores[0][0] if melhores else 0))
    return 0


def cmd_fila(a):
    f = carregar(FILA, [])
    if not f: print('fila vazia'); return 0
    for x in f:
        print('%-10s %-10s %s | %s' % (x.get('status'), x.get('data_alvo', '?'), x['id'], x.get('tema', '')))
    return 0


def cmd_validar(a):
    erros = 0
    abertas = [f for f in carregar(FILA, []) if f.get('status') in ('ideia', 'gerar')]
    vistos = [(i, t) for i, t, o in conhecidos() if not o.startswith('fila')]
    for n, f in enumerate(abertas):
        e = []
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}-[a-z0-9-]+', f['id']): e.append('id fora do formato')
        e += validar_legenda(f.get('legenda', ''))
        e += erros_clipes(f)
        if re.search(r'R\$|\d\s?%', json.dumps(f, ensure_ascii=False)): e.append('preço ou percentual na ideia')
        texto = f.get('tema', '') + ' ' + f.get('cena', '')
        for i, t in vistos:
            if similar(texto, t) >= LIMIAR: e.append('parece com ' + i)
        for g in abertas[n + 1:]:
            if similar(texto, g.get('tema', '') + ' ' + g.get('cena', '')) >= LIMIAR: e.append('parece com a ideia ' + g['id'])
        print('%s %s' % ('ERRO' if e else 'ok  ', f['id']))
        for x in e: print('   - ' + x)
        erros += bool(e)
    return 1 if erros else 0


def cmd_unir(a):
    infos = [ffprobe_full(x) for x in (a.a, a.b)]
    if any(not os.path.isfile(x) for x in (a.a, a.b)): print('clipe não encontrado'); return 2
    if any(i['dur'] < 1 for i in infos): print('clipe ilegível'); return 2
    soma = infos[0]['dur'] + infos[1]['dur'] - max(a.corte_b, 0)
    if soma < DUR_MIN: print('os dois clipes somam %.1f s, menos que %d s: gere clipes mais longos' % (soma, DUR_MIN)); return 1
    alvo = min(a.ate, DUR_MAX)
    ent, fil = [], []
    if a.corte_b > 0:
        infos[1] = dict(infos[1]); infos[1]['dur'] = max(infos[1]['dur'] - a.corte_b, 0.5)
    for k, (x, inf) in enumerate(zip((a.a, a.b), infos)):
        ent += (['-ss', '%.2f' % a.corte_b] if (k == 1 and a.corte_b > 0) else []) + ['-i', x]
        fil.append('[%d:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,setsar=1,format=yuv420p[v%d]' % (k, k))
        if inf['audio']: fil.append('[%d:a]aresample=44100,aformat=channel_layouts=stereo[a%d]' % (k, k))
        else: fil.append('anullsrc=r=44100:cl=stereo,atrim=duration=%.3f[a%d]' % (inf['dur'], k))
    fil.append('[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]')
    saida_v = '[v]'
    if a.texto:
        fonte = os.path.join(os.environ.get('FONTES', '/tmp/f'), 'baloo-2-latin-700-normal.ttf')
        if not os.path.isfile(fonte): print('fonte da marca não encontrada em FONTES (rode tools/cards.py uma vez ou aponte FONTES)'); return 2
        txt = os.path.join(os.path.dirname(os.path.abspath(a.saida)), '.texto_unir.txt')
        open(txt, 'w', encoding='utf-8').write(a.texto)
        fil.append("[v]drawtext=fontfile=%s:textfile=%s:fontsize=60:fontcolor=white:box=1:boxcolor=0x291258@0.85:boxborderw=28:x=(w-text_w)/2:y=%s:enable='gte(t,0.8)'[vt]" % (fonte, txt, '1580' if a.pos == 'baixo' else '200'))
        saida_v = '[vt]'
    saida_a = '[a]'
    if a.trilha:
        sys.path.insert(0, os.path.join(RAIZ, 'tools'))
        import reel_audio
        wav = os.path.join(os.path.dirname(os.path.abspath(a.saida)), '.trilha_unir.wav')
        reel_audio.salvar(wav, reel_audio.sintetizar(alvo + 0.5, 120, [(0.2, 'brilho'), (max(min(infos[0]['dur'], alvo - 1), 1), 'pop')]))
        ent += ['-i', wav]
        fil.append('[2:a]volume=-3dB,afade=t=out:st=%.2f:d=0.6[a_t]' % max(alvo - 0.6, 0.1))
        saida_a = '[a_t]'
        fil.append('[a]anullsink')
    cmd = ['ffmpeg', '-loglevel', 'error', '-y'] + ent + ['-filter_complex', ';'.join(fil), '-map', saida_v, '-map', saida_a,
                                                          '-t', '%.3f' % alvo, '-c:v', 'libx264', '-preset', 'medium', '-crf', '18',
                                                          '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart', a.saida]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode: print('ffmpeg falhou:\n' + r.stderr[-600:]); return 1
    w, h, dur, tam = ffprobe(a.saida)
    print('OK: %s (%dx%d, %.1f s, %.1f MB)' % (a.saida, w, h, dur, tam / 1e6))
    if not DUR_MIN - 0.05 <= dur <= DUR_MAX + 0.05: print('ATENÇÃO: fora de %d a %d s' % (DUR_MIN, DUR_MAX)); return 1
    return 0


def ffprobe(arq):
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                        'stream=width,height:format=duration,size', '-of', 'json', arq], capture_output=True, text=True)
    d = json.loads(r.stdout or '{}')
    s = (d.get('streams') or [{}])[0]
    return s.get('width', 0), s.get('height', 0), float(d.get('format', {}).get('duration', 0)), int(d.get('format', {}).get('size', 0))


def ffprobe_full(arq):
    if not os.path.isfile(arq): return {'dur': 0, 'audio': False}
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration:stream=codec_type', '-of', 'json', arq],
                       capture_output=True, text=True)
    d = json.loads(r.stdout or '{}')
    return {'dur': float(d.get('format', {}).get('duration', 0) or 0),
            'audio': any(s.get('codec_type') == 'audio' for s in d.get('streams', []))}


def validar_legenda(l):
    e = []
    if 'Publicidade: links de afiliado' not in l: e.append('falta "Publicidade: links de afiliado"')
    if 'Vídeo gerado com IA' not in l: e.append('falta "Vídeo gerado com IA"')
    if len(l) > 2200: e.append('legenda acima de 2200 caracteres')
    if len(re.findall(r'#\w+', l)) > 8: e.append('mais de 8 hashtags')
    for pad in PROIBIDO:
        if re.search(pad, l, re.I): e.append('texto proibido: ' + pad)
    return e


def cmd_registrar(a):
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}-[a-z0-9-]+', a.id): print('ID no formato AAAA-MM-DD-nome-em-minusculas'); return 2
    if not os.path.isfile(a.video): print('vídeo não encontrado'); return 2
    legenda = open(a.legenda, encoding='utf-8').read().strip() if os.path.isfile(a.legenda) else a.legenda.replace('\\n', '\n')
    erros = validar_legenda(legenda)
    w, h, dur, tam = ffprobe(a.video)
    if not (w and h and abs(w / h - 9 / 16) < 0.02): erros.append('vídeo precisa ser vertical 9:16 (veio %dx%d)' % (w, h))
    if not DUR_MIN - 0.05 <= dur <= DUR_MAX + 0.05: erros.append('duração fora de %d a %d s (veio %.1f s)' % (DUR_MIN, DUR_MAX, dur))
    tem_audio = ffprobe_full(a.video)['audio']
    if a.audio == 'ouvido' and not tem_audio: erros.append('--audio ouvido, mas o vídeo não tem faixa de áudio')
    if tam > 100 * 1024 * 1024: erros.append('arquivo acima de 100 MB')
    todos = posts()
    if any(p['id'] == a.id for p in todos): erros.append('já existe post com esse id')
    if erros:
        print('NÃO registrado:'); [print('  - ' + e) for e in erros]; return 1
    pasta = os.path.join(RAIZ, 'postagens', a.id); os.makedirs(pasta, exist_ok=True)
    shutil.copyfile(a.video, os.path.join(pasta, 'reel.mp4'))
    novo = {'id': a.id, 'data': a.data, 'hora': a.hora, 'formato': 'reel', 'loja': 'todas',
            'tema': a.tema + ' (vídeo %s)' % ('Muse' if a.origem == 'muse' else 'Dreamina'), 'canal': 'ig', 'produtos': [], 'sem_preco': True,
            'objetivo': 'compartilhar', 'status': 'agendado', 'video': 'postagens/%s/reel.mp4' % a.id, 'legenda': legenda,
            'audio': a.audio}
    raiz = carregar(POSTS, [])
    lista = raiz if isinstance(raiz, list) else raiz['posts']
    if a.substitui:
        for p in lista:
            if p['id'] == a.substitui and p.get('status') == 'agendado':
                p['status'] = 'cancelado'; p['obs'] = 'substituído por %s' % a.id; print('reserva cancelada: ' + a.substitui)
    lista.append(novo)
    gravar(POSTS, raiz)
    fila = carregar(FILA, [])
    for f in fila:
        if f['id'] == a.id: f['status'] = 'agendado'
    if fila: gravar(FILA, fila)
    print('OK: %s registrado (%dx%d, %.1f s) para %s %s. Rode sincronia.py e instagram.py testar.' % (a.id, w, h, dur, a.data, a.hora))
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    s = sp.add_parser('usados'); s.add_argument('--dias', type=int, default=45); s.set_defaults(f=cmd_usados)
    s = sp.add_parser('lacunas'); s.add_argument('--dias', type=int, default=7); s.add_argument('--desde'); s.set_defaults(f=cmd_lacunas)
    s = sp.add_parser('checar'); s.add_argument('tema'); s.add_argument('cena', nargs='?'); s.set_defaults(f=cmd_checar)
    s = sp.add_parser('fila'); s.set_defaults(f=cmd_fila)
    s = sp.add_parser('validar'); s.set_defaults(f=cmd_validar)
    s = sp.add_parser('registrar'); s.add_argument('id'); s.add_argument('--video', required=True)
    s.add_argument('--data', required=True); s.add_argument('--hora', default='20:00'); s.add_argument('--tema', required=True)
    s.add_argument('--legenda', required=True); s.add_argument('--substitui')
    s.add_argument('--audio', required=True, choices=['ouvido', 'mudo']); s.add_argument('--origem', choices=['muse', 'dreamina'], default='muse'); s.set_defaults(f=cmd_registrar)
    s = sp.add_parser('prompt'); s.add_argument('id'); s.add_argument('--ferramenta', choices=['muse', 'dreamina'], default='muse'); s.set_defaults(f=cmd_prompt)
    s = sp.add_parser('unir'); s.add_argument('a'); s.add_argument('b'); s.add_argument('--saida', required=True)
    s.add_argument('--texto'); s.add_argument('--ate', type=float, default=17.5)
    s.add_argument('--pos', choices=['baixo', 'topo'], default='baixo', help='posição do texto (padrão: baixo, onde o Muse deixa espaço livre)')
    s.add_argument('--trilha', action='store_true', help='troca o áudio dos clipes pela trilha original do projeto (reel_audio.py)')
    s.add_argument('--corte-b', dest='corte_b', type=float, default=0, help='segundos cortados do começo do clipe B (ex.: 2 para tirar o começo instável)')
    s.set_defaults(f=cmd_unir)
    a = ap.parse_args()
    sys.exit(a.f(a) or 0)


if __name__ == '__main__':
    main()
