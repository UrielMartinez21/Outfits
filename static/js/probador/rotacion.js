/* Rotación de prendas y outfits. Funciones puras.
 *
 * Datos que vienen del servidor (ver _contexto_probador en views.py):
 *   item.sin_usar    días desde que se usó la prenda por última vez, o null si nunca se registró
 *   usosRecientes    [{ prendas: [id, ...], dias }] outfits usados en la última semana
 *   historial        true si ya se registró algún uso (sin historial no se puede opinar de las prendas)
 */
const DIAS_PRENDA_OLVIDADA = 60;
const MAX_RECORDATORIOS_PRENDA = 3;

function textoHace(dias) {
  if (dias <= 0) return 'hoy';
  if (dias === 1) return 'ayer';
  if (dias < 60) return 'hace ' + dias + ' días';
  if (dias < 365) return 'hace ' + Math.floor(dias / 30) + ' meses';
  return 'hace más de un año';
}

function esOlvidada(item, historial) {
  return !!historial && item.sin_usar !== null && item.sin_usar !== undefined && item.sin_usar >= DIAS_PRENDA_OLVIDADA;
}

/* Recordatorios sobre lo elegido: [{ tipo: 'repetido' | 'olvidada', texto }].
 *  - repetido: las mismas prendas ya se usaron como outfit en la última semana.
 *  - olvidada: una prenda elegida llevaba mucho tiempo sin usarse (aviso amable). */
function recordatoriosDeRotacion(elegidas, usosRecientes, historial) {
  const out = [];
  if (!elegidas.length) return out;
  const ids = new Set(elegidas.map(i => i.id));
  const iguales = (usosRecientes || []).filter(u => u.prendas.length === ids.size && u.prendas.every(id => ids.has(id)));
  if (iguales.length) {
    const dias = Math.min(...iguales.map(u => u.dias));
    out.push({ tipo: 'repetido', texto: 'Este mismo outfit lo usaste ' + textoHace(dias) + '. Cambia alguna prenda para no repetirlo en la semana.' });
  }
  elegidas.filter(i => esOlvidada(i, historial))
    .sort((a, b) => b.sin_usar - a.sin_usar)
    .slice(0, MAX_RECORDATORIOS_PRENDA)
    .forEach(i => out.push({ tipo: 'olvidada', texto: i.name + ': la usaste por última vez ' + textoHace(i.sin_usar) + '. Buena idea sacarla.' }));
  return out;
}
