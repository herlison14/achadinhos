// Worker `agendador-binga`: acorda o robô do Instagram no minuto certo.
// O agendamento do GitHub Actions atrasa horas; o cron da Cloudflare não.
// A cada 10 minutos olha dados/posts.json (público) e, se houver post do Instagram
// "agendado" cujo horário (Brasília) já passou, dispara o workflow instagram.yml (acao=publicar).
// Também dispara as métricas dos Stories (stories-metricas.yml) a cada 3 h, porque o cron do GitHub
// pula essas execuções quase todo dia e a Meta só mostra os números do Story nas 24 h em que ele está no ar.
// Segredo necessário: GH_TOKEN (token fine-grained só deste repositório, permissão Actions: leitura e escrita).
// Não guarda nem mostra nada além disso; não tem rotas públicas.
const REPO = 'herlison14/achadinhos';
const POSTS = 'https://raw.githubusercontent.com/' + REPO + '/main/dados/posts.json';

function agoraBrasilia() {
  // Brasil sem horário de verão: UTC-3 fixo. Formato AAAA-MM-DDTHH:MM para comparar como texto.
  return new Date(Date.now() - 3 * 3600 * 1000).toISOString().slice(0, 16);
}

async function devidos() {
  const r = await fetch(POSTS + '?t=' + Date.now(), { cf: { cacheTtl: 0 } });
  if (!r.ok) throw new Error('posts.json: HTTP ' + r.status);
  const agora = agoraBrasilia();
  return (await r.json()).filter(
    (p) => p.canal === 'ig' && p.status === 'agendado' && p.data && p.hora && p.data + 'T' + p.hora <= agora
  );
}

// Métricas dos Stories: na passada do cron entre :30 e :39 das horas UTC 0, 3, 6, ... (21:30, 00:30, 03:30... em Brasília).
function horaDasMetricas(quando) {
  const d = new Date(quando);
  return d.getUTCHours() % 3 === 0 && d.getUTCMinutes() >= 30 && d.getUTCMinutes() < 40;
}

async function disparar(env, fluxo = 'instagram.yml', inputs = { acao: 'publicar' }) {
  const r = await fetch('https://api.github.com/repos/' + REPO + '/actions/workflows/' + fluxo + '/dispatches', {
    method: 'POST',
    headers: {
      Authorization: 'Bearer ' + env.GH_TOKEN,
      Accept: 'application/vnd.github+json',
      'X-GitHub-Api-Version': '2022-11-28',
      'User-Agent': 'agendador-binga',
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(inputs ? { ref: 'main', inputs } : { ref: 'main' }),
  });
  if (r.status !== 204) throw new Error('GitHub recusou o disparo de ' + fluxo + ': HTTP ' + r.status);
}

export default {
  async scheduled(event, env, ctx) {
    if (!env.GH_TOKEN) { console.log('sem GH_TOKEN'); return; }
    if (horaDasMetricas(event.scheduledTime)) {
      // Independente do publicador: se o posts.json falhar, as métricas saem do mesmo jeito.
      try { await disparar(env, 'stories-metricas.yml', null); console.log('métricas dos Stories disparadas'); }
      catch (e) { console.log(String(e)); }
    }
    const fila = await devidos();
    if (!fila.length) { console.log('nada no horário'); return; }
    await disparar(env);
    console.log('disparado para: ' + fila.map((p) => p.id).join(', '));
  },
  async fetch() {
    return new Response('Not found', { status: 404 });
  },
};
