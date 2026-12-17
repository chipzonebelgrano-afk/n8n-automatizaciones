"""Prueba los tres workflows DENTRO de n8n, con las APIs de afuera simuladas.

Cada nodo que habla con un servicio (Telegram, Gemini, Google, WhatsApp) se
reemplaza por un nodo Code con el mismo nombre que devuelve una respuesta de
ejemplo; el disparador pasa a ser manual. Todo lo demás (Code, IF, Switch, Set
y las expresiones) corre tal cual, en el motor de n8n.

Uso (con n8n instalado y una carpeta de usuario de prueba):
    python3 tests/escenarios.py /ruta/a/start.sh
"""
import json
import os
import pathlib
import subprocess
import sys
import tempfile

RAIZ = pathlib.Path(__file__).resolve().parent.parent
EXTERNOS = ("telegram", "googleGemini", "googleSheets", "googleBusinessProfile", "googleCalendar",
            "whatsApp", "telegramTrigger", "googleBusinessProfileTrigger", "whatsAppTrigger", "scheduleTrigger")


def _mock(nodo, salida):
    """Nodo Code que devuelve `salida` (lista de items) o, si es un dict, ese item por cada entrada."""
    js = (f"const s = {json.dumps(salida, ensure_ascii=False)};\n"
          "return (Array.isArray(s) ? s : $input.all().map(() => s)).map(j => ({ json: j }));")
    return {**{k: nodo[k] for k in ("id", "name", "position")}, "type": "n8n-nodes-base.code", "typeVersion": 2,
            "parameters": {"jsCode": js}}


def preparar(archivo, disparador, mocks, salida_disparador, config=None):
    wf = json.loads((RAIZ / "workflows" / archivo).read_text(encoding="utf-8"))
    nodos = []
    for n in wf["nodes"]:
        tipo = n["type"].split(".")[-1]
        if n["name"] == disparador:
            nodos.append(_mock(n, salida_disparador))
        elif tipo in EXTERNOS:
            if n["name"] in mocks:
                nodos.append(_mock(n, mocks[n["name"]]))
            elif tipo.endswith("Trigger") or tipo == "scheduleTrigger":
                wf["connections"].pop(n["name"], None)  # el otro disparador no se usa en este escenario
                continue
            else:
                nodos.append(_mock(n, {"ok": True, "nodo": n["name"]}))
        else:
            if n["type"].endswith(".set") and config:
                for a in n["parameters"]["assignments"]["assignments"]:
                    a["value"] = config.get(a["name"], a["value"])
            nodos.append(n)
    manual = {"id": "manual", "name": "Probar", "type": "n8n-nodes-base.manualTrigger", "typeVersion": 1,
              "position": [-300, 0], "parameters": {}}
    wf["nodes"] = [manual] + nodos
    wf["connections"]["Probar"] = {"main": [[{"node": disparador, "type": "main", "index": 0}]]}
    wf["id"] = "prueba" + str(abs(hash(archivo + disparador + json.dumps(salida_disparador))))[:10]
    wf["name"] = "PRUEBA " + wf["name"]
    return wf


def correr(start, wf):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(wf, f, ensure_ascii=False)
    subprocess.run([start, "import:workflow", f"--input={f.name}"], check=True, capture_output=True)
    # Puerto propio para el que ejecuta, por si hay un n8n abierto al mismo tiempo.
    env = {**os.environ, "N8N_RUNNERS_BROKER_PORT": "5690"}
    r = subprocess.run([start, "execute", f"--id={wf['id']}", "--rawOutput"], capture_output=True, text=True, env=env)
    salida = r.stdout[r.stdout.find("{"):]
    datos = json.loads(salida)
    run = datos["data"]["resultData"]["runData"]
    error = datos["data"]["resultData"].get("error")
    return run, error


def items(run, nodo, salida=0):
    if nodo not in run:
        return None
    main = run[nodo][-1]["data"]["main"]
    return [i["json"] for i in (main[salida] if len(main) > salida and main[salida] else [])]


# ---------------------------------------------------------------- escenarios
CHAT = "111"
TG_FOTO = {"message": {"message_id": 7, "chat": {"id": 111}, "caption": "remito batería",
                       "photo": [{"file_id": "chica", "file_unique_id": "u1"}, {"file_id": "grande", "file_unique_id": "u2"}]}}
GEMINI_REMITO = {"content": {"parts": [{"text": "```json\n" + json.dumps({
    "es_remito": True, "repuesto": "Batería Lenovo L19C4PF1", "proveedor": "Repuestos Sur CUIT 30-71234567-9",
    "fecha": "2026-12-15", "monto": "48000.50", "garantia_meses": None, "numero": "0003-00012345",
    "ilegibles": ["garantia_meses"]}) + "\n```"}]}}


