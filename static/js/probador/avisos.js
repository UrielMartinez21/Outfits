/* Reglas de combinación. Función pura: recibe las prendas elegidas y devuelve textos de aviso. */

function calcularAvisos(sel, chosenItems) {
  const has = id => sel.has(id);
  const w = [];

  const reds = ['sobrecamisa_franela_roja_negra_forro_borrego', 'hoodie_rojo_furor', 'sudadera_vino_harlem'].filter(has);
  const camisas = ['camisa_cuadros_azul_marino_gris', 'camisa_cuadros_beige_cafe_marino'].filter(has);
  const patron = has('sueter_rayas_taupe_gris') || has('sueter_bloques_azul_gris_marino');
  const chino = has('pantalon_chino_camel'), jean = has('pantalon_jean_gris_oscuro');
  const hoodies = ['sudadera_gris_azulado', 'sudadera_beige', 'sudadera_vino_harlem', 'hoodie_rojo_furor', 'hoodie_camel'].filter(has);
  const cats = {};
  chosenItems.forEach(i => cats[i.cat] = (cats[i.cat] || 0) + 1);

  if (!cats.pantalon) w.push('Falta el pantal\u00f3n.');
  if (!cats.calzado) w.push('Falta el calzado.');
  if (reds.length > 1) w.push('Hay dos o m\u00e1s prendas rojas juntas. Se ve saturado.');
  if (reds.length && has('sobrecamisa_lana_gris_carbon')) w.push('La sobrecamisa de lana gris queda mejor sin prendas rojas.');
  if (reds.length && has('chaqueta_acolchada_verde_olivo')) w.push('Rojo con verde olivo no combina bien.');
  if (has('sobrecamisa_franela_roja_negra_forro_borrego') && camisas.length) w.push('Franela a cuadros sobre camisa a cuadros: demasiado patr\u00f3n.');
  if (camisas.length && patron) w.push('Camisa a cuadros con su\u00e9ter de rayas o bloques: demasiado patr\u00f3n.');
  if (chino && (has('playera_cafe') || has('hoodie_camel'))) w.push('Chino camel con prenda caf\u00e9 o camel: poco contraste.');
  if (has('chaqueta_mezclilla_azul_claro') && jean) w.push('Chaqueta de mezclilla con jean gris: dos lavados distintos.');
  if (has('chaqueta_mezclilla_azul_claro') && (has('playera_azul_rey') || has('camisa_cuadros_azul_marino_gris'))) w.push('Mezclilla con mucho azul alrededor: baja el contraste.');
  if (has('cortavientos_amarillo_crema_marino') && (chino || reds.length)) w.push('El cortavientos amarillo funciona mejor con jean gris y prendas neutras.');
  if (has('zapatos_derby_negros_cuero') && hoodies.length) w.push('Derby con hoodie o sudadera: el nivel de formalidad no coincide.');
  if (has('chaqueta_nailon_negra_capucha') && has('chaqueta_acolchada_negra')) w.push('Dos chaquetas negras acolchadas juntas: sobra una.');
  if (cats.sueter > 1) w.push('Dos su\u00e9teres a la vez: normalmente se usa uno.');
  if (cats.capa > 1) w.push('Varias capas exteriores: revisa que no sean demasiadas.');

  return w;
}
