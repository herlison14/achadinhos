#!/usr/bin/env python3 -I
"""Reel de NATAL "N presentes" (vertical 1080x1920, 30 fps, ~13 a 16 s, COM trilha e efeitos sintetizados), feito com o gerador
em código tools/video_lemo (parte MIT da biblioteca Lemo-Opuscar; ver tools/video_lemo/LICENCAS.md).

O que faz, em ordem (mesmas regras do tools/reel_remotion.py):
  1. escolhe 3 ou 4 ofertas REAIS, de QUALQUER loja, entre as que estão sendo postadas nos próximos 7 dias (dados/posts.json:
     carrossel, Story...; o que sai primeiro vem primeiro) e depois o catálogo de Natal (dados/natal/ids.json), com preço e data
     de dados/itens.json (--fonte fila|natal|tudo; padrão tudo): conferidas há no máximo 7 dias,
     sem "a partir de", preço abaixo de R$ 1.000, foto local de pelo menos 400 px, no máximo 2 por loja, sem repetir produto de
     Reel dos últimos 14 dias, COM Amazon por padrão (decisão do Herlison em 19/12/2026, "vale o risco", mesmo sem a política de imagens da Amazon Associates conferida; --sem-amazon tira);
  2. reserva o Nº do produto (tools/numeros.py) ANTES de renderizar: ele aparece em cada card e no final do vídeo
     ("Procure o produto Nº X") e a linha "🔗 Link na bio → produto Nº X" entra na legenda;
  3. escreve films/natal/data.json + fotos, roda o gerador (eventos de som, trilha, vídeo, mux com loudnorm) e confere a leitura
     dos textos (readcheck) e o arquivo final (1080x1920, áudio presente, sem estourar);
  4. grava postagens/<id>/reel.mp4 + capa.jpg e registra o post em dados/posts.json como "planejado" (NUNCA "agendado": o Claude
     não ouve o áudio, então o Herlison escuta antes de agendar).

Nunca inventa preço: o preço e a data de cada item vêm de dados/itens.json. Sem 3 ofertas atuais e boas, não gera nada (código 1).

Uso: python3 -I tools/reel_natal.py [--n 3|4] [--id AAAA-MM-DD-reel-natal] [--ids id1,id2,id3] [--fonte fila|natal|tudo] [--sem-amazon]
                                    [--sem-registrar] [--teste [--saida ARQUIVO.mp4]]
  --teste: SÓ PARA ANÁLISE, NÃO POSTAR. Aceita preço velho e Amazon, não registra nada e grava em /tmp (ou em --saida).
  --sem-registrar: gera postagens/<id>/reel.mp4, mas não mexe em dados/posts.json (o Nº mostrado no vídeo é provisório).
Precisa de Node 20+ (primeira vez: "npm install" sozinho em tools/video_lemo), um Chrome/Chromium (PLAYWRIGHT_CHROME ou o do
sistema), Python com numpy/scipy/soundfile/Pillow e ffmpeg 7+ (se o do sistema for mais velho, usa o do pacote imageio-ffmpeg).
"""
import argparse, datetime, html, json, os, re, shutil, subprocess, sys, tempfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, 'tools'))
import importlib.util
_spec = importlib.util.spec_from_file_location('numeros', os.path.join(RAIZ, 'tools', 'numeros.py'))
NU = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(NU)
import reel_remotion as RR            # reaproveita: foto_local, preco_num, LOJAS, conferir_video, recentes_em_reels
from PIL import Image

LIB = os.path.join(RAIZ, 'tools', 'video_lemo')
FILME = os.path.join(LIB, 'films', 'natal')
IDADE_MAX_DIAS = 7
PRECO_MAX = 999.99           # os "azulejos" de preço do filme comportam até 6 caracteres (ex.: 170,90)
T0, IT, FIM = 2.5, 2.5, 3.0  # iguais aos de films/natal/index.html (T0, IT, DUR = END + 3)


def sh(cmd, **kw):
    r = subprocess.run(cmd, **kw)
    if r.returncode:
        raise SystemExit('falhou (código %d): %s' % (r.returncode, ' '.join(str(c) for c in cmd[:4])))


