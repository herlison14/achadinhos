#!/usr/bin/env python3
"""Ajusta legenda, cards e Stories de posts PENDENTES quando o preço de um item mudou (sem precisar do Claude).

Usado pelo conferidor do celular (tools/conferidor_celular.py). Antes, item em post agendado com preço novo ficava
PRESO esperando a rotina do Claude. Agora, quando é seguro, o próprio celular:
  * Story (1 produto): redesenha card e descrição com `stories.py --refazer` (preço sempre de itens.json);
  * Carrossel (legenda com linhas "N. Nome: R$ 00,00"): troca SÓ o preço daquela linha na legenda, refaz o
    "de R$ x a R$ y" do título e a data "Preços conferidos ... em DD/MM/AAAA", e redesenha os cards com `cards.py`
    (os cards leem a legenda, então ficam iguais a ela).
Nunca inventa preço: o novo vem de itens.json (gravado pelo vigia.py). O que não for seguro continua PRESO:
  * Reel ou qualquer formato que não seja Story/Carrossel (o vídeo não se redesenha aqui);
  * legenda sem linha única "N. ...: R$ <preço antigo>" para o item, ou sem a frase "Preços conferidos ... em DD/MM/AAAA";
  * Pillow ou as fontes indisponíveis.

Funções: capaz(repo) -> (bool, motivo) | ajustaveis(repo) -> {id_item} | ajustar(repo, {id: (antigo, novo)}) -> código (0 = ok)
"""
import json, os, re, subprocess, sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ATIVO = ('agendado', 'planejado')
LINHA = re.compile(r'^(\d+\.\s.*?:\s*R\$\s*)([\d.]+,\d{2})\s*$')
FAIXA = re.compile(r'(de R\$\s*)([\d.]+,\d{2})(\s+a R\$\s*)([\d.]+,\d{2})')
DATA = re.compile(r'(Preços conferidos[^\n]*?\bem )(\d{2}/\d{2}/\d{4})')


def _json(p, pad):
    try:
        with open(p, encoding='utf-8') as f: return json.load(f)
    except (OSError, ValueError): return pad


def _num(s): return float(s.replace('.', '').replace(',', '.'))


def _fmt(v):
    s = '%.2f' % v; i, d = s.split('.')
    return '{:,}'.format(int(i)).replace(',', '.') + ',' + d


def _dbr(iso): a, m, d = iso.split('-'); return '%s/%s/%s' % (d, m, a)


def capaz(repo):
    """Pillow + fontes TTF disponíveis (converte os woff2 do site se faltar)."""
    try:
        import PIL  # noqa: F401
    except ImportError:
        return False, 'Pillow não instalado (pkg install python-pillow)'
    try:
        import importlib.util
        s = importlib.util.spec_from_file_location('crescimento', os.path.join(repo, 'tools', 'crescimento.py'))
        m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
        getattr(m, 'garantir_fontes', lambda: None)()
        pasta = os.environ.get('FONTES', '/tmp/f')
        for n in ('baloo-2-latin-700-normal', 'nunito-latin-800-normal', 'nunito-latin-700-normal'):
            if not os.path.exists(os.path.join(pasta, n + '.ttf')): return False, 'fonte ausente: ' + n
    except Exception as e:  # fontTools/brotli ausentes, etc.
        return False, 'fontes indisponíveis (%s)' % type(e).__name__
    return True, ''


def _linhas_preco(legenda):
    """[(indice_da_linha, preco_str)] das linhas numeradas de produto."""
    out = []
    for k, l in enumerate(legenda.split('\n')):
        m = LINHA.match(l)
        if m: out.append((k, m.group(2)))
    return out


def _seguro_carrossel(p, preco_antigo):
    leg = p.get('legenda') or ''
    if not p.get('imagens') or not DATA.search(leg): return False
    lp = _linhas_preco(leg)
    return sum(1 for _, v in lp if v == preco_antigo) == 1


