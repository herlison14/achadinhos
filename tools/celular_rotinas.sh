#!/data/data/com.termux/files/usr/bin/bash
# Rotinas do celular-servidor. Chamado pelo cron e pelo bot de controle (nunca digite segredo aqui).
#   celular_rotinas.sh guarda     a cada 30 min: atualiza o repositório, confere o bot e avisa só se algo mudou
#   celular_rotinas.sh conferir   confere preços e publica (precisa do teste/calibração feito antes)
#   celular_rotinas.sh teste      lê e calibra as lojas, não grava nada
REPO="${ACHADINHOS_REPO:-$HOME/achadinhos}"
LOG="$HOME/conferidor.log"
TRAVA="$HOME/.achadinhos_trava"
VIVO="$HOME/.achadinhos_bot_vivo"
cd "$REPO" || exit 1
termux-wake-lock 2>/dev/null || true

avisar() { python3 -I tools/celular_bot.py --avisar "$1" >/dev/null 2>&1 || true; }

# trava simples (mkdir é atômico): impede o git do guarda de mexer no repositório durante o conferidor.
# Trava com mais de 3 h é considerada abandonada (celular reiniciou no meio).
travar() {
  if [ -d "$TRAVA" ] && [ -n "$(find "$TRAVA" -maxdepth 0 -mmin +180 2>/dev/null)" ]; then rmdir "$TRAVA" 2>/dev/null; fi
  mkdir "$TRAVA" 2>/dev/null
}
soltar() { rmdir "$TRAVA" 2>/dev/null || true; }
atualizar() { git pull --rebase --autostash -q >/dev/null 2>&1 || git rebase --abort >/dev/null 2>&1 || true; }
girar_log() { if [ -f "$LOG" ] && [ "$(wc -c < "$LOG")" -gt 2000000 ]; then mv "$LOG" "$LOG.1"; fi; }

case "$1" in
  guarda)
    if travar; then trap soltar EXIT; atualizar; fi
    if command -v sv >/dev/null 2>&1; then
      if [ ! -f "$VIVO" ] || [ -n "$(find "$VIVO" -mmin +10 2>/dev/null)" ]; then
        sv restart achadinhos-bot >/dev/null 2>&1 || sv up achadinhos-bot >/dev/null 2>&1 || true
      fi
    fi
    python3 -I tools/celular_bot.py --guarda >/dev/null 2>&1 || true
    ;;
  conferir|teste)
    if ! travar; then avisar "Já há uma rodada em andamento; este pedido ($1) foi ignorado."; exit 0; fi
    trap soltar EXIT
    atualizar; girar_log
    SAIDA="$(mktemp "$HOME/.achadinhos_saida.XXXXXX")"
    { echo; echo "===== $1 $(date '+%d/%m/%Y %H:%M') ====="; } >> "$LOG"
    if [ "$1" = "conferir" ]; then ARGS="--aplicar --limite 120"; else ARGS="--limite 150"; fi
    python3 -I tools/conferidor_celular.py $ARGS > "$SAIDA" 2>&1; RC=$?
    cat "$SAIDA" >> "$LOG"
    TRECHO="$(sed -n '/^Resumo por loja:/,$p' "$SAIDA" | head -70)"
    [ -n "$TRECHO" ] || TRECHO="$(tail -15 "$SAIDA")"
    rm -f "$SAIDA"
    avisar "Conferidor ($1) terminou (código $RC).
$TRECHO"
    exit "$RC"
    ;;
  *)
    echo "uso: celular_rotinas.sh guarda|conferir|teste"; exit 2
    ;;
esac
