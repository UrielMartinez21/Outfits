/* Dibujo del outfit en el canvas. No toca el DOM fuera del canvas que recibe. */
const LABEL_FONT = '600 20px Segoe UI, Arial';

/** Parte el texto en líneas que quepan en maxW. */
function wrapLines(g, text, maxW) {
  const lines = [];
  let line = '';
  text.split(' ').forEach(w => {
    const t = line ? line + ' ' + w : w;
    if (g.measureText(t).width > maxW && line) { lines.push(line); line = w; }
    else line = t;
  });
  lines.push(line);
  return lines;
}

/** Columnas de la cuadrícula: con 4 prendas, 2 x 2; si no, hasta maxCols. */
function columnsFor(n) {
  return n === 4 ? 2 : Math.min(n, CANVAS.maxCols);
}

/** Medidas de la cuadrícula: todas las casillas tienen el mismo tamaño. */
function layout(list, g) {
  const C = CANVAS, n = list.length, cols = columnsFor(n), rows = Math.ceil(n / cols);
  g.font = LABEL_FONT;
  const lines = list.map(it => wrapLines(g, it.name, C.tileWidth - 12));
  const labelH = Math.max(...lines.map(l => l.length)) * C.labelLine + 22;
  const gridW = cols * C.tileWidth + (cols - 1) * C.gap;
  const W = Math.max(C.minWidth, gridW + 2 * C.margin);
  const H = C.header + rows * (C.tileHeight + labelH) + (rows - 1) * C.rowGap + C.bottom;
  return { cols, rows, lines, labelH, gridW, W, H };
}

function drawHeader(g, list, W) {
  g.fillStyle = COLORS.bg; g.fillRect(0, 0, W, g.canvas.height);
  g.fillStyle = COLORS.accent; g.fillRect(0, 0, W, 8);
  g.fillStyle = COLORS.ink; g.font = 'bold 44px Georgia, serif'; g.textAlign = 'left';
  g.fillText('Mi outfit', CANVAS.margin, 70);
  g.fillStyle = COLORS.muted; g.font = '20px Segoe UI, Arial'; g.textAlign = 'right';
  g.fillText(list.length + (list.length === 1 ? ' prenda' : ' prendas'), W - CANVAS.margin, 68);
  g.textAlign = 'left';
}

/** Dibuja la foto dentro de la casilla (x, y, w, h) según CANVAS.fit. */
function drawPhoto(g, im, x, y, w, h) {
  const iw = im.naturalWidth, ih = im.naturalHeight;
  g.save();
  g.shadowColor = 'rgba(40,30,20,.22)'; g.shadowBlur = 24; g.shadowOffsetY = 8;
  g.fillStyle = '#fff'; g.fillRect(x, y, w, h);
  g.restore();
  g.save();
  g.beginPath(); g.rect(x, y, w, h); g.clip();
  if (CANVAS.fit === 'contain') {
    const s = Math.min(w / iw, h / ih), dw = iw * s, dh = ih * s;
    g.drawImage(im, x + (w - dw) / 2, y + (h - dh) / 2, dw, dh);
  } else {
    // cover: recorta lo que sobra del lado más largo, centrado.
    const s = Math.max(w / iw, h / ih), sw = w / s, sh = h / s;
    g.drawImage(im, (iw - sw) / 2, (ih - sh) / 2, sw, sh, x, y, w, h);
  }
  g.restore();
}

/** Dibuja la lista de prendas en `cv`. `imgs` es un mapa id -> HTMLImageElement. */
function drawOutfit(cv, list, imgs) {
  const C = CANVAS;
  const L = layout(list, document.createElement('canvas').getContext('2d'));
  cv.width = L.W;
  cv.height = L.H;
  const g = cv.getContext('2d');
  drawHeader(g, list, L.W);
  list.forEach((it, i) => {
    const row = Math.floor(i / L.cols), col = i % L.cols;
    // La última fila, si está incompleta, se centra.
    const inRow = row === L.rows - 1 ? list.length - row * L.cols : L.cols;
    const rowW = inRow * C.tileWidth + (inRow - 1) * C.gap;
    const x = (L.W - rowW) / 2 + col * (C.tileWidth + C.gap);
    const y = C.header + row * (C.tileHeight + L.labelH + C.rowGap);
    const im = imgs[it.id];
    if (im && im.complete && im.naturalWidth) drawPhoto(g, im, x, y, C.tileWidth, C.tileHeight);
    g.fillStyle = COLORS.text; g.font = LABEL_FONT; g.textAlign = 'center';
    L.lines[i].forEach((t, k) => g.fillText(t, x + C.tileWidth / 2, y + C.tileHeight + 32 + k * C.labelLine));
  });
  g.textAlign = 'left';
}
