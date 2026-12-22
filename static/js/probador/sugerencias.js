/* Sugerencias para completar un outfit. Funciones puras. Depende de avisos.js y puntaje.js.
 *
 * Para cada prenda candidata se calculan los avisos que traería al outfit (los mismos que
 * muestra el probador) y se ordenan de menos a más avisos.
 */
const CATEGORIAS_SUGERIDAS = ['pantalon', 'calzado', 'capa'];
const MAX_SUGERENCIAS = 4;
// Ante un empate se prefiere el color que menos compite.
const ORDEN_FAMILIA = { neutro: 0, tierra: 1, color: 2 };

// Categorías que conviene completar: pantalón y calzado si faltan, y una capa (opcional)
// si ya hay una prenda de torso. Sin prendas elegidas no se sugiere nada.
function categoriasPorCompletar(elegidas) {
  if (!elegidas.length) return [];
  const hay = c => elegidas.some(i => i.cat === c);
  const out = [];
  if (!hay('pantalon')) out.push('pantalon');
  if (!hay('calzado')) out.push('calzado');
  if (!hay('capa') && elegidas.some(i => CATEGORIAS_TORSO.includes(i.cat))) out.push('capa');
  return out;
}

function _nivelMedio(items) {
  const n = items.filter(i => i.formalidad in NIVEL_FORMALIDAD).map(i => NIVEL_FORMALIDAD[i.formalidad]);
  return n.length ? n.reduce((a, b) => a + b, 0) / n.length : null;
}

function _motivoPositivo(candidata, elegidas) {
  const c = candidata.color;
  if (!c) return 'No choca con lo que elegiste.';
  if (c.familia === 'neutro') return 'Color neutro: combina sin competir.';
  if (c.familia === 'tierra') return 'Tono tierra: suma sin competir.';
  if (c.fuerte && !elegidas.some(i => i.color && i.color.fuerte)) return 'Aporta el único color fuerte del outfit.';
  return 'Su color no choca con lo que elegiste.';
}

/* Mejores prendas de una categoría para sumar a las elegidas.
 * Devuelve [{ item, avisos, puntaje, motivo }]: los avisos son solo los que la prenda
 * añade (los que ya tenía el outfit no cuentan), el puntaje va de 0 a 100.
 */
function sugerirPrendas(elegidas, catalogo, categoria, limite) {
  const yaHay = new Set(elegidas.map(i => i.id));
  const base = new Set(avisosDeCombinacion(elegidas));
  const medio = _nivelMedio(elegidas);
  return catalogo
    .filter(i => i.cat === categoria && !yaHay.has(i.id))
    .map(item => {
      const avisos = avisosDeCombinacion(elegidas.concat([item])).filter(a => !base.has(a));
      const nivel = item.formalidad in NIVEL_FORMALIDAD ? NIVEL_FORMALIDAD[item.formalidad] : null;
      return {
        item,
        avisos,
        puntaje: puntajeDeAvisos(avisos.length, 0),
        motivo: avisos.length ? avisos[0] : _motivoPositivo(item, elegidas),
        _distanciaFormalidad: medio === null || nivel === null ? 0 : Math.abs(nivel - medio),
        _familia: item.color ? ORDEN_FAMILIA[item.color.familia] : 1,
        _sinUsar: item.sin_usar || 0,
      };
    })
    .sort((a, b) =>
      a.avisos.length - b.avisos.length ||
      a._distanciaFormalidad - b._distanciaFormalidad ||
      a._familia - b._familia ||
      b._sinUsar - a._sinUsar ||  // rotación: primero la que lleva más tiempo sin usarse
      a.item.name.localeCompare(b.item.name))
    .slice(0, limite || MAX_SUGERENCIAS)
    .map(({ item, avisos, puntaje, motivo }) => ({ item, avisos, puntaje, motivo }));
}

/* Sugerencias para todas las categorías por completar: [{ cat, opciones }] sin las vacías. */
function sugerirParaCompletar(elegidas, catalogo) {
  return categoriasPorCompletar(elegidas)
    .map(cat => ({ cat, opciones: sugerirPrendas(elegidas, catalogo, cat) }))
    .filter(s => s.opciones.length);
}
