// Modo: una vez por cada reseña nueva. Deja los datos listos para la IA.
const ESTRELLAS = { ONE: 1, TWO: 2, THREE: 3, FOUR: 4, FIVE: 5 };
const r = $json;
const estrellas = ESTRELLAS[r.starRating] || 0;
const autor = r.reviewer?.isAnonymous ? '' : (r.reviewer?.displayName || '');
return { json: {
  review_name: r.name,                      // accounts/…/locations/…/reviews/…
  estrellas,
  autor,
  nombre: autor.split(' ')[0] || '',
  texto: (r.comment || '').replace(/\(Translated by Google\)[\s\S]*$/i, '').trim(),
  ya_respondida: Boolean(r.reviewReply?.comment),
} };
