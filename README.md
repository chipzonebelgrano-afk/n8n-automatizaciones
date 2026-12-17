# Automatizaciones con n8n para un servicio técnico

Tres automatizaciones basadas en las que corren todos los días en **Zonik**, el sistema de gestión que armé para mi
taller de reparación de notebooks (ChipZone, Buenos Aires), rehechas como plantillas de **n8n** para cualquier
negocio de servicio. Cada una combina IA con reglas en código: la IA propone y el código decide qué sale solo y qué
tiene que ver el dueño.

| | Automatización | Servicios |
| --- | --- | --- |
| 1 | [Remito por foto → IA → planilla](#1-remito-por-foto--ia--planilla) | Telegram, Google Gemini (visión), Google Sheets |
| 2 | [Reseñas de Google con IA y aprobación](#2-reseñas-de-google-con-ia-y-aprobación) | Google Business Profile, Gemini, Telegram |
| 3 | [Recordatorio de turnos por WhatsApp](#3-recordatorio-de-turnos-por-whatsapp) | Google Calendar, WhatsApp Cloud API, Google Sheets, Telegram |

Los archivos para importar en n8n están en [`workflows/`](workflows). Probados con n8n 2.50.

🎬 [Video de 1:30 con las tres andando](capturas/video-demo.mp4) (datos de ejemplo).

---

## 1. Remito por foto → IA → planilla

![Workflow del remito](capturas/1-remito.png)

El dueño le manda a un bot de Telegram la foto (o el PDF) del remito de un proveedor. Gemini lee qué repuesto es,
el proveedor, la fecha, el monto, la garantía y el número, y lo guarda en una fila de Google Sheets. El bot
contesta qué guardó y qué no pudo leer.

Lo que controla el código y no la IA:
- Solo acepta mensajes del chat del dueño.
- Cada dato se valida: una fecha futura, un monto imposible o una garantía rara quedan vacíos, nunca adivinados.
- Saca CUIT, CUIL y DNI aunque figuren en el papel.
- No carga dos veces la misma foto.
- Distingue «no figura» de «figura pero no se lee», y avisa lo segundo para completarlo a mano.

## 2. Reseñas de Google con IA y aprobación

![Workflow de reseñas](capturas/2-resenas.png)

Cada reseña nueva del Perfil de Empresa de Google la lee Gemini y propone una respuesta cálida, corta y con la
firma del negocio.
- **Sale sola** si es de 4 o 5 estrellas, la IA no marcó nada raro, no habla de plata, plazos ni garantía, no
  tiene links y es corta. Al dueño le llega el aviso con lo que se publicó.
- **Si no**, le llega por Telegram con la reseña, la respuesta propuesta, el motivo y dos botones: **Publicar** o
  **No publicar**.
- Si la IA falla, las buenas reciben una respuesta fija, que igual pasa por aprobación.
- Modo `auto` o `propone` en *Configuración*.

## 3. Recordatorio de turnos por WhatsApp

![Workflow de turnos](capturas/3-turnos.png)

- **Todos los días a las 10** lee los turnos de mañana en Google Calendar y le manda a cada cliente la plantilla
  aprobada de WhatsApp con su nombre, el día y la hora, con los botones «Confirmo» y «Reprogramar». Cada envío se
  anota en Google Sheets.
- Saca el teléfono de la descripción del evento (`Tel: 11 15 5555-0202`, `+54 9 11…`, `011…`) y lo pasa al
  formato de WhatsApp. Saltea los turnos ya confirmados y avisa los que no tienen teléfono.
- **Cuando el cliente contesta:** si confirma, el turno queda con ✅ en el calendario y se le agradece. Si no
  puede («no voy a poder ir», «reprogramar»), se le pregunta qué otro día le queda cómodo y el dueño recibe un
  aviso por Telegram. Si contesta otra cosa, se le avisa al dueño. Los avisos de «leído» se ignoran.

---

## Cómo usarlas

1. En n8n: *Workflows → Import from file* y elegir el `.json`.
2. Crear las credenciales que pide cada nodo (Telegram, Google, Gemini, WhatsApp).
3. Completar el nodo **Configuración** de cada workflow (chat de Telegram, ID de la planilla, nombre del negocio…).
4. Activarlo.

La carpeta [`demo-huggingface/`](demo-huggingface) tiene todo para levantar n8n gratis en un Space de Hugging Face
con las tres plantillas ya cargadas.

## Cómo está hecho

- El código de los nodos *Code* está en [`codigo/`](codigo), y [`scripts/build.py`](scripts/build.py) arma los
  workflows a partir de él. Así se puede revisar y probar como código común.
- [`tests/escenarios.py`](tests/escenarios.py) corre 14 casos **dentro del motor de n8n**: reemplaza los nodos que
  hablan con servicios externos por respuestas de ejemplo y deja correr el resto (Code, IF, Switch, expresiones)
  tal cual. Entre otros: remito con CUIT en el proveedor, foto repetida, chat no autorizado, reseña de 5 estrellas
  que promete garantía, IA caída, teléfono con 15, cliente que no puede ir y aviso de «leído».

```
python3 scripts/build.py
python3 tests/escenarios.py /ruta/al/comando/n8n
```

---

## English summary

Three automations based on the ones running in **Zonik** (the management system I built for my laptop repair shop in Buenos
Aires) rebuilt as **n8n** templates for any service business. The pattern in all three: the AI proposes, deterministic code
decides.

1. **Supplier invoice photo → Gemini vision → Google Sheets**, via Telegram, with field validation, ID-number
   redaction and duplicate detection.
2. **Google reviews auto-replies with human-in-the-loop**: 4–5★ safe replies post automatically; anything risky goes
   to Telegram with Approve / Reject buttons.
3. **WhatsApp appointment reminders** from Google Calendar with confirm / reschedule handling and owner alerts.

Code nodes live in `codigo/` and are tested by running 14 scenarios inside the n8n engine with external services
mocked (`tests/escenarios.py`).

Autor: Joaquín Chiesa
