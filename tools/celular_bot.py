#!/usr/bin/env python3
"""Bot de controle do Achadinhos no celular-servidor (Termux). Só biblioteca padrão do Python 3.

  python3 -I tools/celular_bot.py --parear          # 1ª vez: espera você mandar /start e grava o seu chat
  python3 -I tools/celular_bot.py                   # fica rodando (serviço do Termux)
  python3 -I tools/celular_bot.py --avisar "texto"  # usado pelas rotinas: manda uma mensagem pra você
  python3 -I tools/celular_bot.py --guarda          # usado pelo cron: confere o servidor e avisa só se algo mudou

Segurança:
  * usa um bot SÓ de controle (crie outro no BotFather); NUNCA o token do bot do site/canal: aquele tem webhook
    no Cloudflare e o Telegram não deixa os dois ouvirem ao mesmo tempo;
  * token e chat ficam em ~/.achadinhos.env (permissão 600), só neste celular; nada disso vai para o repositório;
  * só o chat pareado é atendido; mensagem de qualquer outro chat é ignorada;
  * nenhum texto digitado no Telegram vira comando de shell: os comandos são uma lista fechada.
"""
import datetime, fcntl, json, os, subprocess, sys, time, urllib.error, urllib.request

HOME = os.path.expanduser('~')
REPO = os.environ.get('ACHADINHOS_REPO') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV = os.environ.get('ACHADINHOS_ENV') or os.path.join(HOME, '.achadinhos.env')
API = os.environ.get('CONTROLE_API', 'https://api.telegram.org')
VIVO = os.path.join(HOME, '.achadinhos_bot_vivo')
LOCK = os.path.join(HOME, '.achadinhos_bot.lock')
ESTADO = os.path.join(HOME, '.achadinhos_estado.json')
LOG = os.path.join(HOME, 'conferidor.log')
MAX_MSG = 3800


# ---------- configuração ----------
def ler_env():
    cfg = {}
    try:
        for linha in open(ENV, encoding='utf-8'):
            linha = linha.strip()
            if linha and not linha.startswith('#') and '=' in linha:
                k, v = linha.split('=', 1); cfg[k.strip()] = v.strip().strip('"\'')
    except FileNotFoundError:
        pass
    return cfg


def gravar_env(cfg):
    tmp = ENV + '.tmp'
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        for k, v in cfg.items(): f.write('%s=%s\n' % (k, v))
    os.replace(tmp, ENV); os.chmod(ENV, 0o600)


def ler_estado():
    try: return json.load(open(ESTADO, encoding='utf-8'))
    except (OSError, ValueError): return {}


def gravar_estado(e):
    try: json.dump(e, open(ESTADO, 'w', encoding='utf-8'))
    except OSError: pass


def ler_json(rel, padrao):
    try: return json.load(open(os.path.join(REPO, rel), encoding='utf-8'))
    except (OSError, ValueError): return padrao


# ---------- Telegram ----------
class Falha(Exception): pass


def chamar(token, metodo, dados=None, espera=30):
    req = urllib.request.Request('%s/bot%s/%s' % (API, token, metodo), data=json.dumps(dados or {}).encode(),
                                 headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=espera) as r: corpo = json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try: corpo = json.loads(e.read().decode())
        except Exception: corpo = {}
        raise Falha('HTTP %d: %s' % (e.code, (corpo.get('description') or '')[:160]))
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise Falha(str(e).replace(token, '***')[:160])
    if not corpo.get('ok'): raise Falha((corpo.get('description') or 'resposta sem ok')[:160])
    return corpo['result']


def enviar(token, chat, texto):
    texto = texto.strip() or '(vazio)'
    for i in range(0, len(texto), MAX_MSG):
        try: chamar(token, 'sendMessage', {'chat_id': chat, 'text': texto[i:i + MAX_MSG], 'disable_web_page_preview': True})
        except Falha as e: print('falha ao enviar:', e); return False
    return True