def ids_de_natal():
    d = json.load(open(os.path.join(RAIZ, 'dados', 'natal', 'ids.json'), encoding='utf-8'))
    return list(d['ids'])


def ids_da_fila(hoje, dias=7):
    """Produtos dos posts que vão ao ar nos próximos dias (carrossel, Story, etc.), do mais próximo ao mais distante.
    O Reel acompanha o que o perfil está postando, de qualquer loja."""
    fila = []
    for p in NU.ler_posts():
        if p.get('formato') == 'reel' or p.get('sem_preco') or not p.get('produtos'): continue
        if p.get('status') not in ('agendado', 'planejado'): continue
        try:
            d = datetime.date.fromisoformat(p['data'])
        except (KeyError, ValueError):
            continue
        if 0 <= (d - hoje).days <= dias:
            fila.append((p['data'], p.get('hora', ''), p['produtos']))
    fila.sort(key=lambda x: (x[0], x[1]))
    ordem = []
    for _, _, prods in fila:
        for pid in prods:
            if pid not in ordem: ordem.append(pid)
    return ordem


def escolher(n, incluir_amazon, teste, ids_manuais, fonte='tudo'):
    itens = {i['id']: i for i in json.load(open(os.path.join(RAIZ, 'dados', 'itens.json'), encoding='utf-8'))}
    hoje = datetime.date.today()
    usados = RR.recentes_em_reels(NU.ler_posts(), hoje)
    motivos = {}

    def ok(i, manual=False):
        if i.get('pre'): return 'a partir de'
        if i['loja'] == 'amazon' and not (incluir_amazon or teste or manual): return 'Amazon desligada (--sem-amazon)'
        if not teste and (hoje - datetime.date.fromisoformat(i['conferido'])).days > IDADE_MAX_DIAS: return 'preço conferido há mais de %d dias' % IDADE_MAX_DIAS
        if RR.preco_num(i['preco']) > PRECO_MAX: return 'preço acima de R$ 1.000'
        if RR.foto_local(i) is None: return 'foto local menor que 400 px'
        return None

    if ids_manuais:
        esc = []
        for pid in ids_manuais:
            i = itens.get(pid)
            m = ok(i, manual=True) if i else 'inexistente'
            if m: raise SystemExit('produto %s não serve: %s' % (pid, m))
            esc.append(i)
        return esc, {}

    cand = []
    ordem = []
    if fonte in ('tudo', 'fila'): ordem += ids_da_fila(hoje)
    if fonte in ('tudo', 'natal'): ordem += [x for x in ids_de_natal() if x not in ordem]
    for pid in ordem:
        i = itens.get(pid)
        if not i: continue
        m = ok(i)
        if m: motivos[m] = motivos.get(m, 0) + 1
        elif pid in usados: motivos['já saiu em Reel recente'] = motivos.get('já saiu em Reel recente', 0) + 1
        else: cand.append(i)
    # a ordem já é a de postagem (o que sai primeiro vem primeiro); no catálogo de Natal, o mais recente antes
    esc, por_loja = [], {}
    for i in cand:
        if len(esc) == n: break
        if por_loja.get(i['loja'], 0) >= 2: continue      # variedade: no máximo 2 por loja...
        esc.append(i); por_loja[i['loja']] = por_loja.get(i['loja'], 0) + 1
    for i in cand:                                          # ...mas se faltar variedade, completa o mínimo de 3 com a mesma loja
        if len(esc) >= max(3, min(n, 3)): break
        if i not in esc: esc.append(i)
    return esc, motivos


LIGACOES = {'de', 'da', 'do', 'das', 'dos', 'e', 'o', 'a', 'os', 'as', 'com', 'para', 'em', 'no', 'na', 'por', 'um', 'uma'}


