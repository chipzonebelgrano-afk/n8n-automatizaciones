// Modo: una vez por cada aviso de WhatsApp. Entiende si el cliente confirma o quiere cambiar.
// Los avisos de «entregado/leído» (statuses) no son respuestas y se ignoran.
const v = $json;
const msg = v.messages?.[0];
if (!msg) return { json: { tipo: 'ignorar' } };

const texto = (msg.button?.text || msg.interactive?.button_reply?.title || msg.text?.body || '').trim();
const t = texto.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');

let tipo = 'otro';
if (/reprogram|cambiar|no (voy a |vamos a )?(pued|poder|llego|llegar|ir)|no podre|otro dia|otra hora|posponer|postergar|cancel/.test(t)) tipo = 'reprograma';
else if (/^(si|sii+|ok|oka|dale|confirmo|confirmado|perfecto|listo|alli estare|ahi estare|voy|nos vemos)\b|confirm/.test(t)) tipo = 'confirma';

return { json: {
  tipo,
  telefono: msg.from,
  nombre: v.contacts?.[0]?.profile?.name || '',
  texto,
} };
