#!/usr/bin/env python3 -I
"""Reel "N achadinhos até R$ X" (vertical 1080x1920, 30 fps, 10 a 15 s, COM trilha e efeitos) feito com o template Remotion.

O que faz, em ordem:
  1. escolhe 2 a 4 ofertas REAIS de dados/itens.json (conferidas há no máximo 7 dias, com foto boa, sem Amazon por padrão,
     sem "a partir de", no máximo 2 por loja, variando categoria, sem repetir produto de Reel recente);
  2. reserva o Nº do produto (tools/numeros.py) ANTES de renderizar: ele aparece em cada card e no final do vídeo
     ("Procure o produto Nº X") e a linha "🔗 Link na bio → produto Nº X" entra na legenda (regra permanente);
  3. renderiza o vídeo com o Remotion (tools/remotion), sintetiza a trilha e os efeitos (tools/reel_audio.py) e junta com ffmpeg;
  4. confere o resultado (duração, 1080x1920, trilha de áudio presente, sem estourar o volume);
  5. grava postagens/<id>/reel.mp4 + capa.jpg e registra o post em dados/posts.json como "planejado" (NUNCA "agendado":
     o Claude não ouve o áudio, então o Herlison escuta antes de agendar).

Uso: python3 -I tools/reel_remotion.py [--n 3] [--id AAAA-MM-DD-achadinhos-da-semana] [--ids id1,id2,id3]
                                       [--incluir-amazon] [--sem-registrar] [--amostra PASTA]
  --ids: escolhe os produtos à mão (ainda valem as travas de preço e foto).
  --amostra PASTA: só grava alguns quadros PNG para conferir o visual (não gera vídeo, não registra).
Precisa de Node 18+ (primeira vez: roda "npm install" sozinho em tools/remotion), ffmpeg, numpy e Pillow.
Variáveis: REEL_CHROME (caminho de um Chrome já instalado, se o Remotion não conseguir baixar o dele),
           REEL_CONCURRENCY (processos de renderização; padrão 1, o mais estável).
"""
import argparse, datetime, html, json, math, os, re, shutil, subprocess, sys, tempfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, 'tools'))
import importlib.util
_spec = importlib.util.spec_from_file_location('numeros', os.path.join(RAIZ, 'tools', 'numeros.py'))
NU = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(NU)
import reel_audio
from PIL import Image

REMOTION = os.path.join(RAIZ, 'tools', 'remotion')
FPS, BPM = 30, 120
T_INTRO, T_OFERTA, T_FIM = 2.0, 2.5, 3.0      # iguais aos de tools/remotion/src/Reel.tsx (INTRO/POR_OFERTA/OUTRO)
IDADE_MAX_DIAS = 7
PRECO_MAX = 100.0                              # o gancho é "até R$ X": só entram ofertas de até R$ 100
LOJAS = {'shopee': 'Shopee', 'amazon': 'Amazon', 'meli': 'Mercado Livre', 'aliexpress': 'AliExpress', 'magalu': 'Magalu',
         'kabum': 'KaBuM!', 'nike': 'Nike', 'dafiti': 'Dafiti', 'adidas': 'adidas', 'docebeleza': 'Doce Beleza', 'puma': 'PUMA',
         'hope': 'Hope Lingerie', 'havaianas': 'Havaianas', 'cea': 'C&A', 'reserva': 'Reserva', 'lauri': 'Lauri Esporte',
         'mizuno': 'Mizuno', 'polishop': 'Polishop'}


def preco_num(p):
    return float(p.replace('.', '').replace(',', '.'))


def foto_local(i):
    """Melhor foto local do item (cards 1200 px > img/*.webp 600 px). Devolve (caminho, lado_menor) ou None."""
    for rel in (os.path.join('img', 'cards', i['id'] + '.jpg'), os.path.join('img', i['id'] + '.webp')):
        p = os.path.join(RAIZ, rel)
        if os.path.exists(p):
            try:
                w, h = Image.open(p).size
            except Exception:
                continue
            if min(w, h) >= 400:
                return p, min(w, h)
    return None


