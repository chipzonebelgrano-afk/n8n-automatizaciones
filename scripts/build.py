"""Arma los tres workflows de n8n (workflows/*.json) con el código de codigo/*.js.

El código de los nodos Code vive en codigo/ para poder probarlo con tests;
este script lo mete adentro de cada workflow. Correr después de cambiar algo:

    python3 scripts/build.py
"""
import json
import pathlib
import uuid

RAIZ = pathlib.Path(__file__).resolve().parent.parent
CODIGO = RAIZ / "codigo"
SALIDA = RAIZ / "workflows"
DEMO = None  # el Space baja las plantillas de workflows/ (ver demo-huggingface/Dockerfile)
MODELO = "models/gemini-3.5-flash"


def _id(semilla):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, semilla))


class WF:
    def __init__(self, nombre, clave):
        self.nombre, self.clave = nombre, clave
        self.nodes, self.conn = [], {}

    def node(self, name, type_, version, params, pos, **extra):
        n = {"parameters": params, "id": _id(f"{self.clave}/{name}"), "name": name,
             "type": type_, "typeVersion": version, "position": list(pos)}
        n.update(extra)
        self.nodes.append(n)
        return name

    def code(self, name, archivo, pos, cada_item=True):
        params = {"jsCode": (CODIGO / archivo).read_text(encoding="utf-8")}
        if cada_item:
            params = {"mode": "runOnceForEachItem", **params}
        return self.node(name, "n8n-nodes-base.code", 2, params, pos)

    def sticky(self, texto, pos, ancho=380, alto=300, color=None):
        p = {"content": texto, "width": ancho, "height": alto}
        if color:
            p["color"] = color
        return self.node(f"Nota {len(self.nodes)}", "n8n-nodes-base.stickyNote", 1, p, pos)

    def link(self, a, b, salida=0, entrada=0):
        outs = self.conn.setdefault(a, {"main": []})["main"]
        while len(outs) <= salida:
            outs.append([])
        outs[salida].append({"node": b, "type": "main", "index": entrada})

    def guardar(self, archivo, etiquetas):
        wf = {"name": self.nombre, "nodes": self.nodes, "connections": self.conn,
              "settings": {"executionOrder": "v1", "timezone": "America/Argentina/Buenos_Aires"},
              "pinData": {}, "active": False, "id": _id(self.clave)[:16].replace("-", ""),
              "tags": [{"name": t} for t in etiquetas]}
        texto = json.dumps(wf, ensure_ascii=False, indent=2) + "\n"
        for carpeta in (SALIDA,):
            carpeta.mkdir(exist_ok=True)
            (carpeta / archivo).write_text(texto, encoding="utf-8")


def campos(*pares):
    return {"assignments": {"assignments": [
        {"id": _id(n), "name": n, "value": v, "type": "number" if isinstance(v, (int, float)) else "string"}
        for n, v in pares]}, "includeOtherFields": True, "options": {}}


def cond(izq, operacion, der="", tipo="string"):
    op = {"type": tipo, "operation": operacion}
    if operacion in ("exists", "notExists", "empty", "notEmpty", "true", "false"):
        op["singleValue"] = True
    return {"id": _id(izq + operacion + str(der)), "leftValue": izq, "rightValue": der, "operator": op}


def si(*conds):
    return {"conditions": {"options": {"caseSensitive": True, "leftValue": "", "typeValidation": "loose", "version": 2},
                           "conditions": list(conds), "combinator": "and"}, "looseTypeValidation": True, "options": {}}


def switch(campo, salidas):
    reglas = []
    for valor, etiqueta in salidas:
        reglas.append({"conditions": {"options": {"caseSensitive": True, "leftValue": "", "typeValidation": "strict", "version": 2},
                                      "conditions": [cond(campo, "equals", valor)], "combinator": "and"},
                       "renameOutput": True, "outputKey": etiqueta})
    return {"rules": {"values": reglas}, "options": {}}


def tg_texto(chat, texto):
    return {"chatId": chat, "text": texto, "additionalFields": {"appendAttribution": False}}


def hoja(doc, pestana):
    return {"documentId": {"__rl": True, "value": doc, "mode": "id"},
            "sheetName": {"__rl": True, "value": pestana, "mode": "name"}}


