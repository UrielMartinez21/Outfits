/* Configuración del probador: catálogo (viene de Django) y constantes del lienzo. */

// Catálogo servido por la vista `index` mediante json_script.
// CATS: [{id, label, single}]  ITEMS: [{id, cat, name, img}]
const CATALOGO = JSON.parse(document.getElementById('catalogo').textContent);
const CATS = CATALOGO.cats;
const ITEMS = CATALOGO.items;
const GUARDAR_URL = CATALOGO.guardar_url;
// Datos del outfit cuando se abre desde Mis outfits > Editar; null al crear uno nuevo.
const EDIT = CATALOGO.editar || null;
// Medidas del lienzo de la imagen exportada (px). Las prendas se acomodan en una
// cuadrícula de casillas iguales; el lienzo se ajusta al número de columnas.
const CANVAS = {
  tileWidth: 340,   // ancho de cada casilla
  tileHeight: 420,  // alto de la foto en cada casilla
  fit: 'contain',   // 'contain': la foto se ve completa sobre fondo blanco; 'cover': llena la casilla (recorta bordes)
  maxCols: 3,       // columnas máximas (con 4 prendas se usan 2, para hacer 2 x 2)
  minWidth: 640,    // ancho mínimo del lienzo (cabe el encabezado)
  margin: 40,       // margen lateral
  header: 100,      // alto del encabezado
  gap: 28,          // espacio entre casillas
  rowGap: 26,       // espacio entre filas
  labelLine: 24,    // alto de cada línea del nombre
  bottom: 28
};

const COLORS = {
  bg: '#f4f1ea',
  accent: '#b4532a',
  ink: '#1d1b19',
  muted: '#7a746b',
  text: '#4a453e',
  line: '#d9d0bf'
};