def recentes_em_reels(posts, hoje, dias=14):
    usados = set()
    for p in posts:
        if p.get('formato') == 'reel' and p.get('produtos') and p.get('status') in ('planejado', 'agendado', 'publicado'):
            try:
                if (hoje - datetime.date.fromisoformat(p['data'])).days <= dias:
                    usados.update(p['produtos'])
            except (KeyError, ValueError):
                pass
    return usados


def escolher(n, incluir_amazon, ids_manuais):
    itens = json.load(open(os.path.join(RAIZ, 'dados', 'itens.json'), encoding='utf-8'))
    por_id = {i['id']: i for i in itens}
    hoje = datetime.date.today()
    usados = recentes_em_reels(NU.ler_posts(), hoje)

    def ok(i, manual=False):
        if i.get('pre'):                                   # "a partir de": o preço varia, não dá pra mostrar um número só
            return False
        if i['loja'] == 'amazon' and not incluir_amazon and not manual:   # política de imagens da Amazon Associates ainda não conferida
            return False
        if (hoje - datetime.date.fromisoformat(i['conferido'])).days > IDADE_MAX_DIAS:
            return False
        if preco_num(i['preco']) > PRECO_MAX:
            return False
        return foto_local(i) is not None

    if ids_manuais:
        esc = []
        for pid in ids_manuais:
            i = por_id.get(pid)
            if not i or not ok(i, manual=True):
                raise SystemExit('produto %s não serve (inexistente, conferido há mais de %d dias, acima de R$ %d, com "a partir de" ou sem foto)' % (pid, IDADE_MAX_DIAS, PRECO_MAX))
            esc.append(i)
        return esc

    cand = [i for i in itens if ok(i) and i['id'] not in usados]
    cand.sort(key=lambda i: (i['conferido'], foto_local(i)[1]), reverse=True)   # conferência mais recente e foto maior primeiro
    esc, por_loja, cats = [], {}, set()
    for passo in (0, 1):                                    # passo 0: categoria nova; passo 1: completa o que faltar
        for i in cand:
            if len(esc) == n: break
            if i in esc or por_loja.get(i['loja'], 0) >= 2: continue
            if passo == 0 and i['cat'] in cats: continue
            esc.append(i); cats.add(i['cat']); por_loja[i['loja']] = por_loja.get(i['loja'], 0) + 1
    return esc


def data_conferencia(itens):
    ds = sorted({datetime.date.fromisoformat(i['conferido']) for i in itens})
    f = lambda d: d.strftime('%d/%m/%Y')
    if len(ds) == 1: return f(ds[0])
    if len({(d.month, d.year) for d in ds}) == 1:
        return '%s e %s' % (', '.join('%02d' % d.day for d in ds[:-1]), f(ds[-1]))
    return ' e '.join(f(d) for d in ds)


def npx_cmd():
    exe = shutil.which('npx')
    if not exe: raise SystemExit('Node/npx não encontrado: instale o Node 18+ (nodejs.org)')
    return exe


def remotion(args, extra=()):
    cmd = [npx_cmd(), '--no-install', 'remotion'] + list(args) + list(extra)
    chrome = os.environ.get('REEL_CHROME')
    if chrome: cmd.append('--browser-executable=' + chrome)
    r = subprocess.run(cmd, cwd=REMOTION)
    if r.returncode: raise SystemExit('Remotion falhou (código %d)' % r.returncode)


def preparar_public(pub, esc):
    os.makedirs(os.path.join(pub, 'fotos')); os.makedirs(os.path.join(pub, 'fontes'))
    for f in ('baloo-2-latin-700-normal.woff2', 'nunito-latin-700-normal.woff2', 'nunito-latin-800-normal.woff2'):
        shutil.copy(os.path.join(RAIZ, 'fonts', f), os.path.join(pub, 'fontes', f))
    shutil.copy(os.path.join(RAIZ, 'tools', 'logo.png'), os.path.join(pub, 'logo.png'))
    shutil.copy(os.path.join(RAIZ, 'dados', 'mascote', 'binguinho_acenando.jpg'), os.path.join(pub, 'binguinho.jpg'))
    fotos = []
    for i in esc:
        origem, _ = foto_local(i)
        nome = i['id'] + os.path.splitext(origem)[1]
        shutil.copy(origem, os.path.join(pub, 'fotos', nome)); fotos.append(nome)
    return fotos