def gemini_texto(prompt, sistema):
    return {"modelId": {"__rl": True, "value": MODELO, "mode": "id"},
            "messages": {"values": [{"content": prompt}]}, "jsonOutput": True,
            "options": {"systemMessage": sistema, "temperature": 0.3}}


# --------------------------------------------------------------------------
# 1. Remito por foto → IA → planilla
# --------------------------------------------------------------------------
PROMPT_REMITO = (
    "Es la foto o el PDF de un remito o factura de un proveedor de repuestos de un taller. "
    "Devolvé SOLO un JSON con: es_remito (true/false), repuesto (qué se compró), proveedor (nombre del "
    "comercio), fecha (AAAA-MM-DD), monto (total en pesos, solo el número), garantia_meses (número o null), "
    "numero (número de remito o factura), ilegibles (lista con los campos que figuran pero no se leen). "
    "Lo que no figura va null: no adivines. Nunca copies CUIT, CUIL, DNI ni domicilios."
)


def remitos():
    w = WF("Remito por foto → IA → Google Sheets", "remitos")
    w.sticky("## Remito por foto → IA → planilla\n\nMandás la foto (o el PDF) del remito de un proveedor por "
             "Telegram. Gemini lee repuesto, proveedor, fecha, monto y garantía; el código valida cada dato "
             "(lo dudoso queda vacío, nunca inventado), saca CUIT y DNI, evita cargar dos veces la misma foto y "
             "lo guarda en Google Sheets. Te contesta qué guardó y qué falta.\n\n"
             "**Para usarlo:** credenciales de Telegram, Google Gemini y Google Sheets; en *Configuración* tu "
             "chat de Telegram y el ID de la planilla. La planilla tiene una pestaña *Remitos* con las columnas "
             "Cargado, Fecha del remito, Proveedor, Repuesto, Monto, Garantía (meses), Número, No se lee, Archivo.",
             (-560, -200), ancho=460, alto=420)
    tr = w.node("Llega por Telegram", "n8n-nodes-base.telegramTrigger", 1.2,
                {"updates": ["message"], "additionalFields": {}}, (0, 0), webhookId=_id("remitos/tg"))
    cf = w.node("Configuración", "n8n-nodes-base.set", 3.4,
                campos(("chat_autorizado", "TU_CHAT_ID_DE_TELEGRAM"), ("planilla_id", "ID_DE_TU_GOOGLE_SHEET")),
                (220, 0))
    pr = w.code("Preparar archivo", "remito_preparar.js", (440, 0))
    sw = w.node("¿Qué llegó?", "n8n-nodes-base.switch", 3.2,
                switch("={{ $json.accion }}", [("leer", "Foto o PDF"), ("pedir_foto", "Otra cosa")]), (660, 0))
    rep = w.node("¿Ya estaba cargado?", "n8n-nodes-base.googleSheets", 4.7,
                 {"operation": "read", **hoja("={{ $('Configuración').item.json.planilla_id }}", "Remitos"),
                  "filtersUI": {"values": [{"lookupColumn": "Archivo", "lookupValue": "={{ $json.file_unique_id }}"}]},
                  "options": {}}, (900, -100), alwaysOutputData=True)
    esrep = w.node("¿Repetido?", "n8n-nodes-base.if", 2.2,
                   si(cond("={{ $json.Archivo }}", "notEmpty")), (1120, -100))
    ya = w.node("Avisar: ya estaba", "n8n-nodes-base.telegram", 1.2,
                tg_texto("={{ $('Preparar archivo').item.json.chat_id }}",
                         "Ese remito ya estaba cargado en la planilla 👍"), (1340, -240))
    baja = w.node("Bajar el archivo", "n8n-nodes-base.telegram", 1.2,
                  {"resource": "file", "fileId": "={{ $('Preparar archivo').item.json.file_id }}",
                   "additionalFields": {}}, (1340, -40))
    espdf = w.node("¿Es PDF?", "n8n-nodes-base.if", 2.2,
                   si(cond("={{ $('Preparar archivo').item.json.tipo }}", "equals", "pdf")), (1560, -40))
    g_img = w.node("Leer la foto con Gemini", "@n8n/n8n-nodes-langchain.googleGemini", 1.2,
                   {"resource": "image", "operation": "analyze", "modelId": {"__rl": True, "value": MODELO, "mode": "id"},
                    "text": PROMPT_REMITO, "inputType": "binary", "binaryPropertyName": "data",
                    "options": {"maxOutputTokens": 800}}, (1780, 40))
    g_pdf = w.node("Leer el PDF con Gemini", "@n8n/n8n-nodes-langchain.googleGemini", 1.2,
                   {"resource": "document", "operation": "analyze", "modelId": {"__rl": True, "value": MODELO, "mode": "id"},
                    "text": PROMPT_REMITO, "inputType": "binary", "binaryPropertyName": "data",
                    "options": {"maxOutputTokens": 800}}, (1780, -140))
    va = w.code("Validar lectura", "remito_validar.js", (2000, -40))
    esr = w.node("¿Es un remito?", "n8n-nodes-base.if", 2.2, si(cond("={{ $json.es_remito }}", "true", tipo="boolean")),
                 (2220, -40))
    fila = w.code("Armar fila", "remito_fila.js", (2440, -140))
    gu = w.node("Guardar en la planilla", "n8n-nodes-base.googleSheets", 4.7,
                {"operation": "append", **hoja("={{ $('Configuración').item.json.planilla_id }}", "Remitos"),
                 "columns": {"mappingMode": "autoMapInputData", "value": {}, "matchingColumns": [], "schema": []},
                 "options": {}}, (2660, -140))
    msj = w.code("Armar respuesta", "remito_mensaje.js", (2880, -140))
    ok = w.node("Contar qué guardó", "n8n-nodes-base.telegram", 1.2,
                tg_texto("={{ $json.chat_id }}", "={{ $json.texto }}"), (3100, -140))
    no = w.node("Avisar: no es remito", "n8n-nodes-base.telegram", 1.2,
                tg_texto("={{ $json.chat_id }}",
                         "No me pareció un remito o factura. Mandame la foto del remito completo, derecho y con luz."),
                (2440, 60))
    otra = w.node("Pedir la foto", "n8n-nodes-base.telegram", 1.2,
                  tg_texto("={{ $json.chat_id }}", "Mandame la foto o el PDF del remito y lo cargo en la planilla 📄"),
                  (900, 140))
    for a, b in [(tr, cf), (cf, pr), (pr, sw), (rep, esrep), (baja, espdf), (g_img, va), (g_pdf, va),
                 (va, esr), (fila, gu), (gu, msj), (msj, ok)]:
        w.link(a, b)
    w.link(sw, rep, 0)
    w.link(sw, otra, 1)
    w.link(esrep, ya, 0)
    w.link(esrep, baja, 1)
    w.link(espdf, g_pdf, 0)
    w.link(espdf, g_img, 1)
    w.link(esr, fila, 0)
    w.link(esr, no, 1)
    w.guardar("1-remito-por-foto-ia-sheets.json", ["IA", "Telegram", "Google Sheets", "Gemini"])