def remito(mocks, entrada):
    return preparar("1-remito-por-foto-ia-sheets.json", "Llega por Telegram", mocks, entrada,
                    config={"chat_autorizado": CHAT})


def casos():
    yield ("Remito: foto válida se guarda limpia",
           remito(
                    {"¿Ya estaba cargado?": {}, "Bajar el archivo": {"ok": True},
                     "Leer la foto con Gemini": GEMINI_REMITO, "Guardar en la planilla": {"ok": True}},
                    [TG_FOTO]),
           lambda run: _chk_remito(run))
    yield ("Remito: chat no autorizado no hace nada",
           remito({},
                    [{"message": {**TG_FOTO["message"], "chat": {"id": 999}}}]),
           lambda run: _todos([items(run, "¿Qué llegó?", 0) == [], items(run, "¿Qué llegó?", 1) == [],
                               "Bajar el archivo" not in run]))
    yield ("Remito: un texto pide la foto",
           remito({},
                    [{"message": {"message_id": 8, "chat": {"id": 111}, "text": "hola"}}]),
           lambda run: _todos(["Pedir la foto" in run, "Bajar el archivo" not in run]))
    yield ("Remito: la misma foto no se carga dos veces",
           remito(
                    {"¿Ya estaba cargado?": {"Archivo": "u2", "Proveedor": "Repuestos Sur"}}, [TG_FOTO]),
           lambda run: _todos(["Avisar: ya estaba" in run, "Bajar el archivo" not in run]))
    yield ("Remito: una foto que no es remito",
           remito(
                    {"¿Ya estaba cargado?": {}, "Leer la foto con Gemini":
                     {"content": {"parts": [{"text": '{"es_remito": false}'}]}}}, [TG_FOTO]),
           lambda run: _todos(["Avisar: no es remito" in run, "Guardar en la planilla" not in run]))

    def resena(estrellas, texto, ia, aprobada=None):
        palabra = {1: "ONE", 2: "TWO", 3: "THREE", 4: "FOUR", 5: "FIVE"}[estrellas]
        mocks = {"Proponer respuesta con Gemini": {"content": {"parts": [{"text": json.dumps(ia)}]}}}
        if aprobada is not None:
            mocks["Pedir aprobación"] = {"data": {"approved": aprobada}}
        return preparar("2-resenas-google-ia-aprobacion.json", "Reseña nueva en Google", mocks,
                        [{"name": "accounts/1/locations/2/reviews/abc", "starRating": palabra, "comment": texto,
                          "reviewer": {"displayName": "Laura Gómez"}}])

    yield ("Reseña 5★ normal sale sola",
           resena(5, "Excelente atención, me arreglaron la bisagra.",
                  {"respuesta": "¡Gracias, Laura! Qué bueno que la bisagra quedó como nueva. Equipo de Tu Taller",
                   "para_el_dueno": ""}),
           lambda run: _todos([items(run, "¿Sale sola?", 0) and "Publicar respuesta" in run, "Pedir aprobación" not in run]))
    yield ("Reseña 5★ que habla de garantía pide aprobación",
           resena(5, "Muy bien", {"respuesta": "¡Gracias, Laura! Tenés 6 meses de garantía. Equipo de Tu Taller", "para_el_dueno": ""}, True),
           lambda run: _todos(["Publicar respuesta" not in run, "Pedir aprobación" in run, "Publicar la aprobada" in run,
                               (items(run, "Decidir si sale sola") or [{}])[0].get("motivo") == "promete un plazo"
                               or (items(run, "Decidir si sale sola") or [{}])[0].get("motivo") == "habla de garantía"]))
    yield ("Reseña 2★ rechazada no se publica",
           resena(2, "Tardaron mucho", {"respuesta": "Perdón, Laura. Escribinos por privado así lo vemos. Equipo de Tu Taller",
                                        "para_el_dueno": "Se queja de la demora"}, False),
           lambda run: _todos(["Publicar la aprobada" not in run, "Avisar: quedó sin publicar" in run,
                               (items(run, "Decidir si sale sola") or [{}])[0].get("motivo") == "es de 2 estrellas"]))
    yield ("Reseña 5★ con la IA caída: respuesta fija con aprobación",
           resena(5, "Genial", {}, True),
           lambda run: _todos(["Pedir aprobación" in run, "Publicar respuesta" not in run,
                               "Laura" in (items(run, "Decidir si sale sola") or [{}])[0].get("respuesta", "")]))

    eventos = [
        {"id": "e1", "summary": "Turno: Sofía Ruiz - batería", "description": "Tel: 11 15 5555-0101",
         "start": {"dateTime": "2026-12-18T11:30:00-03:00"}},
        {"id": "e2", "summary": "Diego Romero", "description": "<b>WhatsApp</b>: +54 9 11 5555-0202",
         "start": {"dateTime": "2026-12-18T15:00:00-03:00"}},
        {"id": "e3", "summary": "Retiro sin teléfono", "description": "", "start": {"date": "2026-12-18"}},
        {"id": "e4", "summary": "✅ Paula ya confirmó", "description": "Tel 1155550202", "start": {"dateTime": "2026-12-18T10:00:00-03:00"}},
    ]
    yield ("Turnos: recordatorios de mañana",
           preparar("3-recordatorio-turnos-whatsapp.json", "Todos los días a las 10",
                    {"Turnos de mañana": eventos, "Mandar recordatorio": {"messages": [{"id": "wamid.1"}]}}, [{}]),
           lambda run: _chk_turnos(run))
    filas = [{"Enviado": "2026-12-10 10:00", "Teléfono": "5491155550101", "Evento": "viejo", "Turno": "Viejo"},
             {"Enviado": "2026-12-17 10:00", "Teléfono": "5491155550101", "Evento": "e1", "Turno": "Turno: Sofía Ruiz - batería"}]

    def wa(texto, boton=False):
        m = {"from": "5491155550101", "type": "button" if boton else "text"}
        m.update({"button": {"text": texto}} if boton else {"text": {"body": texto}})
        return preparar("3-recordatorio-turnos-whatsapp.json", "Contesta por WhatsApp",
                        {"Buscar su recordatorio": filas}, [{"contacts": [{"profile": {"name": "Sofía"}}], "messages": [m]}])

    yield ("Turnos: toca «Confirmo»", wa("Confirmo", boton=True),
           lambda run: _todos([(items(run, "¿Qué contestó?", 0) or [{}])[0].get("evento_id") == "e1",
                               "Agradecer" in run, "Contestar al que quiere cambiar" not in run]))
    yield ("Turnos: «no voy a poder ir»", wa("Uh no voy a poder ir mañana"),
           lambda run: _todos(["Contestar al que quiere cambiar" in run, "Avisar: quiere cambiar" in run, "Marcar confirmado" not in run]))
    yield ("Turnos: pregunta otra cosa", wa("¿Tengo que llevar el cargador?"),
           lambda run: _todos(["Avisar: contestó otra cosa" in run, "Agradecer" not in run]))
    yield ("Turnos: aviso de «leído» se ignora",
           preparar("3-recordatorio-turnos-whatsapp.json", "Contesta por WhatsApp", {},
                    [{"statuses": [{"status": "read"}]}]),
           lambda run: _todos(["Buscar su recordatorio" not in run]))


