// Modo: una vez por cada remito. La IA propone, el código decide:
// cada dato se valida y lo que no es válido queda vacío (nunca adivinado).
// CUIT, CUIL y DNI no se guardan nunca, aunque figuren en el papel.
const crudo = $json.content?.parts?.map(p => p.text || '').join('') ?? '';
const prep = $('Preparar archivo').item.json;
const hoy = $now.setZone('America/Argentina/Buenos_Aires').toISODate();

function leerJson(t) {
  t = String(t || '').trim().replace(/^```(?:json)?\s*|\s*```$/g, '');
  try { return JSON.parse(t); } catch (e) {}
  const m = t.match(/\{[\s\S]*\}/);
  if (m) { try { return JSON.parse(m[0]); } catch (e) {} }
  return null;
}

const CUIT = /\b\d{2}[-. ]?\d{7,8}[-. ]?\d\b|\b\d{1,2}\.?\d{3}\.?\d{3}\b/g;
function sinDatosPersonales(v, max) {
  if (v === null || v === undefined || v === '') return '';
  let t = String(v).replace(/\s+/g, ' ').trim();
  t = t.replace(CUIT, '').replace(/\b(cuit|cuil|dni)\b\s*:?/gi, '');
  t = t.replace(/\s{2,}/g, ' ').replace(/^[\s\-,:;]+|[\s\-,:;]+$/g, '');
  return t.slice(0, max);
}

const d = leerJson(crudo);
if (!d) {
  return { json: { es_remito: false, motivo: 'La IA no devolvió datos legibles', chat_id: prep.chat_id } };
}

const out = { es_remito: Boolean(d.es_remito) };
out.repuesto = sinDatosPersonales(d.repuesto, 200);
out.proveedor = sinDatosPersonales(d.proveedor, 120);
const numero = String(d.numero ?? '').replace(/\s+/g, ' ').trim().slice(0, 40);
out.numero = numero && !/^\d{2}[-. ]?\d{7,8}[-. ]?\d$/.test(numero) ? numero : '';

const f = String(d.fecha ?? '').slice(0, 10);
out.fecha = /^\d{4}-\d{2}-\d{2}$/.test(f) && f <= hoy && f >= '2000-01-01' && !isNaN(Date.parse(f)) ? f : '';

const monto = Math.round(Number(d.monto));
out.monto = Number.isFinite(monto) && monto > 0 && monto <= 50000000 ? monto : '';

const g = parseInt(d.garantia_meses, 10);
out.garantia_meses = Number.isInteger(g) && g >= 1 && g <= 60 ? g : '';

const CAMPOS = { repuesto: 'qué repuesto es', proveedor: 'el proveedor', fecha: 'la fecha', monto: 'el monto', garantia_meses: 'la garantía' };
const ilegibles = Array.isArray(d.ilegibles) ? d.ilegibles : [];
out.no_se_lee = Object.keys(CAMPOS).filter(c => ilegibles.includes(c) && out[c] === '').map(c => CAMPOS[c]);
out.falta = Object.keys(CAMPOS).filter(c => out[c] === '' && !ilegibles.includes(c)).map(c => CAMPOS[c]);

return { json: { ...out, chat_id: prep.chat_id, archivo: prep.file_unique_id, tipo: prep.tipo } };
