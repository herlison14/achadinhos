#!/usr/bin/env python3 -I
"""Agente de vídeos: memória do que já saiu, lacunas da semana e entrada dos vídeos feitos no Dreamina.

Comandos (tudo local, sem rede, sem preço):
  usados   [--dias N]            lista os vídeos (Reels e Stories em vídeo) já publicados/agendados, com alcance e tempo médio assistido
  lacunas  [--dias N] [--desde AAAA-MM-DD]
                                 dias sem nenhum Reel e Reels por semana (meta: 5/semana, 20:00)
  checar   "tema" ["cena"]       compara uma ideia com tudo que já saiu; sai com código 1 se parecer repetida (>= 0,5)
  fila                           mostra dados/dreamina/fila.json (ideias esperando o vídeo do Herlison)
  validar                        confere cada ideia aberta da fila (id, legenda, prompt, repetição entre elas); código 1 se algo falhar
  registrar ID --video ARQ.mp4 --data AAAA-MM-DD [--hora 20:00] --tema "..." --legenda ARQ_OU_TEXTO [--substitui ID_RESERVA]
                                 confere o mp4 (9:16, duração), valida a legenda e põe o Reel na fila de publicação.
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
        if 'FIRST FRAME' not in f.get('prompt_dreamina', ''): e.append('prompt sem a imagem de referência (FIRST FRAME)')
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


def ffprobe(arq):
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                        'stream=width,height:format=duration,size', '-of', 'json', arq], capture_output=True, text=True)
    d = json.loads(r.stdout or '{}')
    s = (d.get('streams') or [{}])[0]
    return s.get('width', 0), s.get('height', 0), float(d.get('format', {}).get('duration', 0)), int(d.get('format', {}).get('size', 0))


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
    if not 3 <= dur <= 90: erros.append('duração fora de 3 a 90 s (%.1f s)' % dur)
    if tam > 100 * 1024 * 1024: erros.append('arquivo acima de 100 MB')
    todos = posts()
    if any(p['id'] == a.id for p in todos): erros.append('já existe post com esse id')
    if erros:
        print('NÃO registrado:'); [print('  - ' + e) for e in erros]; return 1
    pasta = os.path.join(RAIZ, 'postagens', a.id); os.makedirs(pasta, exist_ok=True)
    shutil.copyfile(a.video, os.path.join(pasta, 'reel.mp4'))
    novo = {'id': a.id, 'data': a.data, 'hora': a.hora, 'formato': 'reel', 'loja': 'todas',
            'tema': a.tema + ' (vídeo Dreamina)', 'canal': 'ig', 'produtos': [], 'sem_preco': True,
            'objetivo': 'compartilhar', 'status': 'agendado', 'video': 'postagens/%s/reel.mp4' % a.id, 'legenda': legenda}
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
    s.add_argument('--legenda', required=True); s.add_argument('--substitui'); s.set_defaults(f=cmd_registrar)
    a = ap.parse_args()
    sys.exit(a.f(a) or 0)


if __name__ == '__main__':
    main()
