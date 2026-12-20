/* Configuración del probador: catálogo (viene de Django) y constantes del lienzo. */

// Catálogo servido por la vista `index` mediante json_script.
// CATS: [{id, label, single}]  ITEMS: [{id, cat, name, img}]
const CATALOGO = JSON.parse(document.getElementById('catalogo').textContent);
const CATS = CATALOGO.cats;
const ITEMS = CATALOGO.items;
const GUARDAR_URL = CATALOGO.guardar_url;
// Filas del outfit, de arriba hacia abajo. h es el alto de la fila en el lienzo (px).
const FILAS = [
  { cats: ['capa', 'sueter', 'sudadera'], h: 560 }, // prendas exteriores
  { cats: ['camisa', 'playera'],          h: 500 }, // prendas de abajo del torso
  { cats: ['pantalon'],                   h: 620 },
  { cats: ['calzado'],                    h: 340 }
];

// Medidas del lienzo de la imagen exportada (px).
const CANVAS = {
  width: 1600,
  header: 110,
  label: 70,
  maxTileWidth: 560
};

const COLORS = {
  bg: '#f4f1ea',
  accent: '#b4532a',
  ink: '#1d1b19',
  muted: '#7a746b',
  text: '#4a453e',
  line: '#d9d0bf'
};
