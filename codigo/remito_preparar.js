// Modo: una vez por cada mensaje. Decide qué hacer con lo que llegó por Telegram.
// Solo se aceptan mensajes del chat autorizado (el del dueño): nadie más puede cargar remitos.
const cfg = $('Configuración').item.json;
const m = $json.message || {};
const chatId = String(m.chat?.id ?? '');

if (!cfg.chat_autorizado || chatId !== String(cfg.chat_autorizado)) {
  return { json: { accion: 'ignorar', chat_id: chatId } };
}

let archivo = null;
if (Array.isArray(m.photo) && m.photo.length) {
  // Telegram manda la misma foto en varios tamaños: la última es la más grande.
  const f = m.photo[m.photo.length - 1];
  archivo = { file_id: f.file_id, file_unique_id: f.file_unique_id, tipo: 'imagen', mime: 'image/jpeg' };
} else if (m.document) {
  const mime = m.document.mime_type || '';
  if (mime === 'application/pdf') {
    archivo = { file_id: m.document.file_id, file_unique_id: m.document.file_unique_id, tipo: 'pdf', mime };
  } else if (mime.startsWith('image/')) {
    archivo = { file_id: m.document.file_id, file_unique_id: m.document.file_unique_id, tipo: 'imagen', mime };
  }
}

if (!archivo) {
  return { json: { accion: 'pedir_foto', chat_id: chatId } };
}
return { json: { accion: 'leer', chat_id: chatId, mensaje_id: m.message_id, texto: m.caption || '', ...archivo } };