def sfx_lista(n):
    s = [(0.0, 'whoosh'), (0.25, 'pop'), (0.5, 'pop'), (0.9, 'pop')]
    for k in range(n):
        b = T_INTRO + k * T_OFERTA
        s += [(b - 0.05, 'whoosh'), (b + 0.45, 'pop'), (b + 0.5, 'cha')]
    b = T_INTRO + n * T_OFERTA
    s += [(b - 0.05, 'whoosh'), (b + 0.1, 'pop'), (b + 0.4, 'pop'), (b + 0.4, 'brilho'), (b + 1.0, 'pop')]
    return s


def conferir_video(caminho, total):
    """Confere o MP4 final. Devolve lista de problemas (vazia = ok) e imprime o resumo."""
    erros = []
    info = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-print_format', 'json', '-show_streams', '-show_format', caminho],
                                     capture_output=True, text=True, check=True).stdout)
    v = [s for s in info['streams'] if s['codec_type'] == 'video']; a = [s for s in info['streams'] if s['codec_type'] == 'audio']
    dur = float(info['format']['duration'])
    if not v or (v[0]['width'], v[0]['height']) != (1080, 1920): erros.append('vídeo não é 1080x1920')
    if not a: erros.append('sem trilha de áudio')
    if abs(dur - total) > 0.3: erros.append('duração %.2f s (esperado %.2f s)' % (dur, total))
    vol = subprocess.run(['ffmpeg', '-hide_banner', '-i', caminho, '-af', 'volumedetect', '-vn', '-f', 'null', '-'], capture_output=True, text=True).stderr
    m = re.search(r'max_volume: (-?[\d.]+) dB', vol); mean = re.search(r'mean_volume: (-?[\d.]+) dB', vol)
    if m and float(m.group(1)) > -0.1: erros.append('áudio estourando (pico %s dB)' % m.group(1))
    if mean and float(mean.group(1)) < -35: erros.append('áudio quase mudo (média %s dB)' % mean.group(1))
    print('conferência: %.2f s, %sx%s, áudio %s, pico %s dB, média %s dB' % (dur, v[0]['width'] if v else '?', v[0]['height'] if v else '?',
          a[0]['codec_name'] if a else 'AUSENTE', m.group(1) if m else '?', mean.group(1) if mean else '?'))
    return erros


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--n', type=int, default=3)
    ap.add_argument('--id', default=datetime.date.today().isoformat() + '-achadinhos-da-semana')
    ap.add_argument('--ids', default='')
    ap.add_argument('--incluir-amazon', action='store_true')
    ap.add_argument('--sem-registrar', action='store_true')
    ap.add_argument('--amostra', metavar='PASTA')
    a = ap.parse_args()
    if not 2 <= a.n <= 4: raise SystemExit('--n deve ser de 2 a 4')

    ids = [x for x in a.ids.split(',') if x]
    esc = escolher(a.n, a.incluir_amazon, ids)
    if len(esc) < 2: print('poucas ofertas boas e atuais (%d): nada gerado' % len(esc)); return 1
    n = len(esc)
    teto = int(math.ceil(max(preco_num(i['preco']) for i in esc) / 10.0) * 10)
    dataconf = data_conferencia(esc)
    total = T_INTRO + n * T_OFERTA + T_FIM

    # Nº do produto: reservado ANTES de renderizar (aparece no vídeo). Post já existente com Nº mantém o dele.
    posts = NU.ler_posts()
    existente = next((p for p in posts if p['id'] == a.id), None)
    num = (existente or {}).get('num') or (max([p.get('num') or 0 for p in posts] + [0]) + 1)

    if not os.path.isdir(os.path.join(REMOTION, 'node_modules')):
        print('primeira vez: instalando o Remotion (npm install)…')
        if subprocess.run([shutil.which('npm') or 'npm', 'install'], cwd=REMOTION).returncode: raise SystemExit('npm install falhou')

    with tempfile.TemporaryDirectory() as tmp:
        pub = os.path.join(tmp, 'public'); fotos = preparar_public(pub, esc)
        props = {'itens': [{'foto': f, 'nome': html.unescape(i['nome']).strip(), 'loja': LOJAS.get(i['loja'], i['loja'].title()),
                            'preco': i['preco']} for f, i in zip(fotos, esc)], 'teto': teto, 'num': num, 'dataConf': dataconf}
        pj = os.path.join(tmp, 'props.json'); json.dump(props, open(pj, 'w', encoding='utf-8'), ensure_ascii=False)
        base = ['--props=' + pj, '--public-dir=' + pub]
        if a.amostra:
            os.makedirs(a.amostra, exist_ok=True)
            for fr in (25, 60 + 30, 60 + 75 + 40, 60 + 75 * n + 20, 60 + 75 * n + 80):
                remotion(['still', 'src/index.ts', 'Reel', os.path.abspath(os.path.join(a.amostra, 'q_%04d.png' % fr)), '--frame=%d' % fr], base)
            print('amostras em', a.amostra); return 0

        pasta = os.path.join(RAIZ, 'postagens', a.id); os.makedirs(pasta, exist_ok=True)
        mudo = os.path.join(tmp, 'mudo.mp4')
        remotion(['render', 'src/index.ts', 'Reel', mudo], base + ['--muted', '--concurrency=' + os.environ.get('REEL_CONCURRENCY', '1')])
        wav = os.path.join(tmp, 'trilha.wav'); reel_audio.salvar(wav, reel_audio.sintetizar(total, BPM, sfx_lista(n)))
        saida = os.path.join(pasta, 'reel.mp4')
        r = subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', mudo, '-i', wav, '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k',
                            '-af', 'alimiter=limit=0.7:level=0,volume=-1.5dB', '-t', '%.2f' % total, '-movflags', '+faststart', saida])
        if r.returncode: raise SystemExit('ffmpeg falhou ao juntar o áudio')
        capa_png = os.path.join(tmp, 'capa.png')
        remotion(['still', 'src/index.ts', 'Reel', capa_png, '--frame=%d' % (60 + 30)], base)
        Image.open(capa_png).convert('RGB').crop((0, 285, 1080, 1635)).save(os.path.join(pasta, 'capa.jpg'), 'JPEG', quality=90)

    erros = conferir_video(saida, total)
    if erros:
        print('PROBLEMAS:', '; '.join(erros)); return 2

    linhas = ['%d. %s: R$ %s (%s, conferido em %s)' % (k, html.unescape(i['nome']).strip(), i['preco'], LOJAS.get(i['loja'], i['loja'].title()),
              datetime.date.fromisoformat(i['conferido']).strftime('%d/%m/%Y')) for k, i in enumerate(esc, 1)]
    legenda = ('%d achadinhos até R$ %d 🛍️\n\n%s\n\nO preço pode mudar: confirme na loja antes de comprar.\n'
               'Todas as ofertas, com preço e data, no site: link na bio 🔗\nGostou? Curte, salva e manda pra quem compra online.\n\n'
               'Publicidade: links de afiliado.\n\n#achadinhos #ofertas #comprasonline #achadinhosdobinga') % (n, teto, '\n'.join(linhas))
    print('Reel: %s (%.1f s, %d itens, Nº %d)\n%s' % (saida, total, n, num, legenda))
    if not a.sem_registrar and not existente:
        lojas = {i['loja'] for i in esc}
        posts.append({'id': a.id, 'data': datetime.date.today().isoformat(), 'hora': '12:30', 'formato': 'reel',
                      'loja': lojas.pop() if len(lojas) == 1 else 'misto', 'tema': '%d achadinhos até R$ %d' % (n, teto), 'canal': 'ig',
                      'produtos': [i['id'] for i in esc], 'status': 'planejado', 'num': num, 'video': 'postagens/%s/reel.mp4' % a.id,
                      'objetivo': 'descoberta', 'legenda': legenda,
                      'nota': 'Reel Remotion com trilha sintetizada (tools/reel_remotion.py). Ouvir o áudio antes de agendar: o Claude não escuta.'})
        NU.numerar(posts)      # garante o Nº e insere a linha "Link na bio → produto Nº X" antes de "Publicidade"
        NU.gravar_posts(posts)
    return 0


if __name__ == '__main__':
    sys.exit(main())
