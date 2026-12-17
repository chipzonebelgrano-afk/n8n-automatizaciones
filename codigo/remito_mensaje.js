// Modo: una vez por cada remito. El mensaje de confirmación para Telegram.
const r = $('Validar lectura').item.json;
const pesos = n => n === '' ? '' : '$' + Number(n).toLocaleString('es-AR');
const lineas = [
  '✅ Remito guardado en la planilla',
  r.repuesto && `• Repuesto: ${r.repuesto}`,
  r.proveedor && `• Proveedor: ${r.proveedor}`,
  r.fecha && `• Fecha: ${r.fecha.split('-').reverse().join('/')}`,
  r.monto !== '' && `• Monto: ${pesos(r.monto)}`,
  r.garantia_meses !== '' && `• Garantía: ${r.garantia_meses} ${r.garantia_meses === 1 ? 'mes' : 'meses'}`,
  r.numero && `• N.º: ${r.numero}`,
].filter(Boolean);
if (r.no_se_lee.length) lineas.push('', `⚠️ No se lee: ${r.no_se_lee.join(', ')}. Completalo a mano en la planilla.`);
if (r.falta.length) lineas.push('', `ℹ️ No figura: ${r.falta.join(', ')}.`);
return { json: { chat_id: r.chat_id, texto: lineas.join('\n') } };
