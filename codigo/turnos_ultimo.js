// Modo: una vez para todos. De los recordatorios enviados a ese número, se queda con el último.
const r = $('Leer respuesta').first().json;
const filas = $input.all().map(i => i.json).filter(f => String(f['Teléfono']) === String(r.telefono));
filas.sort((a, b) => String(b['Enviado']).localeCompare(String(a['Enviado'])));
const f = filas[0];
return [{ json: { ...r, evento_id: f?.['Evento'] || '', titulo: f?.['Turno'] || '', fecha_turno: f?.['Fecha del turno'] || '', hay_turno: Boolean(f) } }];
