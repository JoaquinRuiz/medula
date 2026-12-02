#!/usr/bin/env bash
# Hook de Claude Code para Médula. Reenvía el JSON del hook (stdin) al servidor y
# devuelve su respuesta, que ya viene en el formato de salida de los hooks.
#
#   medula-hook.sh pre   (PreToolUse  -> /acquire)
#   medula-hook.sh post  (PostToolUse -> /notify)
#   medula-hook.sh fin   (SessionEnd  -> /release)
#
# Entorno: MEDULA_URL (por defecto http://127.0.0.1:8787), MEDULA_AGENTE y MEDULA_TAREA. Sin MEDULA_AGENTE,
# Médula identifica al agente por su session_id: es lo normal fuera del laboratorio (`medula init`).
# Si Médula no responde, en `pre` sale con código 2: la herramienta queda
# bloqueada. Un hook `http` la dejaría pasar y el experimento quedaría contaminado.
set -uo pipefail

modo="${1:-}"
case "$modo" in
  pre) ruta=acquire; max=${MEDULA_HOOK_TIMEOUT:-290} ;;
  post) ruta=notify; max=55 ;;
  fin) ruta=release; max=10 ;;
  *) echo "uso: $0 pre|post|fin" >&2; exit 1 ;;
esac

MEDULA_URL="${MEDULA_URL:-http://127.0.0.1:8787}"

respuesta=$(curl -sS --fail-with-body --max-time "$max" \
  -H 'Content-Type: application/json' \
  -H "X-Medula-Agente: ${MEDULA_AGENTE:-}" \
  -H "X-Medula-Tarea: ${MEDULA_TAREA:-}" \
  --data-binary @- "${MEDULA_URL%/}/$ruta" 2>&1)
rc=$?

if [[ $rc -eq 28 ]]; then  # plazo de curl agotado: Médula sigue viva, pero la decisión no llegó a tiempo
  echo "Médula no ha decidido en ${max} s ($respuesta). La acción queda bloqueada; vuelve a intentarla." >&2
  [[ "$modo" == pre ]] && exit 2 || exit 0
fi
if [[ $rc -ne 0 ]]; then
  echo "Médula no responde en ${MEDULA_URL} ($respuesta). La acción queda bloqueada hasta que vuelva: arráncala con \`medula servir\` en la raíz del repositorio." >&2
  [[ "$modo" == pre ]] && exit 2 || exit 0
fi
printf '%s' "$respuesta"
