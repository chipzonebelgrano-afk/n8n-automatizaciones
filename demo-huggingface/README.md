---
title: Automatizaciones n8n para talleres
emoji: 🔧
colorFrom: blue
colorTo: yellow
sdk: docker
app_port: 7860
pinned: false
---

# n8n con las tres plantillas cargadas

Levanta n8n 2.50.15 y carga solo las tres plantillas la primera vez que arranca.
La dirección pública para Telegram y WhatsApp la toma sola de Hugging Face.

**Ojo:** apenas el Space está andando, entrá y creá tu usuario: el primero que
entra a un n8n nuevo queda como dueño.

## Para que no se pierda nada al reiniciar (opcional)

Sin base de datos, cada vez que el Space se reinicia (o se duerme después de
48 h sin uso) se borra lo que configuraste. Para guardarlo en Postgres
(por ejemplo, Supabase gratis), cargá en *Settings → Variables and secrets*:

| Secreto | Qué va |
| --- | --- |
| `DB_POSTGRESDB_HOST` | Host de la base (Supabase: *Connect → Session pooler*) |
| `DB_POSTGRESDB_USER` | Usuario (`postgres.<proyecto>`) |
| `DB_POSTGRESDB_PASSWORD` | Contraseña de la base |
| `N8N_ENCRYPTION_KEY` | Una clave larga al azar; no cambiarla después |
