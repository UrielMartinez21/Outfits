/* Puntaje y explicación de un outfit. Funciones puras. Depende de avisos.js.
 *
 * El puntaje va de 0 a 100: cada aviso de combinación resta PUNTOS_POR_AVISO y cada prenda
 * que falta (pantalón, calzado) resta PUNTOS_POR_FALTANTE. Además de lo que está mal, se
 * explica en lenguaje simple lo que sí funciona, para que el usuario aprenda por qué.
 */
const PUNTOS_POR_AVISO = 25;
const PUNTOS_POR_FALTANTE = 10;
const MAX_ACIERTOS = 4;
// Contraste mínimo (distancia RGB) entre el pantalón y una prenda de arriba para destacarlo.
const DISTANCIA_BUEN_CONTRASTE = 90;

const NIVELES_PUNTAJE = {
  'muy-bien': 'Muy buena combinación',
  'bien': 'Buena combinación, con detalles por revisar',
  'mejorable': 'Se puede mejorar',
  'mal': 'Conviene cambiar algo',
  'incompleto': 'Buen comienzo: falta completar el outfit',
};

function puntajeDeAvisos(avisos, faltantes) {
  return Math.max(0, 100 - PUNTOS_POR_AVISO * avisos - PUNTOS_POR_FALTANTE * faltantes);
}

// Lo que el outfit hace bien, en frases cortas (máximo MAX_ACIERTOS).
function aciertosDeOutfit(items) {
  const a = [];
  const conColor = items.filter(i => i.color);
  const neutros = conColor.filter(i => i.color.familia === 'neutro');
  const fuertes = conColor.filter(i => i.color.fuerte);
  if (fuertes.length === 1 && neutros.length >= 2) {
    a.push('Los neutros (' + _lista(neutros) + ') equilibran el ' + fuertes[0].color.tono + ' de ' + fuertes[0].name + '.');
  } else if (!fuertes.length && conColor.length >= 3 && conColor.every(i => i.color.familia !== 'color')) {
    a.push('Paleta de neutros y tonos tierra: combina fácil y no cansa.');
  }
  const estampadas = items.filter(i => i.estampado && i.estampado !== 'liso');
  if (estampadas.length === 1 && items.length >= 3) {
    a.push('Solo ' + estampadas[0].name + ' tiene estampado (' + (TEXTO_ESTAMPADO[estampadas[0].estampado] || estampadas[0].estampado) + '): el resto liso deja que destaque.');
  }
  const niveles = items.filter(i => i.formalidad in NIVEL_FORMALIDAD).map(i => NIVEL_FORMALIDAD[i.formalidad]);
  if (niveles.length >= 3 && Math.max(...niveles) - Math.min(...niveles) <= 1) {
    a.push('Las prendas tienen un nivel de formalidad parecido, así el look se ve coherente.');
  }
  const pantalon = items.find(i => i.cat === 'pantalon' && i.color);
  if (pantalon) {
    const arriba = items
      .filter(i => CATEGORIAS_TORSO.includes(i.cat) && i.color)
      .map(i => ({ i, d: _distancia(i.color.hex, pantalon.color.hex) }))
      .filter(x => x.d >= DISTANCIA_BUEN_CONTRASTE)
      .sort((x, y) => y.d - x.d)[0];
    if (arriba) a.push('Hay buen contraste entre ' + arriba.i.name + ' y ' + pantalon.name + '.');
  }
  return a.slice(0, MAX_ACIERTOS);
}

/* Evaluación completa de un outfit:
 * { puntaje, nivel, veredicto, faltantes, avisos, aciertos }
 * faltantes y avisos son los mismos textos que muestra el probador.
 */
function evaluarOutfit(items) {
  const faltantes = avisosDeFaltantes(items);
  const avisos = avisosDeCombinacion(items);
  const puntaje = puntajeDeAvisos(avisos.length, faltantes.length);
  let nivel;
  if (!avisos.length && faltantes.length) nivel = 'incompleto';
  else if (puntaje >= 90) nivel = 'muy-bien';
  else if (puntaje >= 70) nivel = 'bien';
  else if (puntaje >= 45) nivel = 'mejorable';
  else nivel = 'mal';
  return { puntaje, nivel, veredicto: NIVELES_PUNTAJE[nivel], faltantes, avisos, aciertos: aciertosDeOutfit(items) };
}