# --------------------------------------------------------------------------
# 2. Reseñas de Google con IA y aprobación del dueño
# --------------------------------------------------------------------------
SISTEMA_RESENAS = (
    "Sos quien contesta las reseñas de Google de {{ $('Configuración').item.json.negocio }}, un servicio técnico. "
    "Tono cálido y cercano, en español rioplatense, sin sonar a robot. Máximo 45 palabras. "
    "Agradecé por el nombre si lo hay y mencioná algo concreto de lo que contó. "
    "Nunca prometas devoluciones, descuentos, plazos ni garantías, y no des precios. "
    "Si la reseña es negativa: pedí disculpas sin discutir e invitá a escribir por privado para resolverlo. "
    "Terminá con la firma: {{ $('Configuración').item.json.firma }}. "
    "Si hay algo que el dueño tiene que mirar (una queja concreta, un reclamo, algo raro), explicalo en "
    "para_el_dueno; si no, dejalo vacío. Devolvé solo JSON: {\"respuesta\": \"...\", \"para_el_dueno\": \"...\"}."
)


def resenas():
    w = WF("Reseñas de Google con IA y aprobación por Telegram", "resenas")
    w.sticky("## Reseñas de Google con IA y aprobación\n\nCada reseña nueva del Perfil de Empresa la lee Gemini y "
             "propone una respuesta cálida. El código decide: las de 4 y 5 estrellas sin nada raro se publican "
             "solas y te avisa qué puso; las de 1 a 3, las que hablan de plata, plazos o garantía, o las que la IA "
             "marcó, te llegan por Telegram con botones **Publicar / No publicar**.\n\n"
             "**Para usarlo:** credenciales de Google Business Profile, Gemini y Telegram; elegí cuenta y local en "
             "el disparador y en los dos nodos *Publicar*; en *Configuración*, el nombre del negocio, la firma, tu "
             "chat y el modo (`auto` o `propone`).",
             (-560, -200), ancho=460, alto=400)
    tr = w.node("Reseña nueva en Google", "n8n-nodes-base.googleBusinessProfileTrigger", 1,
                {"pollTimes": {"item": [{"mode": "everyX", "value": 15, "unit": "minutes"}]}, "event": "reviewAdded",
                 "account": {"__rl": True, "value": "", "mode": "list"},
                 "location": {"__rl": True, "value": "", "mode": "list"}}, (0, 0))
    cf = w.node("Configuración", "n8n-nodes-base.set", 3.4,
                campos(("negocio", "Tu Taller"), ("firma", "Equipo de Tu Taller"),
                       ("chat_dueno", "TU_CHAT_ID_DE_TELEGRAM"), ("modo", "auto")), (220, 0))
    pr = w.code("Preparar reseña", "resena_preparar.js", (440, 0))
    ia = w.node("Proponer respuesta con Gemini", "@n8n/n8n-nodes-langchain.googleGemini", 1.2,
                gemini_texto("=Reseña de {{ $json.autor || 'un cliente anónimo' }}, {{ $json.estrellas }} estrellas:\n"
                             "«{{ $json.texto || '(solo puso las estrellas)' }}»", "=" + SISTEMA_RESENAS),
                (660, 0), retryOnFail=True, maxTries=3, waitBetweenTries=3000, onError="continueRegularOutput")
    de = w.code("Decidir si sale sola", "resena_decidir.js", (880, 0))
    sola = w.node("¿Sale sola?", "n8n-nodes-base.if", 2.2, si(cond("={{ $json.sale_sola }}", "true", tipo="boolean")),
                  (1100, 0))
    pub = w.node("Publicar respuesta", "n8n-nodes-base.googleBusinessProfile", 1,
                 {"resource": "review", "operation": "reply",
                  "account": {"__rl": True, "value": "", "mode": "list"},
                  "location": {"__rl": True, "value": "", "mode": "list"},
                  "review": {"__rl": True, "value": "={{ $json.review_name }}", "mode": "name"},
                  "reply": "={{ $json.respuesta }}"}, (1340, -120))
    av = w.node("Avisar qué publicó", "n8n-nodes-base.telegram", 1.2,
                tg_texto("={{ $('Decidir si sale sola').item.json.chat_dueno }}",
                         "=🗣️ Reseña nueva de {{ $('Decidir si sale sola').item.json.autor || 'alguien (anónimo)' }}: "
                         "{{ '⭐'.repeat($('Decidir si sale sola').item.json.estrellas) }}\n"
                         "«{{ $('Decidir si sale sola').item.json.texto || '(solo puso las estrellas)' }}»\n\n"
                         "🤖 Le contesté solo:\n{{ $('Decidir si sale sola').item.json.respuesta }}"), (1560, -120))
    pide = w.node("Pedir aprobación", "n8n-nodes-base.telegram", 1.2,
                  {"operation": "sendAndWait", "chatId": "={{ $json.chat_dueno }}",
                   "message": "=🗣️ Reseña de {{ $json.autor || 'alguien (anónimo)' }}: {{ '⭐'.repeat($json.estrellas) }}\n"
                              "«{{ $json.texto || '(solo puso las estrellas)' }}»\n\n"
                              "✍️ Respuesta propuesta:\n{{ $json.respuesta || '(la IA no pudo armarla)' }}\n\n"
                              "🤖 No la publico sola: {{ $json.motivo }}.",
                   "responseType": "approval",
                   "approvalOptions": {"values": {"approvalType": "double", "approveLabel": "Publicar",
                                                  "disapproveLabel": "No publicar"}},
                   "options": {"limitWaitTime": {"values": {"limitType": "afterTimeInterval", "resumeAmount": 3,
                                                            "resumeUnit": "days"}}}},
                  (1340, 120), webhookId=_id("resenas/aprobar"))
    apr = w.node("¿La aprobó?", "n8n-nodes-base.if", 2.2,
                 si(cond("={{ $json.data.approved }}", "true", tipo="boolean"),
                    cond("={{ $('Decidir si sale sola').item.json.respuesta }}", "notEmpty")), (1560, 120))
    pub2 = w.node("Publicar la aprobada", "n8n-nodes-base.googleBusinessProfile", 1,
                  {"resource": "review", "operation": "reply",
                   "account": {"__rl": True, "value": "", "mode": "list"},
                   "location": {"__rl": True, "value": "", "mode": "list"},
                   "review": {"__rl": True, "value": "={{ $('Decidir si sale sola').item.json.review_name }}",
                              "mode": "name"},
                   "reply": "={{ $('Decidir si sale sola').item.json.respuesta }}"}, (1780, 40))
    lis = w.node("Confirmar publicada", "n8n-nodes-base.telegram", 1.2,
                 tg_texto("={{ $('Decidir si sale sola').item.json.chat_dueno }}", "✅ Publicada en Google."), (2000, 40))
    nop = w.node("Avisar: quedó sin publicar", "n8n-nodes-base.telegram", 1.2,
                 tg_texto("={{ $('Decidir si sale sola').item.json.chat_dueno }}",
                          "Listo, no la publiqué. Si querés contestarla con otras palabras, hacelo desde tu Perfil de Google."),
                 (1780, 220))
    for a, b in [(tr, cf), (cf, pr), (pr, ia), (ia, de), (de, sola), (pub, av), (pide, apr), (pub2, lis)]:
        w.link(a, b)
    w.link(sola, pub, 0)
    w.link(sola, pide, 1)
    w.link(apr, pub2, 0)
    w.link(apr, nop, 1)
    w.guardar("2-resenas-google-ia-aprobacion.json", ["IA", "Google Business Profile", "Telegram", "Gemini"])


