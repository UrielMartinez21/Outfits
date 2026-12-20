/* Dibujo del outfit en el canvas. No toca el DOM fuera del canvas que recibe. */

function wrapText(g, text, x, y, maxW, lh) {
  const words = text.split(' ');
  let line = '', yy = y;
  words.forEach(w => {
    const t = line ? line + ' ' + w : w;
    if (g.measureText(t).width > maxW && line) { g.fillText(line, x, yy); line = w; yy += lh; }
    else line = t;
  });
  g.fillText(line, x, yy);
}

function buildRows(list) {
  return FILAS
    .map(f => ({ items: list.filter(i => f.cats.includes(i.cat)), h: f.h }))
    .filter(r => r.items.length);
}
function drawHeader(g, list) {
  const W = CANVAS.width;
  g.fillStyle = COLORS.bg; g.fillRect(0, 0, W, g.canvas.height);
  g.fillStyle = COLORS.accent; g.fillRect(0, 0, W, 8);
  g.fillStyle = COLORS.ink; g.font = 'bold 44px Georgia, serif'; g.textAlign = 'left';
  g.fillText('Mi outfit', 60, 74);
  g.fillStyle = COLORS.muted; g.font = '20px Segoe UI, Arial'; g.textAlign = 'right';
  g.fillText(list.length + (list.length === 1 ? ' prenda' : ' prendas'), W - 60, 72);
  g.textAlign = 'left';
}

function drawTile(g, it, im, row, x, y, tw) {
  const bx = x, bw = tw - 30, bh = row.h - CANVAS.label - 10;
  const s = Math.min(bw / im.naturalWidth, bh / im.naturalHeight);
  const dw = im.naturalWidth * s, dh = im.naturalHeight * s;
  const ix = bx + 15 + (bw - dw) / 2, iy = y + 8 + (bh - dh) / 2;
  g.save();
  g.shadowColor = 'rgba(40,30,20,.22)'; g.shadowBlur = 24; g.shadowOffsetY = 8;
  g.fillStyle = '#fff'; g.fillRect(ix, iy, dw, dh);
  g.restore();
  g.drawImage(im, ix, iy, dw, dh);
  g.fillStyle = COLORS.text; g.font = '600 20px Segoe UI, Arial'; g.textAlign = 'center';
  wrapText(g, it.name, bx + tw / 2, y + row.h - 40, tw - 24, 24);
}

/** Dibuja la lista de prendas en `cv`. `imgs` es un mapa id -> HTMLImageElement. */
function drawOutfit(cv, list, imgs) {
  const rows = buildRows(list);
  const W = CANVAS.width;
  cv.width = W;
  cv.height = CANVAS.header + rows.reduce((s, r) => s + r.h, 0) + 20;
  const g = cv.getContext('2d');
  drawHeader(g, list);

  let y = CANVAS.header;
  rows.forEach((r, ri) => {
    const n = r.items.length;
    const tw = Math.min(CANVAS.maxTileWidth, (W - 60) / n);
    const x0 = (W - tw * n) / 2;
    if (ri > 0) {
      g.strokeStyle = COLORS.line; g.lineWidth = 2;
      g.beginPath(); g.moveTo(60, y - 4); g.lineTo(W - 60, y - 4); g.stroke();
    }
    r.items.forEach((it, i) => {
      const im = imgs[it.id];
      if (!im || !im.complete || !im.naturalWidth) return;
      drawTile(g, it, im, r, x0 + i * tw, y, tw);
    });
    y += r.h;
  });
  g.textAlign = 'left';
}
