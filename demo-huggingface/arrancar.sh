#!/bin/sh
# Arranque de n8n en el Space de Hugging Face.
# - La dirección pública la da Hugging Face en SPACE_HOST: con eso n8n arma
#   los webhooks de Telegram y WhatsApp.
# - Si hay secretos DB_POSTGRESDB_*, usa esa base (no se pierde nada al
#   reiniciar); si no, guarda en el disco del Space, que se borra al reiniciar.
# - Carga las tres plantillas solo si no están (no pisa tus cambios).
set -e
if [ -n "$SPACE_HOST" ]; then
  export N8N_HOST="$SPACE_HOST" WEBHOOK_URL="https://$SPACE_HOST/" N8N_EDITOR_BASE_URL="https://$SPACE_HOST/"
fi
if [ -n "$DB_POSTGRESDB_HOST" ]; then
  export DB_TYPE=postgresdb
  export DB_POSTGRESDB_PORT="${DB_POSTGRESDB_PORT:-5432}" DB_POSTGRESDB_DATABASE="${DB_POSTGRESDB_DATABASE:-postgres}"
  export DB_POSTGRESDB_SSL_ENABLED=true DB_POSTGRESDB_SSL_REJECT_UNAUTHORIZED=false
fi
existentes=$(timeout 120 n8n list:workflow --onlyId 2>/dev/null || true)
for f in /plantillas/*.json; do
  id=$(node -e "console.log(require('$f').id)")
  if ! echo "$existentes" | grep -qx "$id"; then
    n8n import:workflow --input="$f" || echo "No pude importar $f"
  fi
done
exec n8n start