def partir_nome(nome):
    """'Árvore de Natal Luxo Pinheiro 1,80 m com 800 Galhos' -> ('Árvore de Natal', 'Luxo Pinheiro 1,80…').
    Cabeçalho até 18 caracteres e subtítulo até 19 (o que cabe no tempo de leitura do filme); não termina em "de/da/com…";
    se o nome não cabe inteiro, o subtítulo termina com "…"."""
    pal = re.sub(r'\s+', ' ', html.unescape(nome)).strip().split(' ')

    def pega(ini, limite):
        txt, k = '', ini
        while k < len(pal) and len((txt + ' ' + pal[k]).strip()) <= limite:
            txt = (txt + ' ' + pal[k]).strip(); k += 1
        # não deixa "de", "da", "com"… nem um número solto ("1", "1,80") pendurados no fim: o número vai junto da unidade
        while k > ini + 1 and k < len(pal) and (pal[k - 1].lower() in LIGACOES or re.fullmatch(r'[\d.,]+', pal[k - 1])):
            k -= 1; txt = ' '.join(pal[ini:k])
        return txt, k

    cab, k = pega(0, 18)
    if not cab: cab, k = pal[0][:18], 1
    if k >= len(pal): return cab, ''
    sub, k2 = pega(k, 18)                   # 18 + "…" = 19
    if not sub: sub, k2 = pal[k][:17], k + 1
    if k2 < len(pal): sub = sub.rstrip(' ,;:-–/') + '…'
    return cab, sub


def texto_datas(itens):
    ds = sorted({datetime.date.fromisoformat(i['conferido']) for i in itens})
    f = lambda d: d.strftime('%d/%m/%Y')
    if len(ds) == 1: return f(ds[0])
    if (ds[0].month, ds[0].year) == (ds[-1].month, ds[-1].year): return '%02d A %s' % (ds[0].day, f(ds[-1]))
    return '%s A %s' % (ds[0].strftime('%d/%m'), f(ds[-1]))


def ambiente():
    """Prepara o ambiente do gerador e devolve as variáveis de ambiente para os subprocessos."""
    env = dict(os.environ)
    if not shutil.which('node'): raise SystemExit('Node 20+ não encontrado')
    if not os.path.isdir(os.path.join(LIB, 'node_modules', 'playwright-core')):
        print('primeira vez: instalando playwright-core (npm install)…')
        sh([shutil.which('npm') or 'npm', 'install', '--no-audit', '--no-fund'], cwd=LIB)
    if not env.get('PLAYWRIGHT_CHROME'):
        for nome in ('google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser', 'chrome'):
            p = shutil.which(nome)
            if p: env['PLAYWRIGHT_CHROME'] = p; break
        else: raise SystemExit('Chrome/Chromium não encontrado (defina PLAYWRIGHT_CHROME)')
    # o mux.sh exige ffmpeg 7+; se o do sistema for mais velho, usa o binário estático do pacote imageio-ffmpeg (instalado numa pasta
    # própria em /tmp, porque a variável IMAGEIO_FFMPEG_EXE ou um pacote já instalado podem apontar de volta para o ffmpeg velho)
    def versao(exe):
        try: out = subprocess.run([exe, '-version'], capture_output=True, text=True).stdout.split('\n')[0]
        except OSError: return 0
        m = re.match(r'ffmpeg version n?(\d+)\.', out)
        return int(m.group(1)) if m else 99      # versão que não é número (build do git): deixa passar, como o mux.sh
    if versao(shutil.which('ffmpeg') or 'ffmpeg') < 7:
        import glob
        pylib = os.path.join(tempfile.gettempdir(), 'reel_natal_pylib')
        achados = glob.glob(os.path.join(pylib, 'imageio_ffmpeg', 'binaries', 'ffmpeg-*'))
        if not achados:
            sh([sys.executable, '-m', 'pip', 'install', '-q', '--break-system-packages', '--target', pylib, 'imageio-ffmpeg'])
            achados = glob.glob(os.path.join(pylib, 'imageio_ffmpeg', 'binaries', 'ffmpeg-*'))
        if not achados or versao(achados[0]) < 7: raise SystemExit('não consegui um ffmpeg 7+ (instale um build estático)')
        os.chmod(achados[0], 0o755)
        shim = os.path.join(tempfile.gettempdir(), 'reel_natal_ffbin'); os.makedirs(shim, exist_ok=True)
        for nome, destino in (('ffmpeg', achados[0]), ('ffprobe', shutil.which('ffprobe'))):
            alvo = os.path.join(shim, nome)
            if os.path.lexists(alvo): os.remove(alvo)
            if destino: os.symlink(destino, alvo)
        env['PATH'] = shim + os.pathsep + env['PATH']
    env['LEMO_COLOR'] = 'bt709'      # yuv420p de alcance limitado (o padrão sairia yuvj420p, de alcance total)
    for mod in ('numpy', 'scipy', 'soundfile'):
        try: __import__(mod)
        except ImportError: sh([sys.executable, '-m', 'pip', 'install', '-q', '--break-system-packages', mod])
    return env


