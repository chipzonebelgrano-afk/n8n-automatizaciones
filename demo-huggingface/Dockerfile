# n8n en un Space de Hugging Face (gratis) con las tres plantillas ya cargadas.
# Se puede pegar tal cual en el Dockerfile de un Space nuevo de tipo Docker:
# baja las plantillas y el arranque de este repo (tiene que ser público).
FROM n8nio/n8n:2.50.15

ENV N8N_PORT=7860 \
    N8N_LISTEN_ADDRESS=0.0.0.0 \
    N8N_PROTOCOL=https \
    N8N_PROXY_HOPS=1 \
    N8N_DIAGNOSTICS_ENABLED=false \
    N8N_PERSONALIZATION_ENABLED=false \
    GENERIC_TIMEZONE=America/Argentina/Buenos_Aires \
    TZ=America/Argentina/Buenos_Aires

ARG REPO=https://raw.githubusercontent.com/chipzonebelgrano-afk/n8n-automatizaciones/main
ADD --chown=node:node ${REPO}/workflows/1-remito-por-foto-ia-sheets.json /plantillas/
ADD --chown=node:node ${REPO}/workflows/2-resenas-google-ia-aprobacion.json /plantillas/
ADD --chown=node:node ${REPO}/workflows/3-recordatorio-turnos-whatsapp.json /plantillas/
ADD --chown=node:node ${REPO}/demo-huggingface/arrancar.sh /arrancar.sh

USER node
EXPOSE 7860
ENTRYPOINT ["tini", "--", "sh", "/arrancar.sh"]
