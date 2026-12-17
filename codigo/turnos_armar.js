// Modo: una vez para todos los turnos de mañana. Arma un recordatorio por turno.
// El teléfono va en la descripción del evento («Tel: 11 5555-0202»); el nombre, en el título.
const cfg = $('Configuración').first().json;

function telefonoAR(t) {
  let d = String(t || '').replace(/\D/g, '');
  if (!d) return '';
  if (d.startsWith('00')) d = d.slice(2);
  if (d.startsWith('54')) d = d.slice(2);
  if (d.startsWith('9')) d = d.slice(1);
  if (d.startsWith('0')) d = d.slice(1);
  // Celulares viejos escritos con 15 después del código de área (11 15 5555-0202).
  const conQuince = d.match(/^(11|[2368]\d{1,3})15(\d{6,8})$/);
  if (conQuince && (conQuince[1] + conQuince[2]).length === 10) d = conQuince[1] + conQuince[2];
  return d.length === 10 ? '549' + d : '';
}

const salida = [];
for (const item of $input.all()) {
  const e = item.json;
  if (!e.id || e.status === 'cancelled') continue;
  const titulo = String(e.summary || '');
  if (/^✅|confirmad/i.test(titulo)) continue;            // ya confirmó
  const desc = String(e.description || '').replace(/<[^>]+>/g, ' ');
  const tel = telefonoAR(desc.match(/(?:tel[ée]fono|tel|cel|whatsapp)\s*[:.]?\s*([+\d][\d\s\-().]{7,})/i)?.[1]);
  if (!tel) { salida.push({ json: { evento_id: e.id, titulo, sin_telefono: true } }); continue; }
  const inicio = DateTime.fromISO(e.start?.dateTime || e.start?.date, { zone: cfg.zona_horaria });
  const nombre = titulo.replace(/^turno\s*[:\-–]?\s*/i, '').split(/[\-–(|·]/)[0].trim().split(' ')[0] || 'Hola';
  salida.push({ json: {
    evento_id: e.id,
    titulo,
    telefono: tel,
    nombre,
    dia: inicio.setLocale('es').toFormat('cccc d'),
    hora: e.start?.dateTime ? inicio.toFormat('HH:mm') : 'en el horario de atención',
    fecha_turno: inicio.toISODate(),
    sin_telefono: false,
  } });
}
return salida;
