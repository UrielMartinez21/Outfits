/* Reglas de combinación. Función pura: recibe las prendas elegidas y devuelve textos de aviso.
 *
 * Las reglas no conocen prendas concretas: usan los datos de cada prenda del catálogo (ver
 * _contexto_probador en views.py), así que también funcionan con las que se suban después.
 *   i.cat         categoría (capa, sueter, sudadera, camisa, playera, pantalon, calzado)
 *   i.color       { hex, tono, familia: neutro | tierra | color, fuerte } o null si no hay colores
 *   i.formalidad  deportivo | casual | smart | formal
 *   i.estampado   liso | rayas | cuadros | bloques | dibujo
 *   i.abrigo      ligera | media | gruesa
 *   i.denim       true si es de mezclilla
 */
const NIVEL_FORMALIDAD = { deportivo: 0, casual: 1, smart: 2, formal: 3 };
const TEXTO_FORMALIDAD = { deportivo: 'deportivo', casual: 'casual', smart: 'smart casual', formal: 'formal' };
const TEXTO_ESTAMPADO = { rayas: 'rayas', cuadros: 'cuadros', bloques: 'bloques', dibujo: 'dibujo' };
// Parejas de tonos que casi siempre se ven mal juntas.
const TONOS_QUE_CHOCAN = [['rojo', 'verde'], ['rojo', 'rosa'], ['naranja', 'rosa']];
const CATEGORIAS_TORSO = ['capa', 'sueter', 'sudadera', 'camisa', 'playera'];
// Distancia RGB por debajo de la cual dos colores casi no se distinguen.
const DISTANCIA_PARECIDO = 45;
const DISTANCIA_LAVADO = 35;

function _rgb(hex) { return [1, 3, 5].map(k => parseInt(hex.slice(k, k + 2), 16)); }
function _distancia(a, b) {
  const x = _rgb(a), y = _rgb(b);
  return Math.hypot(x[0] - y[0], x[1] - y[1], x[2] - y[2]);
}
function _lista(items) {
  const n = items.map(i => i.name);
  return n.length < 2 ? n.join('') : n.slice(0, -1).join(', ') + ' y ' + n[n.length - 1];
}

// Avisos de prendas que faltan para completar el outfit.
function avisosDeFaltantes(items) {
  const w = [];
  if (!items.some(i => i.cat === 'pantalon')) w.push('Falta el pantalón.');
  if (!items.some(i => i.cat === 'calzado')) w.push('Falta el calzado.');
  return w;
}

function calcularAvisos(sel, chosenItems) {
  return avisosDeFaltantes(chosenItems).concat(avisosDeCombinacion(chosenItems));
}

// Avisos de choques entre las prendas elegidas (sin contar las que faltan).
function avisosDeCombinacion(items) {
  const w = [];
  const cats = {};
  items.forEach(i => cats[i.cat] = (cats[i.cat] || 0) + 1);

  /* Color */
  const conColor = items.filter(i => i.color);
  const porTono = {};
  conColor.filter(i => i.color.familia === 'color').forEach(i => (porTono[i.color.tono] = porTono[i.color.tono] || []).push(i));
  Object.keys(porTono).forEach(tono => {
    const lista = porTono[tono];
    if (lista.length > 1 && (lista.length > 2 || lista.some(i => i.color.fuerte))) {
      w.push('Hay ' + lista.length + ' prendas de color ' + tono + ' juntas (' + _lista(lista) + '). Se ve saturado; alterna con neutros.');
    }
  });
  const choques = TONOS_QUE_CHOCAN.filter(([a, b]) => porTono[a] && porTono[b]);
  choques.forEach(([a, b]) => {
    w.push('El ' + a + ' con el ' + b + ' no combina bien (' + _lista(porTono[a].concat(porTono[b])) + ').');
  });
  const fuertes = conColor.filter(i => i.color.fuerte);
  const tonosFuertes = fuertes.map(i => i.color.tono).filter((t, k, a) => a.indexOf(t) === k);
  if (tonosFuertes.length > 1 && !choques.some(([a, b]) => tonosFuertes.includes(a) && tonosFuertes.includes(b))) {
    w.push('Hay colores fuertes distintos (' + _lista(fuertes) + '). Compiten entre sí: deja uno y combina el resto con neutros.');
  }
  const pantalon = items.find(i => i.cat === 'pantalon');
  if (pantalon && pantalon.color && pantalon.color.familia !== 'neutro') {
    items.filter(i => CATEGORIAS_TORSO.includes(i.cat) && i.color && i.color.familia !== 'neutro').forEach(i => {
      if (_distancia(i.color.hex, pantalon.color.hex) < DISTANCIA_PARECIDO) {
        w.push(i.name + ' y ' + pantalon.name + ' son casi del mismo color: poco contraste.');
      }
    });
  }

  /* Mezclilla */
  const denim = items.filter(i => i.denim && i.color);
  if (denim.length > 1 && denim.some((a, k) => denim.slice(k + 1).some(b => _distancia(a.color.hex, b.color.hex) > DISTANCIA_LAVADO))) {
    w.push('Dos prendas de mezclilla en lavados distintos (' + _lista(denim) + '): se ve mejor con el mismo tono.');
  }

  /* Estampados */
  const estampadas = items.filter(i => i.estampado && i.estampado !== 'liso');
  if (estampadas.length > 1) {
    w.push('Demasiado patrón: ' + estampadas.map(i => i.name + ' (' + (TEXTO_ESTAMPADO[i.estampado] || i.estampado) + ')').join(', ').replace(/, ([^,]*)$/, ' y $1') + '. Deja una sola prenda con estampado.');
  }

  /* Formalidad */
  const conNivel = items.filter(i => i.formalidad in NIVEL_FORMALIDAD);
  if (conNivel.length > 1) {
    const nivel = i => NIVEL_FORMALIDAD[i.formalidad];
    const bajo = conNivel.reduce((a, b) => nivel(b) < nivel(a) ? b : a);
    const alto = conNivel.reduce((a, b) => nivel(b) > nivel(a) ? b : a);
    if (nivel(alto) - nivel(bajo) >= 2) {
      w.push('El nivel de formalidad no coincide: ' + alto.name + ' (' + TEXTO_FORMALIDAD[alto.formalidad] + ') con ' + bajo.name + ' (' + TEXTO_FORMALIDAD[bajo.formalidad] + ').');
    }
  }

  /* Abrigo y capas */
  const gruesas = items.filter(i => i.abrigo === 'gruesa');
  if (gruesas.length > 2) w.push('Hay ' + gruesas.length + ' prendas gruesas juntas (' + _lista(gruesas) + '): puede ser demasiado abrigo.');
  if (cats.sueter > 1) w.push('Dos suéteres a la vez: normalmente se usa uno.');
  if (cats.sudadera > 1) w.push('Dos sudaderas a la vez: normalmente se usa una.');
  if (cats.capa > 1) w.push('Varias capas exteriores: revisa que no sean demasiadas.');
  return w;
}