# ---------- comandos (lista fechada) ----------
def idade(ts):
    s = max(0, int(time.time() - ts))
    if s < 90: return '%d s' % s
    if s < 5400: return '%d min' % (s // 60)
    if s < 172800: return '%d h' % (s // 3600)
    return '%d dias' % (s // 86400)


def git(args, espera=120):
    try:
        r = subprocess.run(['git'] + args, cwd=REPO, capture_output=True, text=True, timeout=espera)
        return r.returncode, (r.stdout + r.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, str(e)


def cmd_status():
    L = ['Servidor do Achadinhos', 'agora: %s' % datetime.datetime.now().strftime('%d/%m/%Y %H:%M')]
    cel = ler_json('dados/celular.json', {})
    if cel:
        L.append('Último conferidor com publicação: %s (lidos %s, aplicados %s, presos %s)' % (
            cel.get('ultima_execucao', '?'), cel.get('lidos', '?'), cel.get('aplicados', '?'), cel.get('presos', '?')))
        if cel.get('bloqueios'): L.append('Bloqueios das lojas: %s' % cel['bloqueios'])
    else:
        L.append('Conferidor: ainda não publicou nada (modo teste).')
    try: L.append('Log do conferidor: última rodada há %s' % idade(os.path.getmtime(LOG)))
    except OSError: L.append('Log do conferidor: nenhuma rodada ainda.')
    aud = ler_json('dados/auditoria.json', {})
    if aud:
        c = aud.get('contagem', {})
        L.append('Auditoria (%s): ALTO %d, MÉDIO %d, INFO %d' % (aud.get('gerado', '?'), c.get('ALTO', 0), c.get('MEDIO', 0), c.get('INFO', 0)))
    fila = proximos()
    L.append('Posts agendados: %d (próximo: %s)' % (len(fila), fila[0] if fila else 'nenhum'))
    rc, out = git(['log', '-1', '--format=%cd', '--date=format:%d/%m %H:%M'])
    L.append('Repositório local: último commit %s' % (out if rc == 0 else 'desconhecido'))
    return '\n'.join(L)


def proximos(n=None):
    agora = datetime.datetime.now().strftime('%Y-%m-%d %H:%M')
    ag = [p for p in ler_json('dados/posts.json', []) if p.get('status') == 'agendado']
    ag.sort(key=lambda p: (p.get('data', ''), p.get('hora', '')))
    fut = [p for p in ag if '%s %s' % (p.get('data', ''), p.get('hora', '')) >= agora]
    saida = ['%s/%s %s %s: %s' % (p['data'][8:10], p['data'][5:7], p.get('hora', ''), p.get('formato', ''), (p.get('tema') or '')[:50]) for p in fut]
    return saida[:n] if n else saida


def cmd_fila():
    f = proximos(8)
    return 'Próximos posts agendados:\n' + '\n'.join(f) if f else 'Nenhum post agendado daqui pra frente.'


def cmd_auditoria():
    aud = ler_json('dados/auditoria.json', {})
    if not aud: return 'Sem dados de auditoria ainda (git pull?).'
    alto = [a for a in aud.get('achados', []) if a.get('nivel') == 'ALTO']
    c = aud.get('contagem', {})
    L = ['Auditoria %s: ALTO %d, MÉDIO %d' % (aud.get('gerado', '?'), c.get('ALTO', 0), c.get('MEDIO', 0))]
    for a in alto[:6]: L.append('- [%s] %s' % (a.get('area', ''), a.get('texto', '')[:220]))
    return '\n'.join(L)


def cmd_log():
    try: linhas = open(LOG, encoding='utf-8', errors='replace').read().splitlines()[-25:]
    except OSError: return 'Ainda não há log do conferidor.'
    return '\n'.join(linhas)


def cmd_atualizar():
    rc, out = git(['pull', '--rebase', '--autostash'])
    return ('Repositório atualizado.\n' if rc == 0 else 'Falhou:\n') + out[-600:]


def disparar(args):
    """Roda uma rotina em segundo plano, desligada do bot (reiniciar o bot não a mata)."""
    try:
        subprocess.Popen(['bash', os.path.join(REPO, 'tools', 'celular_rotinas.sh')] + args, cwd=REPO,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        return True
    except OSError: return False


def cmd_conferir():
    return ('Conferidor rodando (publica se passar na sincronia). Aviso quando terminar.' if disparar(['conferir'])
            else 'Não consegui iniciar o conferidor.')


def cmd_teste():
    return ('Teste rodando (não grava nada; só calibra as lojas). Mando o resumo por loja quando terminar.' if disparar(['teste'])
            else 'Não consegui iniciar o teste.')


AJUDA = ('Comandos:\n/status  situação do servidor\n/fila  próximos posts\n/auditoria  alertas altos\n'
         '/teste  testa e calibra as lojas (não grava)\n/conferir  confere preços e publica\n/log  fim do log do conferidor\n'
         '/atualizar  puxa o repositório\n/reiniciar  reinicia o bot')
COMANDOS = {'/status': cmd_status, '/fila': cmd_fila, '/auditoria': cmd_auditoria, '/log': cmd_log,
            '/atualizar': cmd_atualizar, '/conferir': cmd_conferir, '/teste': cmd_teste,
            '/ajuda': lambda: AJUDA, '/start': lambda: AJUDA}


def tratar(texto):
    """Devolve (resposta, reiniciar). Só aceita comandos da lista; o resto recebe a ajuda."""
    cmd = (texto or '').strip().split()[0].split('@')[0].lower() if (texto or '').strip() else ''
    if cmd == '/reiniciar': return 'Reiniciando o bot...', True
    f = COMANDOS.get(cmd)
    if not f: return 'Não entendi. ' + AJUDA, False
    try: return f(), False
    except Exception as e: return 'Erro ao executar %s: %s' % (cmd, str(e)[:200]), False


# ---------- guarda (cron) ----------
def guarda(token, chat):
    """Avisa uma vez por problema: bot de auditoria ALTO novo, conferidor parado, repositório sem atualizar."""
    est = ler_estado(); avisos = []
    aud = ler_json('dados/auditoria.json', {})
    alto = [a for a in aud.get('achados', []) if a.get('nivel') == 'ALTO']
    chave = '|'.join(sorted((a.get('area', '') + a.get('texto', ''))[:80] for a in alto))
    if alto and chave != est.get('alto'):
        avisos.append('Auditoria com ALTO (%s):\n%s' % (aud.get('gerado', '?'), '\n'.join('- [%s] %s' % (a.get('area', ''), a.get('texto', '')[:200]) for a in alto[:4])))
    est['alto'] = chave
    if os.path.exists(os.path.join(HOME, '.achadinhos_conferidor_agendado')):
        try:
            h = (time.time() - os.path.getmtime(LOG)) / 3600
            if h > 30 and time.time() - est.get('aviso_parado', 0) > 12 * 3600:
                avisos.append('Conferidor sem rodar há %d h (log parado). Veja /log.' % h); est['aviso_parado'] = time.time()
        except OSError:
            if time.time() - est.get('aviso_parado', 0) > 12 * 3600:
                avisos.append('Conferidor agendado, mas nunca gerou log. Veja /log.'); est['aviso_parado'] = time.time()
    gravar_estado(est)
    for a in avisos: enviar(token, chat, a)
    return 0


# ---------- principal ----------
def uma_instancia():
    f = open(LOCK, 'w')
    try: fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError: return None
    return f


def parear(token):
    print('Abra o Telegram, procure o seu bot de controle e mande /start. Esperando (até 5 min)...')
    fim = time.time() + 300; offset = 0
    while time.time() < fim:
        try: ups = chamar(token, 'getUpdates', {'offset': offset, 'timeout': 25}, espera=40)
        except Falha as e:
            if '409' in str(e):
                print('Este token já tem webhook: é o bot do site/canal. Crie OUTRO bot no BotFather só para controle.'); return 2
            print('erro:', e); time.sleep(3); continue
        for u in ups:
            offset = u['update_id'] + 1
            m = u.get('message') or {}
            if (m.get('text') or '').strip().lower().startswith('/start') and m.get('chat', {}).get('type') == 'private':
                cfg = ler_env(); cfg['CONTROLE_CHAT'] = str(m['chat']['id']); gravar_env(cfg)
                enviar(token, m['chat']['id'], 'Pareado. Só este chat controla o servidor.\n\n' + AJUDA)
                print('Pareado. Chat salvo em %s (nunca vai para o repositório).' % ENV); return 0
    print('Ninguém mandou /start. Rode --parear de novo.'); return 1


def servir(token, chat):
    trava = uma_instancia()
    if trava is None: print('Bot já está rodando.'); return 0
    est = ler_estado()
    if time.time() - est.get('inicio', 0) > 600:
        enviar(token, chat, 'Servidor do Achadinhos ligado (%s). /ajuda mostra os comandos.' % datetime.datetime.now().strftime('%d/%m %H:%M'))
    est['inicio'] = time.time(); gravar_estado(est)
    offset = 0; espera_erro = 2
    while True:
        open(VIVO, 'w').write(str(time.time()))
        try: ups = chamar(token, 'getUpdates', {'offset': offset, 'timeout': 45}, espera=60); espera_erro = 2
        except Falha as e:
            print('getUpdates:', e); time.sleep(espera_erro); espera_erro = min(espera_erro * 2, 60); continue
        for u in ups:
            offset = u['update_id'] + 1
            m = u.get('message') or {}
            if str(m.get('chat', {}).get('id')) != chat: continue          # só o chat pareado
            resp, reiniciar = tratar(m.get('text'))
            enviar(token, chat, resp)
            if reiniciar: return 0                                         # o serviço (runit) sobe de novo


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    cfg = ler_env(); token = cfg.get('CONTROLE_TOKEN', ''); chat = cfg.get('CONTROLE_CHAT', '')
    if not token:
        print('Falta CONTROLE_TOKEN em %s (rode tools/celular_servidor.sh).' % ENV); return 2
    if '--parear' in a: return parear(token)
    if not chat:
        print('Bot ainda não pareado: rode  python3 -I tools/celular_bot.py --parear'); return 2
    if '--avisar' in a:
        i = a.index('--avisar'); texto = ' '.join(a[i + 1:]) or '(sem texto)'
        return 0 if enviar(token, chat, texto) else 1
    if '--guarda' in a: return guarda(token, chat)
    return servir(token, chat)


if __name__ == '__main__':
    try: sys.exit(main())
    except KeyboardInterrupt: sys.exit(130)