def _todos(cond):
    return all(bool(c) for c in cond)


def _chk_remito(run):
    v = items(run, "Validar lectura")[0]
    fila = items(run, "Armar fila")[0]
    msj = items(run, "Armar respuesta")[0]["texto"]
    return _todos([
        v["proveedor"] == "Repuestos Sur", "30-71234567" not in json.dumps(fila),
        v["monto"] == 48001, v["fecha"] == "2026-12-15", v["garantia_meses"] == "",
        v["no_se_lee"] == ["la garantía"], fila["Archivo"] == "u2",
        items(run, "Preparar archivo")[0]["file_id"] == "grande",
        "$48.001" in msj and "No se lee: la garantía" in msj, "Contar qué guardó" in run])


def _chk_turnos(run):
    a = items(run, "Armar recordatorios")
    por_id = {x["evento_id"]: x for x in a}
    return _todos([
        "e4" not in por_id,
        por_id["e1"]["telefono"] == "5491155550101", por_id["e1"]["nombre"] == "Sofía", por_id["e1"]["hora"] == "11:30",
        por_id["e1"]["dia"] == "viernes 18",
        por_id["e2"]["telefono"] == "5491155550202",
        por_id["e3"]["sin_telefono"] is True,
        len(items(run, "Anotar envío") or []) == 2, "Avisar: falta el teléfono" in run])


if __name__ == "__main__":
    start = sys.argv[1]
    fallas = 0
    for nombre, wf, chequeo in casos():
        try:
            run, error = correr(start, wf)
            ok = error is None and chequeo(run)
        except Exception as e:  # noqa: BLE001
            ok, error, run = False, repr(e), {}
        fallas += not ok
        print(("✓ " if ok else "✗ ") + nombre + ("" if ok else f"  error={error}  nodos={list(run)}"))
    print(f"\n{'Todo bien' if not fallas else str(fallas) + ' fallaron'}")
    sys.exit(1 if fallas else 0)
