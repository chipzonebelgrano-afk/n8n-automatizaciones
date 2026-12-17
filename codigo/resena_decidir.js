// Modo: una vez por cada reseña. La IA propone la respuesta; el código decide si sale sola.
// Sale sola solo si: 4 o 5 estrellas, la IA no marcó nada para el dueño, no promete,
// no habla de plata ni de plazos, y es corta. Todo lo demás espera la aprobación del dueño.
const cfg = $('Configuración').item.json;
const r = $('Preparar reseña').item.json;
const crudo = $json.content?.parts?.map(p => p.text || '').join('') ?? '';
const MAX_PALABRAS = 60;

function leerJson(t) {
  t = String(t || '').trim().replace(/^```(?:json)?\s*|\s*```$/g, '');
  try { return JSON.parse(t); } catch (e) {}
  const m = t.match(/\{[\s\S]*\}/);
  if (m) { try { return JSON.parse(m[0]); } catch (e) {} }
  return null;
}

// Lo que una respuesta pública no puede decir sin que lo vea el dueño.
const RIESGOS = [
  [/\$\s?\d|\d+\s?(pesos|usd|d[oó]lares)/i, 'habla de plata'],
  [/\b(devolu|reembols|reintegr|te devolvemos|sin cargo|gratis|descuento|bonific)/i, 'promete algo'],
  [/\b(\d+\s?(d[ií]as|horas|semanas)|ma[nñ]ana mismo|en el d[ií]a)\b/i, 'promete un plazo'],
  [/\b(garant[ií]a)\b/i, 'habla de garantía'],
  [/https?:\/\/|www\.|@\w/i, 'tiene un link o una cuenta'],
  [/\b\d{6,}\b/, 'tiene un número largo'],
];

const a = leerJson(crudo) || {};
let respuesta = String(a.respuesta || '').trim();
const paraElDueno = String(a.para_el_dueno || '').trim();
let fija = false;

if (!respuesta && r.estrellas >= 4) {
  // La IA falló: para las buenas hay una respuesta fija, pero igual la aprueba el dueño.
  respuesta = `¡Muchas gracias${r.nombre ? ', ' + r.nombre : ''}! Nos alegra mucho que te haya ido bien. Acá estamos para lo que necesites. ${cfg.firma}`;
  fija = true;
}

let motivo = '';
if (r.ya_respondida) motivo = 'ya tiene respuesta';
else if (!respuesta) motivo = 'la IA no armó respuesta';
else if (fija) motivo = 'la IA falló y es la respuesta fija';
else if (r.estrellas < 4) motivo = r.estrellas ? `es de ${r.estrellas} estrella${r.estrellas > 1 ? 's' : ''}` : 'no tiene estrellas';
else if (paraElDueno) motivo = paraElDueno;
else if (respuesta.split(/\s+/).length > MAX_PALABRAS) motivo = 'la respuesta salió larga';
else if (cfg.modo !== 'auto') motivo = 'el modo es «solo propone»';
else {
  for (const [re, porque] of RIESGOS) { if (re.test(respuesta)) { motivo = porque; break; } }
}

return { json: { ...r, respuesta, sale_sola: motivo === '', motivo, chat_dueno: cfg.chat_dueno } };
