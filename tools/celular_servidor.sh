#!/data/data/com.termux/files/usr/bin/bash
# Transforma o celular em servidor 24h do Achadinhos (Termux). Pode rodar de novo sem estragar nada.
#   pkg update -y && pkg install -y git
#   git clone https://github.com/herlison14/achadinhos ~/achadinhos && bash ~/achadinhos/tools/celular_servidor.sh
# Opções:
#   --agendar-conferidor      liga a conferência de preços às 07:30 e 17:30 (só depois de validar o /teste)
#   --desagendar-conferidor   desliga essa agenda
# O token do bot de controle é digitado AQUI, no celular, sem aparecer na tela; não vai para o chat nem para o GitHub.
set -e
REPO="$HOME/achadinhos"
PREFIXO="${PREFIX:-/data/data/com.termux/files/usr}"
MARCA="$HOME/.achadinhos_conferidor_agendado"
ENV="$HOME/.achadinhos.env"

case "$1" in
  --agendar-conferidor) touch "$MARCA" ;;
  --desagendar-conferidor) rm -f "$MARCA" ;;
esac

echo "== 1/6 Pacotes"
pkg update -y; pkg install -y python git gh cronie termux-services termux-api

echo "== 2/6 Repositório e login no GitHub (código no navegador; a chave fica só neste celular)"
[ -d "$REPO/.git" ] || git clone https://github.com/herlison14/achadinhos "$REPO"
cd "$REPO"; git pull --rebase --autostash
gh auth status >/dev/null 2>&1 || gh auth login -p https -h github.com -w
gh auth setup-git
git config user.name  "Achadinhos (celular)"
git config user.email "herlison14@users.noreply.github.com"

echo "== 3/6 Bot de controle no Telegram"
if ! grep -q '^CONTROLE_TOKEN=.\+' "$ENV" 2>/dev/null; then
  echo "No Telegram, abra o @BotFather, mande /newbot e crie um bot NOVO só para controle."
  echo "Não use o bot do canal/site: ele já tem webhook no Cloudflare."
  read -r -s -p "Cole o token do bot novo (não aparece na tela): " TOKEN; echo
  if [ -n "$TOKEN" ]; then (umask 077; printf 'CONTROLE_TOKEN=%s\n' "$TOKEN" > "$ENV"); chmod 600 "$ENV"
  else echo "Sem token: pulei o bot. Rode este script de novo quando tiver."; fi
  unset TOKEN
fi
if grep -q '^CONTROLE_TOKEN=.\+' "$ENV" 2>/dev/null && ! grep -q '^CONTROLE_CHAT=.\+' "$ENV"; then
  python3 -I tools/celular_bot.py --parear || echo "Pareamento não concluído: rode  python3 -I ~/achadinhos/tools/celular_bot.py --parear"
fi

echo "== 4/6 Serviço do bot (liga sozinho e reinicia se cair)"
SV="$PREFIXO/var/service/achadinhos-bot"
mkdir -p "$SV/log"
cat > "$SV/run" <<EOF
#!$PREFIXO/bin/sh
cd "$REPO"
exec python3 -I tools/celular_bot.py 2>&1
EOF
chmod +x "$SV/run"
ln -sf "$PREFIXO/share/termux-services/svlogger" "$SV/log/run"
. "$PREFIXO/etc/profile.d/start-services.sh" 2>/dev/null || true
sv-enable achadinhos-bot 2>/dev/null || true
sv-enable crond 2>/dev/null || true

echo "== 5/6 Início automático depois de reiniciar o celular (precisa do app Termux:Boot aberto uma vez)"
mkdir -p "$HOME/.termux/boot"
cat > "$HOME/.termux/boot/achadinhos.sh" <<EOF
#!$PREFIXO/bin/sh
termux-wake-lock
. $PREFIXO/etc/profile.d/start-services.sh
EOF
chmod +x "$HOME/.termux/boot/achadinhos.sh"

echo "== 6/6 Agenda (cron)"
ATUAL="$(crontab -l 2>/dev/null || true)"
LIMPO="$(printf '%s\n' "$ATUAL" | sed '/# achadinhos-inicio/,/# achadinhos-fim/d' | grep -v 'conferidor_celular' || true)"
{
  printf '%s\n' "$LIMPO"
  echo "# achadinhos-inicio"
  echo "*/30 * * * * bash $REPO/tools/celular_rotinas.sh guarda >> $HOME/guarda.log 2>&1"
  if [ -f "$MARCA" ]; then echo "30 7,17 * * * bash $REPO/tools/celular_rotinas.sh conferir >> $HOME/rotinas.log 2>&1"; fi
  echo "# achadinhos-fim"
} | crontab -
termux-wake-lock 2>/dev/null || true
sv up crond 2>/dev/null || true

echo
if [ -f "$MARCA" ]; then echo "Conferência de preços AGENDADA (07:30 e 17:30)."
else echo "Conferência de preços NÃO agendada (ainda em teste). No Telegram, mande /teste e depois avise o Claude."; fi
echo "Pronto. Mande /status para o seu bot de controle."