# --------------------------------------------------------------------------
# 3. Recordatorio de turnos por WhatsApp
# --------------------------------------------------------------------------
def turnos():
    w = WF("Recordatorio de turnos por WhatsApp con confirmación", "turnos")
    w.sticky("## Recordatorio de turnos por WhatsApp\n\n**Arriba:** todos los días a las 10, lee los turnos de mañana "
             "en Google Calendar y le manda a cada cliente la plantilla aprobada de WhatsApp con su nombre, el día y "
             "la hora. Anota cada envío en Google Sheets.\n\n**Abajo:** cuando el cliente contesta, entiende si "
             "confirma o quiere cambiar. Si confirma, marca el turno con ✅ en el calendario y le agradece; si quiere "
             "cambiar, le contesta y te avisa por Telegram.\n\n**Para usarlo:** WhatsApp Cloud API (Meta) con una "
             "plantilla `recordatorio_turno` aprobada con 3 variables (nombre, día, hora) y botones «Confirmo» / "
             "«Reprogramar»; Google Calendar, Sheets (pestaña *Recordatorios*) y Telegram. En la descripción del "
             "evento va «Tel: 11 5555-0202».",
             (-600, -260), ancho=480, alto=460)
    tr = w.node("Todos los días a las 10", "n8n-nodes-base.scheduleTrigger", 1.2,
                {"rule": {"interval": [{"triggerAtHour": 10}]}}, (0, 0))
    cf = w.node("Configuración", "n8n-nodes-base.set", 3.4,
                campos(("planilla_id", "ID_DE_TU_GOOGLE_SHEET"), ("plantilla", "recordatorio_turno|es_AR"),
                       ("chat_dueno", "TU_CHAT_ID_DE_TELEGRAM"), ("zona_horaria", "America/Argentina/Buenos_Aires")),
                (220, 0))
    cal = w.node("Turnos de mañana", "n8n-nodes-base.googleCalendar", 1.3,
                 {"operation": "getAll", "calendar": {"__rl": True, "value": "", "mode": "list"}, "returnAll": True,
                  "timeMin": "={{ $now.setZone($json.zona_horaria).plus({ days: 1 }).startOf('day') }}",
                  "timeMax": "={{ $now.setZone($json.zona_horaria).plus({ days: 1 }).endOf('day') }}",
                  "options": {"singleEvents": True, "orderBy": "startTime"}}, (440, 0))
    ar = w.code("Armar recordatorios", "turnos_armar.js", (660, 0), cada_item=False)
    tt = w.node("¿Tiene teléfono?", "n8n-nodes-base.if", 2.2,
                si(cond("={{ $json.sin_telefono }}", "false", tipo="boolean")), (880, 0))
    wa = w.node("Mandar recordatorio", "n8n-nodes-base.whatsApp", 1.1,
                {"operation": "sendTemplate", "phoneNumberId": "TU_PHONE_NUMBER_ID",
                 "recipientPhoneNumber": "={{ $json.telefono }}",
                 "template": "={{ $('Configuración').first().json.plantilla }}",
                 "components": {"component": [{"type": "body", "bodyParameters": {"parameter": [
                     {"type": "text", "text": "={{ $json.nombre }}"},
                     {"type": "text", "text": "={{ $json.dia }}"},
                     {"type": "text", "text": "={{ $json.hora }}"}]}}]}},
                (1100, -80), onError="continueErrorOutput")
    log = w.node("Anotar envío", "n8n-nodes-base.googleSheets", 4.7,
                 {"operation": "append", **hoja("={{ $('Configuración').first().json.planilla_id }}", "Recordatorios"),
                  "columns": {"mappingMode": "defineBelow", "value": {
                      "Enviado": "={{ $now.setZone('America/Argentina/Buenos_Aires').toFormat('yyyy-MM-dd HH:mm') }}",
                      "Teléfono": "={{ $('Armar recordatorios').item.json.telefono }}",
                      "Evento": "={{ $('Armar recordatorios').item.json.evento_id }}",
                      "Turno": "={{ $('Armar recordatorios').item.json.titulo }}",
                      "Fecha del turno": "={{ $('Armar recordatorios').item.json.fecha_turno }}",
                      "Estado": "Enviado"},
                      "matchingColumns": [], "schema": [
                          {"id": c, "displayName": c, "required": False, "defaultMatch": False, "display": True,
                           "type": "string", "canBeUsedToMatch": True}
                          for c in ("Enviado", "Teléfono", "Evento", "Turno", "Fecha del turno", "Estado")]},
                  "options": {}}, (1320, -80))
    falla = w.node("Avisar: no salió", "n8n-nodes-base.telegram", 1.2,
                   tg_texto("={{ $('Configuración').first().json.chat_dueno }}",
                            "=⚠️ No le pude mandar el recordatorio a «{{ $('Armar recordatorios').item.json.titulo }}» "
                            "({{ $('Armar recordatorios').item.json.telefono }}). Escribile a mano."), (1320, 80))
    sin = w.node("Avisar: falta el teléfono", "n8n-nodes-base.telegram", 1.2,
                 tg_texto("={{ $('Configuración').first().json.chat_dueno }}",
                          "=📅 El turno «{{ $json.titulo }}» de mañana no tiene teléfono en la descripción: "
                          "no le mandé recordatorio."), (1100, 160))
    for a, b in [(tr, cf), (cf, cal), (cal, ar), (ar, tt), (wa, log)]:
        w.link(a, b)
    w.link(tt, wa, 0)
    w.link(tt, sin, 1)
    w.link(wa, falla, 1)

    # --- Parte 2: la respuesta del cliente ---
    y = 520
    w.sticky("### Cuando el cliente contesta", (-600, y - 60), ancho=480, alto=120, color=5)
    wt = w.node("Contesta por WhatsApp", "n8n-nodes-base.whatsAppTrigger", 1,
                {"updates": ["messages"], "options": {}}, (0, y), webhookId=_id("turnos/wa"))
    cf2 = w.node("Configuración de respuestas", "n8n-nodes-base.set", 3.4,
                 campos(("planilla_id", "ID_DE_TU_GOOGLE_SHEET"), ("chat_dueno", "TU_CHAT_ID_DE_TELEGRAM")),
                 (220, y))
    le = w.code("Leer respuesta", "turnos_respuesta.js", (440, y))
    imp = w.node("¿Es una respuesta?", "n8n-nodes-base.if", 2.2,
                 si(cond("={{ $json.tipo }}", "notEquals", "ignorar")), (660, y))
    bus = w.node("Buscar su recordatorio", "n8n-nodes-base.googleSheets", 4.7,
                 {"operation": "read", **hoja("={{ $('Configuración de respuestas').item.json.planilla_id }}", "Recordatorios"),
                  "filtersUI": {"values": [{"lookupColumn": "Teléfono", "lookupValue": "={{ $json.telefono }}"}]},
                  "options": {}}, (880, y), alwaysOutputData=True)
    ul = w.code("Quedarse con el último", "turnos_ultimo.js", (1100, y), cada_item=False)
    sw = w.node("¿Qué contestó?", "n8n-nodes-base.switch", 3.2,
                switch("={{ $json.tipo }}", [("confirma", "Confirma"), ("reprograma", "Quiere cambiar")])
                | {"options": {"fallbackOutput": "extra", "renameFallbackOutput": "Otra cosa"}}, (1320, y))
    marca = w.node("Marcar confirmado", "n8n-nodes-base.googleCalendar", 1.3,
                   {"operation": "update", "calendar": {"__rl": True, "value": "", "mode": "list"},
                    "eventId": "={{ $json.evento_id }}",
                    "updateFields": {"summary": "=✅ {{ $json.titulo }}"}}, (1560, y - 140),
                   onError="continueRegularOutput")
    gra = w.node("Agradecer", "n8n-nodes-base.whatsApp", 1.1,
                 {"operation": "send", "phoneNumberId": "TU_PHONE_NUMBER_ID",
                  "recipientPhoneNumber": "={{ $('Quedarse con el último').item.json.telefono }}",
                  "textBody": "¡Genial, gracias por confirmar! Te esperamos 🙌", "additionalFields": {}},
                 (1780, y - 140))
    cam = w.node("Contestar al que quiere cambiar", "n8n-nodes-base.whatsApp", 1.1,
                 {"operation": "send", "phoneNumberId": "TU_PHONE_NUMBER_ID",
                  "recipientPhoneNumber": "={{ $json.telefono }}",
                  "textBody": "No hay problema. ¿Qué otro día te queda cómodo? Así te lo reservo.",
                  "additionalFields": {}}, (1560, y))
    avc = w.node("Avisar: quiere cambiar", "n8n-nodes-base.telegram", 1.2,
                 tg_texto("={{ $('Configuración de respuestas').first().json.chat_dueno }}",
                          "=🔁 {{ $('Quedarse con el último').item.json.nombre || $('Quedarse con el último').item.json.telefono }} "
                          "quiere cambiar el turno «{{ $('Quedarse con el último').item.json.titulo || 'sin turno anotado' }}». "
                          "Dijo: «{{ $('Quedarse con el último').item.json.texto }}»"), (1780, y))
    avo = w.node("Avisar: contestó otra cosa", "n8n-nodes-base.telegram", 1.2,
                 tg_texto("={{ $('Configuración de respuestas').first().json.chat_dueno }}",
                          "=💬 {{ $json.nombre || $json.telefono }} contestó al recordatorio: «{{ $json.texto }}». "
                          "Fijate si hace falta responderle."), (1560, y + 160))
    for a, b in [(wt, cf2), (cf2, le), (bus, ul), (ul, sw), (marca, gra), (cam, avc)]:
        w.link(a, b)
    w.link(le, imp)
    w.link(imp, bus, 0)
    w.link(sw, marca, 0)
    w.link(sw, cam, 1)
    w.link(sw, avo, 2)
    w.guardar("3-recordatorio-turnos-whatsapp.json", ["WhatsApp", "Google Calendar", "Google Sheets", "Telegram"])


if __name__ == "__main__":
    SALIDA.mkdir(exist_ok=True)
    remitos()
    resenas()
    turnos()
    print("Listo:", ", ".join(sorted(p.name for p in SALIDA.glob("*.json"))))