def limpar_filme():
    """Apaga só o que este comando gera dentro de films/natal (fotos item_*, data.json, events.json, out/)."""
    ass = os.path.join(FILME, 'assets')
    for f in os.listdir(ass):
        if f.startswith('item_'): os.remove(os.path.join(ass, f))
    for f in ('data.json', 'events.json'):
        p = os.path.join(FILME, f)
        if os.path.exists(p): os.remove(p)
    out = os.path.join(FILME, 'out')
    if os.path.isdir(out): shutil.rmtree(out)
    os.makedirs(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--n', type=int, default=4)
    ap.add_argument('--id', default=datetime.date.today().isoformat() + '-reel-natal')
    ap.add_argument('--ids', default='')
    ap.add_argument('--fonte', choices=('tudo', 'fila', 'natal'), default='tudo',
                    help='de onde vêm as ofertas: fila de posts dos próximos 7 dias, catálogo de Natal ou os dois (padrão)')
    ap.add_argument('--sem-amazon', action='store_true', help='tira a Amazon (ligada por padrão desde 19/12/2026)')
    ap.add_argument('--incluir-amazon', action='store_true', help=argparse.SUPPRESS)   # antigo; agora é o padrão
    ap.add_argument('--sem-registrar', action='store_true')
    ap.add_argument('--teste', action='store_true')
    ap.add_argument('--saida', default='')
    a = ap.parse_args()
    if a.n not in (3, 4): raise SystemExit('--n deve ser 3 ou 4')

    esc, motivos = escolher(a.n, not a.sem_amazon, a.teste, [x for x in a.ids.split(',') if x], a.fonte)
    if len(esc) < 3:
        print('poucas ofertas de Natal boas e atuais (%d de 3 necessárias): nada gerado' % len(esc))
        for m, q in sorted(motivos.items(), key=lambda kv: -kv[1]): print('  %3d fora: %s' % (q, m))
        return 1
    n = len(esc)
    total = T0 + IT * n + FIM
    teste = a.teste
    if teste: print('MODO TESTE: só para análise, NÃO POSTAR (aceita preço velho e Amazon).')

    posts = NU.ler_posts()
    existente = next((p for p in posts if p['id'] == a.id), None)
    num = (existente or {}).get('num') or (max([p.get('num') or 0 for p in posts] + [0]) + 1)

    env = ambiente(); limpar_filme()
    itens_js = []
    for i in esc:
        origem, _ = RR.foto_local(i)
        arq = 'item_%s%s' % (i['id'], os.path.splitext(origem)[1])
        shutil.copy(origem, os.path.join(FILME, 'assets', arq))
        cab, sub = partir_nome(i['nome'])
        itens_js.append({'id': i['id'], 'head': cab, 'sub': sub, 'store': RR.LOJAS.get(i['loja'], i['loja'].title()).upper(),
                         'price': i['preco'], 'pix': 'pix' in (i.get('pos') or '').lower(), 'file': arq,
                         'date': datetime.date.fromisoformat(i['conferido']).strftime('%d/%m/%Y')})
    json.dump({'num': num, 'dateConf': texto_datas(esc), 'items': itens_js}, open(os.path.join(FILME, 'data.json'), 'w', encoding='utf-8'), ensure_ascii=False)

    size = ['--size', '1080x1920']
    node = ['node']
    sh(node + ['core/render/events.mjs', FILME] + size + ['--out', os.path.join(FILME, 'events.json')], cwd=LIB, env=env)
    r = subprocess.run(node + ['core/render/readcheck.mjs', FILME] + size, cwd=LIB, env=env)
    if r.returncode:
        print('PROBLEMA: algum texto não cabe ou não aparece inteiro (readcheck). Nada foi gravado.'); return 2
    sh([sys.executable, os.path.join(FILME, 'mix.py')], cwd=LIB, env=dict(env, LIB=LIB))
    sh(node + ['core/render/video.mjs', FILME, '--fps', '30', '--workers', '2'] + size + ['--out', os.path.join(FILME, 'out', 'video.mp4')], cwd=LIB, env=env)

    if teste:
        saida = a.saida or '/tmp/reel_natal_TESTE.mp4'; pasta = None
    else:
        pasta = os.path.join(RAIZ, 'postagens', a.id); os.makedirs(pasta, exist_ok=True); saida = os.path.join(pasta, 'reel.mp4')
    sh(['sh', 'core/render/mux.sh', os.path.join(FILME, 'out', 'video.mp4'), os.path.join(FILME, 'out', 'mix.wav'), saida, '30', '0'], cwd=LIB, env=env)

    if pasta:      # capa 4:5 (grade do perfil), quadro do primeiro item com o preço já assentado
        sh(node + ['core/render/still.mjs', FILME, '%.2f' % (T0 + 1.9)] + size + ['--out', os.path.join(FILME, 'out'), '--prefix', 'capa_'], cwd=LIB, env=env)
        png = sorted(f for f in os.listdir(os.path.join(FILME, 'out')) if f.startswith('capa_'))[0]
        Image.open(os.path.join(FILME, 'out', png)).convert('RGB').crop((0, 285, 1080, 1635)).save(os.path.join(pasta, 'capa.jpg'), 'JPEG', quality=90)

    os.environ['PATH'] = env['PATH']     # a conferência do arquivo final usa o mesmo ffprobe/ffmpeg
    erros = RR.conferir_video(saida, total)
    if erros:
        print('PROBLEMAS:', '; '.join(erros)); return 3

    linhas = ['%d. %s: R$ %s (%s, conferido em %s)' % (k, html.unescape(i['nome']).strip(), i['preco'], RR.LOJAS.get(i['loja'], i['loja'].title()),
              datetime.date.fromisoformat(i['conferido']).strftime('%d/%m/%Y')) for k, i in enumerate(esc, 1)]
    legenda = ('%d achadinhos de Natal 🎄\n\n%s\n\nO preço pode mudar: confirme na loja antes de comprar.\n'
               'Todas as ofertas, com preço e data, no site: link na bio 🔗\nGostou? Salva e manda pra quem está montando a ceia ou a árvore.\n\n'
               'Publicidade: links de afiliado.\n\n#natal #presentesdenatal #ofertas #achadinhos #achadinhosdobinga') % (n, '\n'.join(linhas))
    print('Reel de Natal: %s (%.1f s, %d itens, Nº %d)\n%s' % (saida, total, n, num, legenda))
    if teste or a.sem_registrar or existente: return 0
    lojas = {i['loja'] for i in esc}
    posts.append({'id': a.id, 'data': datetime.date.today().isoformat(), 'hora': '20:00', 'formato': 'reel',
                  'loja': lojas.pop() if len(lojas) == 1 else 'misto', 'tema': '%d achadinhos de Natal' % n, 'canal': 'ig',
                  'produtos': [i['id'] for i in esc], 'status': 'planejado', 'num': num, 'video': 'postagens/%s/reel.mp4' % a.id,
                  'objetivo': 'descoberta', 'legenda': legenda,
                  'nota': 'Reel de Natal com trilha sintetizada (tools/reel_natal.py). Ouvir o áudio antes de agendar: o Claude não escuta. Preços e datas valem só até 7 dias após a conferência.'})
    NU.numerar(posts)      # garante o Nº e insere a linha "Link na bio → produto Nº X" antes de "Publicidade"
    NU.gravar_posts(posts)
    return 0


if __name__ == '__main__':
    sys.exit(main())
