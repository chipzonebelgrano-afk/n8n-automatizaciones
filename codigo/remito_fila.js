// Modo: una vez por cada remito. Arma la fila con los nombres de columna de la planilla.
const r = $json;
return { json: {
  'Cargado': $now.setZone('America/Argentina/Buenos_Aires').toFormat('yyyy-MM-dd HH:mm'),
  'Fecha del remito': r.fecha,
  'Proveedor': r.proveedor,
  'Repuesto': r.repuesto,
  'Monto': r.monto,
  'Garantía (meses)': r.garantia_meses,
  'Número': r.numero,
  'No se lee': r.no_se_lee.join(', '),
  'Archivo': r.archivo,
} };