def ajustaveis(repo, antigos):
    """Itens (id) cujos posts pendentes TODOS podem ser ajustados. `antigos` = {id: preco_antigo} dos itens com preço novo."""
    posts = _json(os.path.join(repo, 'dados', 'posts.json'), [])
    posts = posts if isinstance(posts, list) else posts.get('posts', [])
    bom = set(antigos)
    for p in posts:
        if p.get('status') not in ATIVO: continue
        for pid in p.get('produtos') or []:
            if pid not in antigos: continue
            f = p.get('formato')
            if f == 'story' and len(p.get('produtos', [])) == 1: continue
            if f == 'carrossel' and _seguro_carrossel(p, antigos[pid]): continue
            bom.discard(pid)
    return bom


def _py(repo, args, env=None):
    e = dict(os.environ); e.update(env or {})
    return subprocess.run([sys.executable, '-I'] + args, cwd=repo, text=True, capture_output=True, env=e)


def ajustar(repo, mudancas):
    """mudancas = {id_item: (preco_antigo, preco_novo)}. Roda DEPOIS de vigia.py atualizar+build. 0 = ok."""
    if not mudancas: return 0
    caminho = os.path.join(repo, 'dados', 'posts.json')
    bruto = _json(caminho, [])
    posts = bruto if isinstance(bruto, list) else bruto.get('posts', [])
    itens = {i['id']: i for i in _json(os.path.join(repo, 'dados', 'itens.json'), [])}
    carrosseis, tem_story, mexeu = [], False, False
    for p in posts:
        if p.get('status') not in ATIVO: continue
        prods = [x for x in (p.get('produtos') or []) if x in mudancas]
        if not prods: continue
        if p.get('formato') == 'story': tem_story = True; continue
        if p.get('formato') != 'carrossel': print('AJUSTE: formato %s não é ajustável (%s)' % (p.get('formato'), p['id'])); return 1
        leg = p['legenda']; linhas = leg.split('\n')
        for pid in prods:
            antigo, novo = mudancas[pid]
            alvo = [k for k, v in _linhas_preco(leg) if v == antigo]
            if len(alvo) != 1: print('AJUSTE: linha de %s não é única em %s' % (pid, p['id'])); return 1
            m = LINHA.match(linhas[alvo[0]]); linhas[alvo[0]] = m.group(1) + novo
            leg = '\n'.join(linhas)
        precos = [_num(v) for _, v in _linhas_preco(leg)]
        leg = FAIXA.sub(lambda m: m.group(1) + _fmt(min(precos)) + m.group(3) + _fmt(max(precos)), leg, count=1) if precos else leg
        datas = sorted({itens[x]['conferido'] for x in p.get('produtos', []) if x in itens})
        if not datas: print('AJUSTE: sem data de conferência em', p['id']); return 1
        nova = _dbr(datas[0]) if len(datas) == 1 else 'entre %s e %s' % (_dbr(datas[0])[:5], _dbr(datas[-1]))
        leg = DATA.sub(lambda m: m.group(1) + nova, leg, count=1)
        if len(datas) > 1: leg = leg.replace('em entre ', 'entre ')
        p['legenda'] = leg; carrosseis.append(p['id']); mexeu = True
    if mexeu:
        if isinstance(bruto, list): out = bruto
        else: bruto['posts'] = posts; out = bruto
        with open(caminho, 'w', encoding='utf-8', newline='\n') as f:
            json.dump(out, f, ensure_ascii=False, indent=1); f.write('\n')
    env = {'FONTES': os.environ.get('FONTES', '/tmp/f')}
    if carrosseis:
        r = _py(repo, ['tools/cards.py', 'postagens'] + carrosseis, env); print(r.stdout[-400:])
        if r.returncode: print('AJUSTE: cards.py falhou:', r.stderr[-400:]); return 1
    if tem_story:
        r = _py(repo, ['tools/stories.py', '--refazer'], env); print(r.stdout[-400:])
        if r.returncode: print('AJUSTE: stories.py falhou:', r.stderr[-400:]); return 1
    print('AJUSTE: %d carrossel(is) e %s Story(s) atualizados.' % (len(carrosseis), 'os' if tem_story else '0'))
    return 0
