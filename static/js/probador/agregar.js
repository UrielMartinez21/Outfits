const $ = id => document.getElementById(id);
const cv = $('cv'), ctx = cv.getContext('2d', { willReadFrequently: true });
const MAXD = 1600;
// En modo edición (/prendas/<slug>/editar/) la página incluye los datos de la prenda.
const EDIT_EL = document.getElementById('editar');
const EDIT = EDIT_EL ? JSON.parse(EDIT_EL.textContent) : null;
let S = null, raf = 0, lasso = [], drawing = false, last = null;
const status = t => { $('status').textContent = t; };
/* Aviso grande y visible (tipo 'ok', 'error' o 'info'). La barra de estado de abajo es muy discreta. */
let avisoTimer = 0;
function aviso(texto, tipo = 'info') {
  const t = $('toast');
  t.textContent = texto;
  t.className = 'show ' + tipo;
  clearTimeout(avisoTimer);
  avisoTimer = setTimeout(() => { t.className = ''; }, tipo === 'error' ? 7000 : 4000);
}
const E0 = () => ({ bright: 0, contrast: 0, sat: 0, sharp: 0, shadow: 0, gamma: 1, lo: 0, hi: 255 });

/* ---------- cargar imagen ---------- */
async function loadFile(f, inicial = false) {
  if (EDIT && !inicial) return; // al editar no se cambia la foto, solo se retoca
  if (!f || !/^image\//.test(f.type)) { status('Ese archivo no es una imagen.'); return; }
  const bmp = await createImageBitmap(f, { imageOrientation: 'from-image' });
  const s = Math.min(1, MAXD / Math.max(bmp.width, bmp.height)), w = Math.round(bmp.width * s), h = Math.round(bmp.height * s);
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  const g = c.getContext('2d', { willReadFrequently: true }); g.drawImage(bmp, 0, 0, w, h);
  const orig = g.getImageData(0, 0, w, h), mask = new Uint8Array(w * h).fill(255); let cut = false;
  if (inicial) for (let i = 0, p = 3; i < mask.length; i++, p += 4) if (orig.data[p] < 255) { mask[i] = orig.data[p]; cut = true; } // conserva la transparencia de la prenda guardada
  S = { w, h, orig, mask, undo: [], e: E0(), erode: 0, feather: 0, cut };
  lasso = []; cv.width = w; cv.height = h; cv.style.display = 'block'; $('empty').style.display = 'none';
  if (!EDIT) { $('fname').value = (f.name || 'prenda').replace(/\.[^.]+$/, ''); pedirSugerencia(); }
  ['btnEnh', 'btnNoEnh', 'btnReset'].forEach(id => $(id).disabled = false); $('btnUndo').disabled = true;
  $('previa').hidden = false; abrirPaso('paso1');
  syncSliders(); schedule(); actualizarGuardar(); if (inicial) sinGuardar = false; // abrir una prenda guardada no es un cambio
  status(EDIT ? 'Prenda cargada. Retoca el recorte o aplica mejoras y guarda los cambios.' : 'Imagen cargada (' + w + 'x' + h + '). Recorta la prenda con el lazo.');
}
if (!EDIT) {
  $('btnUp').onclick = () => $('file').click();
  $('file').onchange = e => { loadFile(e.target.files[0]); e.target.value = ''; };
}
document.body.addEventListener('dragover', e => e.preventDefault());
document.body.addEventListener('drop', e => { e.preventDefault(); $('stage').classList.remove('drag'); loadFile(e.dataTransfer.files[0]); });
document.body.addEventListener('dragenter', () => $('stage').classList.add('drag'));
document.body.addEventListener('dragleave', e => { if (!e.relatedTarget) $('stage').classList.remove('drag'); });
$('empty').onclick = () => { if (!EDIT) $('file').click(); };
window.addEventListener('paste', e => { const it = [...(e.clipboardData?.files || [])].find(f => /^image\//.test(f.type)); if (it) loadFile(it); });

/* ---------- ajustes de imagen ---------- */
const SL = [['bright', 'vBright', 'e'], ['contrast', 'vContrast', 'e'], ['sat', 'vSat', 'e'], ['shadow', 'vShadow', 'e'], ['sharp', 'vSharp', 'e'], ['erode', 'vErode', 's'], ['feather', 'vFeather', 's']];
SL.forEach(([k, v, w]) => { $(k).oninput = () => { if (!S) return; (w === 'e' ? S.e : S)[k] = +$(k).value; $(v).textContent = $(k).value; schedule(); }; });
function syncSliders() { SL.forEach(([k, v, w]) => { const val = (w === 'e' ? S.e : S)[k]; $(k).value = val; $(v).textContent = val; }); }
$('showOrig').onchange = () => { const antes = sinGuardar; schedule(); sinGuardar = antes; }; // solo cambia la vista
$('tol').oninput = () => $('vTol').textContent = $('tol').value;
$('brush').oninput = () => $('vBrush').textContent = $('brush').value;
$('btnNoEnh').onclick = () => { if (!S) return; S.e = E0(); syncSliders(); schedule(); status('Mejora quitada.'); };

function fgIdx(sm) { const m = S.mask; let any = false; for (let i = 0; i < m.length; i++) if (m[i] < 200) { any = true; break; } return any; }
function improve() {
  const d = S.orig.data, m = S.mask, useMask = fgIdx(), hist = new Uint32Array(256); let n = 0, sum = 0;
  for (let i = 0, p = 0; i < m.length; i++, p += 4) { if (useMask && m[i] < 200) continue; const L = Math.round(0.299 * d[p] + 0.587 * d[p + 1] + 0.114 * d[p + 2]); hist[L]++; sum += L; n++; }
  if (!n) return;
  let acc = 0, lo = 0, hi = 255; const t = n * 0.01;
  for (let v = 0; v < 256; v++) { acc += hist[v]; if (acc >= t) { lo = v; break; } }
  acc = 0; for (let v = 255; v >= 0; v--) { acc += hist[v]; if (acc >= t) { hi = v; break; } }
  if (hi - lo < 70) { lo = 0; hi = 255; }
  const mean = sum / n, mn = Math.min(0.95, Math.max(0.05, (mean - lo) / Math.max(1, hi - lo)));
  const gamma = Math.min(1, Math.max(0.7, Math.log(0.5) / Math.log(mn)));
  S.e = { bright: 0, contrast: 6, sat: 10, sharp: 30, shadow: 25, gamma, lo, hi };
  if (useMask) S.feather = Math.max(S.feather, 1);
  syncSliders(); schedule();
  status('Imagen mejorada (niveles ' + lo + '-' + hi + ', brillo de medios x' + (1 / gamma).toFixed(2) + '). Ajusta los controles si quieres.');
}
$('btnEnh').onclick = improve;

/* ---------- pipeline ---------- */
function alphaOf() {
  const { w, h } = S; let a = S.mask; for (let k = 0; k < S.erode; k++) a = erodeM(a, w, h);
  return S.feather > 0 ? boxBlur(a, w, h, S.feather) : a;
}
function erodeM(m, w, h) {
  const o = new Uint8Array(m.length);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const i = y * w + x; let v = m[i];
    if (x > 0 && m[i - 1] < v) v = m[i - 1]; if (x < w - 1 && m[i + 1] < v) v = m[i + 1];
    if (y > 0 && m[i - w] < v) v = m[i - w]; if (y < h - 1 && m[i + w] < v) v = m[i + w]; o[i] = v;
  } return o;
}
function boxBlur(m, w, h, r) {
  const t = new Float32Array(m.length), o = new Uint8Array(m.length), n = 2 * r + 1;
  for (let y = 0; y < h; y++) { let s = 0; const row = y * w; for (let x = -r; x <= r; x++) s += m[row + Math.min(w - 1, Math.max(0, x))];
    for (let x = 0; x < w; x++) { t[row + x] = s / n; s += m[row + Math.min(w - 1, x + r + 1)] - m[row + Math.max(0, x - r)]; } }
  for (let x = 0; x < w; x++) { let s = 0; for (let y = -r; y <= r; y++) s += t[Math.min(h - 1, Math.max(0, y)) * w + x];
    for (let y = 0; y < h; y++) { o[y * w + x] = Math.round(s / n); s += t[Math.min(h - 1, y + r + 1) * w + x] - t[Math.max(0, y - r) * w + x]; } }
  return o;
}
function render(withMask) {
  const { w, h, orig, e } = S, src = orig.data, out = new ImageData(w, h), d = out.data;
  const lv = 255 / Math.max(1, e.hi - e.lo), cc = e.contrast * 2.55, cf = (259 * (cc + 255)) / (255 * (259 - cc)), br = e.bright * 1.5;
  const lut = new Float32Array(256);
  for (let v = 0; v < 256; v++) { let x = Math.max(0, Math.min(255, (v - e.lo) * lv)); x = 255 * Math.pow(x / 255, e.gamma); x = cf * (x + br - 128) + 128; lut[v] = x; }
  const sf = 1 + e.sat / 100, sh = e.shadow / 100;
  for (let p = 0; p < src.length; p += 4) {
    let r = lut[src[p]], g = lut[src[p + 1]], b = lut[src[p + 2]];
    if (sh > 0) { const L = Math.max(0, Math.min(255, 0.299 * r + 0.587 * g + 0.114 * b)), k = sh * Math.pow(1 - L / 255, 2) * 70; r += k; g += k; b += k; }
    const gr = 0.299 * r + 0.587 * g + 0.114 * b;
    d[p] = gr + (r - gr) * sf; d[p + 1] = gr + (g - gr) * sf; d[p + 2] = gr + (b - gr) * sf; d[p + 3] = 255;
  }
  if (e.sharp > 0) sharpen(d, w, h, e.sharp / 100 * 1.2);
  if (withMask) { const a = alphaOf(); for (let i = 0, p = 3; i < a.length; i++, p += 4) d[p] = a[i]; }
  return out;
}
function sharpen(d, w, h, amt) {
  const c = new Uint8ClampedArray(d);
  for (let y = 1; y < h - 1; y++) for (let x = 1; x < w - 1; x++) { const p = (y * w + x) * 4;
    for (let k = 0; k < 3; k++) { const bl = (c[p + k - 4 - w * 4] + c[p + k - w * 4] + c[p + k + 4 - w * 4] + c[p + k - 4] + c[p + k] + c[p + k + 4] + c[p + k - 4 + w * 4] + c[p + k + w * 4] + c[p + k + 4 + w * 4]) / 9; d[p + k] = c[p + k] + amt * (c[p + k] - bl); } }
}
// Cualquier cambio en la imagen pasa por schedule(), así que aquí se marca como pendiente de guardar.
let sinGuardar = false;
const permitirSalida = avisarAlSalir(() => sinGuardar);
function schedule() { sinGuardar = !!S; if (raf) return; raf = requestAnimationFrame(() => { raf = 0; draw(); }); }
function draw() {
  if (!S) return;
  ctx.putImageData($('showOrig').checked ? S.orig : render(true), 0, 0);
  programarPrevia();
  if (lasso.length) {
    const k = cv.width / cv.getBoundingClientRect().width; ctx.save(); ctx.lineWidth = 2 * k; ctx.strokeStyle = '#ff2d55'; ctx.fillStyle = '#fff';
    ctx.beginPath(); lasso.forEach((p, i) => i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1])); ctx.stroke();
    lasso.forEach((p, i) => { ctx.beginPath(); ctx.arc(p[0], p[1], (i ? 4 : 7) * k, 0, 7); ctx.fillStyle = i ? '#fff' : '#ff2d55'; ctx.fill(); ctx.stroke(); });
    ctx.restore();
  }
}

/* ---------- recorte ---------- */
const tool = () => document.querySelector('input[name=tool]:checked').value;
const lmode = () => document.querySelector('input[name=lmode]:checked').value;
document.querySelectorAll('input[name=tool]').forEach(r => r.onchange = () => {
  const t = tool(); $('lassoBox').style.display = t === 'lasso' ? '' : 'none'; $('wandBox').style.display = t === 'wand' ? '' : 'none'; $('brushBox').style.display = (t === 'erase' || t === 'restore') ? '' : 'none';
  if (t !== 'lasso') lasso = []; schedule();
});
function pushUndo() { S.undo.push(S.mask.slice()); if (S.undo.length > 20) S.undo.shift(); $('btnUndo').disabled = false; }
function undo() { if (S && S.undo.length) { S.mask = S.undo.pop(); $('btnUndo').disabled = !S.undo.length; schedule(); } }
$('btnUndo').onclick = undo;
$('btnReset').onclick = () => { if (!S) return; pushUndo(); S.mask.fill(255); S.cut = false; lasso = []; schedule(); status('Recorte quitado.'); };
function pos(e) { const r = cv.getBoundingClientRect(); return [(e.clientX - r.left) * cv.width / r.width, (e.clientY - r.top) * cv.height / r.height]; }
function closeLasso() {
  if (!S || lasso.length < 3) { status('Pon al menos 3 puntos.'); return; }
  const c = document.createElement('canvas'); c.width = S.w; c.height = S.h; const g = c.getContext('2d'); g.fillStyle = '#fff';
  g.beginPath(); lasso.forEach((p, i) => i ? g.lineTo(p[0], p[1]) : g.moveTo(p[0], p[1])); g.closePath(); g.fill();
  const a = g.getImageData(0, 0, S.w, S.h).data; pushUndo(); const keep = lmode() === 'keep';
  for (let i = 0, p = 3; i < S.mask.length; i++, p += 4) { const f = a[p] / 255; S.mask[i] = Math.round(S.mask[i] * (keep ? f : 1 - f)); }
  S.cut = true; lasso = []; schedule(); status('Recorte aplicado. Puedes retocar con Borrar/Restaurar o pasar a Mejorar.');
}
$('btnClose').onclick = closeLasso; $('btnCancelL').onclick = () => { lasso = []; schedule(); };
window.addEventListener('keydown', e => {
  if (e.target.tagName === 'INPUT' && e.target.type === 'text') return;
  if (e.key === 'Enter' && lasso.length) closeLasso();
  else if (e.key === 'Escape') { lasso = []; schedule(); }
  else if (e.key === 'Backspace' && lasso.length) { lasso.pop(); schedule(); e.preventDefault(); }
  else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') { undo(); e.preventDefault(); }
});
function wand(sx, sy) {
  sx = Math.floor(sx); sy = Math.floor(sy); const { w, h, orig, mask } = S, d = orig.data; if (sx < 0 || sy < 0 || sx >= w || sy >= h) return;
  const sp = (sy * w + sx) * 4, sr = d[sp], sg = d[sp + 1], sb = d[sp + 2], th = +$('tol').value * 4.41, th2 = th * th;
  const match = i => { const p = i * 4, a = d[p] - sr, b = d[p + 1] - sg, c = d[p + 2] - sb; return a * a + b * b + c * c <= th2; };
  pushUndo();
  if (!$('contig').checked) { for (let i = 0; i < mask.length; i++) if (match(i)) mask[i] = 0; S.cut = true; return; }
  const seen = new Uint8Array(w * h), st = [sy * w + sx]; seen[st[0]] = 1;
  while (st.length) { const i = st.pop(); if (!match(i)) continue; mask[i] = 0; const x = i % w, y = (i - x) / w;
    if (x > 0 && !seen[i - 1]) { seen[i - 1] = 1; st.push(i - 1); } if (x < w - 1 && !seen[i + 1]) { seen[i + 1] = 1; st.push(i + 1); }
    if (y > 0 && !seen[i - w]) { seen[i - w] = 1; st.push(i - w); } if (y < h - 1 && !seen[i + w]) { seen[i + w] = 1; st.push(i + w); } }
  S.cut = true;
}
function stamp(cx, cy, val) {
  const { w, h, mask } = S, r = +$('brush').value / 2, r2 = r * r;
  for (let y = Math.max(0, Math.floor(cy - r)); y <= Math.min(h - 1, Math.ceil(cy + r)); y++) for (let x = Math.max(0, Math.floor(cx - r)); x <= Math.min(w - 1, Math.ceil(cx + r)); x++)
    if ((x - cx) * (x - cx) + (y - cy) * (y - cy) <= r2) mask[y * w + x] = val;
  S.cut = true;
}
cv.addEventListener('pointerdown', e => {
  if (!S || $('showOrig').checked) return; const [x, y] = pos(e), t = tool();
  if (t === 'wand') { wand(x, y); schedule(); return; }
  if (t === 'lasso') {
    if (lasso.length >= 3) { const k = cv.getBoundingClientRect().width / cv.width, dx = (x - lasso[0][0]) * k, dy = (y - lasso[0][1]) * k; if (Math.hypot(dx, dy) < 12) { closeLasso(); return; } }
    lasso.push([x, y]); schedule(); return;
  }
  drawing = true; last = [x, y]; cv.setPointerCapture(e.pointerId); pushUndo(); stamp(x, y, t === 'erase' ? 0 : 255); schedule();
});
cv.addEventListener('dblclick', () => { if (tool() === 'lasso' && lasso.length >= 4) { lasso.pop(); closeLasso(); } });
cv.addEventListener('pointermove', e => {
  if (!drawing) return; const [x, y] = pos(e), v = tool() === 'erase' ? 0 : 255, dx = x - last[0], dy = y - last[1], n = Math.max(1, Math.ceil(Math.hypot(dx, dy) / 4));
  for (let k = 1; k <= n; k++) stamp(last[0] + dx * k / n, last[1] + dy * k / n, v); last = [x, y]; schedule();
});
cv.addEventListener('pointerup', () => { drawing = false; });

/* ---------- guardar ---------- */
function buildExport() {
  const full = render(true), c = document.createElement('canvas'); c.width = S.w; c.height = S.h; c.getContext('2d').putImageData(full, 0, 0);
  let x0 = 0, y0 = 0, x1 = S.w, y1 = S.h;
  if ($('trim').checked && S.cut) {
    const a = alphaOf(); let minx = S.w, miny = S.h, maxx = -1, maxy = -1;
    for (let y = 0; y < S.h; y++) for (let x = 0; x < S.w; x++) if (a[y * S.w + x] > 20) { if (x < minx) minx = x; if (x > maxx) maxx = x; if (y < miny) miny = y; if (y > maxy) maxy = y; }
    if (maxx >= 0) { const pad = Math.round(Math.max(maxx - minx, maxy - miny) * 0.03); x0 = Math.max(0, minx - pad); y0 = Math.max(0, miny - pad); x1 = Math.min(S.w, maxx + pad + 1); y1 = Math.min(S.h, maxy + pad + 1); }
  }
  const o = document.createElement('canvas'); o.width = x1 - x0; o.height = y1 - y0; const g = o.getContext('2d'), f = $('fmt').value;
  if (f !== 'png') { g.fillStyle = f === 'jpgwhite' ? '#ffffff' : '#f5f2ec'; g.fillRect(0, 0, o.width, o.height); }
  g.drawImage(c, x0, y0, o.width, o.height, 0, 0, o.width, o.height); return o;
}

function csrfToken() { return document.querySelector('[name=csrfmiddlewaretoken]').value; }

async function enviar(blob, filename, nombre, categoria, reemplazar) {
  const fd = new FormData();
  fd.append('imagen', blob, filename);
  fd.append('nombre', nombre);
  if (!EDIT) fd.append('categoria', categoria);
  ATRIBUTOS.forEach(s => fd.append(s.dataset.atributo, s.value));
  fd.append('color_manual', $('fColorManual').value);
  if (reemplazar) fd.append('reemplazar', '1');
  const r = await fetch(location.pathname, { method: 'POST', body: fd, headers: { 'X-CSRFToken': csrfToken() } });
  let data = {}; try { data = await r.json(); } catch (e) {}
  return { status: r.status, data };
}

$('btnSave').onclick = async () => {
  if (!S) return;
  let cat = '';
  const nombre = $('fname').value.trim();
  if (!nombre) { status('Escribe un nombre para la prenda.'); aviso('Escribe un nombre para la prenda.', 'error'); $('fname').focus(); return; }
  if (!EDIT) {
    cat = $('catSel').value; if (!cat) { status('Elige la categor\u00eda de la prenda.'); aviso('Elige la categor\u00eda de la prenda.', 'error'); $('catSel').focus(); return; }
  }
  const png = $('fmt').value === 'png', filename = 'prenda' + (png ? '.png' : '.jpg');
  const blob = await new Promise(r => buildExport().toBlob(r, png ? 'image/png' : 'image/jpeg', 0.93));
  cargando($('btnSave'), true); status('Guardando...');
  try {
    let res = await enviar(blob, filename, nombre, cat, false);
    if (res.status === 409 && confirm(res.data.error + ' \u00bfReemplazarla?')) res = await enviar(blob, filename, nombre, cat, true);
    if (res.data.ok) sinGuardar = false;
    if (res.data.ok && EDIT) { status('Cambios guardados. Volviendo a Mis prendas...'); permitirSalida(); location.href = EDIT.volver; return; }
    if (res.data.ok) {
      reiniciarFormulario();
      status('\u00ab' + nombre + '\u00bb guardada (' + Math.round(blob.size / 1024) + ' KB). Ya puedes subir otra prenda.');
      aviso('\u00ab' + nombre + '\u00bb se guard\u00f3 correctamente. Ya aparece en el probador.', 'ok');
    } else if (res.status === 409) {
      status('No se guard\u00f3.');
      aviso('No se guard\u00f3: ya existe una prenda con ese nombre.', 'info');
    } else {
      const motivo = res.data.error || 'el servidor respondi\u00f3 con el error ' + res.status;
      status('Error: ' + motivo);
      aviso('No se pudo guardar: ' + motivo, 'error');
    }
  } catch (e) {
    status('Error al guardar: ' + e.message);
    aviso('No se pudo guardar: ' + e.message, 'error');
  }
  cargando($('btnSave'), false);
  actualizarGuardar();
};
/* ---------- Después de guardar una prenda nueva: dejar todo listo para la siguiente ---------- */
function reiniciarFormulario() {
  S = null; lasso = []; drawing = false;
  cv.style.display = 'none';
  $('empty').style.display = '';
  $('previa').hidden = true;
  $('previaColores').innerHTML = '';
  $('tonoAuto').style.removeProperty('--color');
  ['btnEnh', 'btnNoEnh', 'btnReset', 'btnUndo'].forEach(id => { $(id).disabled = true; });
  SL.forEach(([k, v]) => { $(k).value = $(k).defaultValue; $(v).textContent = $(k).value; });
  $('showOrig').checked = false;
  $('fname').value = '';
  $('catSel').value = '';
  ATRIBUTOS.forEach(s => {
    s.selectedIndex = Math.max(0, [...s.options].findIndex(o => o.defaultSelected));
    delete s.dataset.manual;
  });
  $('fColorManual').value = '';
  marcarColor();
  clearTimeout(previaTimer);
  clearTimeout(sugerirTimer);
  abrirPaso('paso1');
  sinGuardar = false;
}
/* ---------- modo edición: carga la foto guardada ---------- */
if (EDIT) {
  fetch(EDIT.url).then(r => { if (!r.ok) throw new Error(r.status); return r.blob(); })
    .then(b => loadFile(new File([b], EDIT.nombre, { type: b.type }), true))
    .catch(() => status('No se pudo cargar la foto de la prenda.'));
}

/* ---------- Guardar: solo con foto, nombre y categoría ---------- */
function actualizarGuardar() {
  const faltan = [];
  if (!S) faltan.push('una foto');
  if (!$('fname').value.trim()) faltan.push('el nombre');
  if (!EDIT && !$('catSel').value) faltan.push('la categoría');
  const btn = $('btnSave');
  if (btn.classList.contains('cargando')) return;
  btn.disabled = faltan.length > 0;
  btn.title = faltan.length ? 'Falta ' + faltan.join(', ').replace(/, ([^,]*)$/, ' y $1') : '';
}
$('fname').addEventListener('input', () => {
  actualizarGuardar();
  if (EDIT && $('fname').value.trim() !== EDIT.nombre) sinGuardar = true;  // cambiar el nombre es un cambio pendiente
});
if (!EDIT) $('catSel').addEventListener('change', actualizarGuardar);
actualizarGuardar();

/* ---------- Datos para combinar: formalidad, estampado y abrigo ---------- */
const ATRIBUTOS = [...document.querySelectorAll('select[data-atributo]')];
// Cambiar un dato a mano cuenta como cambio pendiente y detiene la sugerencia automática de ese dato.
ATRIBUTOS.forEach(s => s.addEventListener('change', () => { s.dataset.manual = '1'; sinGuardar = true; }));
/* Color de la prenda: '' = automático (el de la foto) o un #rrggbb elegido. */
const TONOS = [...document.querySelectorAll('#tonos .tono')];
function marcarColor() {
  const v = $('fColorManual').value;
  TONOS.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.hex === v)));
  if (v) $('fColorOtro').value = v;
}
function elegirColor(hex) {
  $('fColorManual').value = hex;
  marcarColor();
  sinGuardar = true;
}
TONOS.forEach(b => b.addEventListener('click', () => elegirColor(b.dataset.hex)));
$('fColorOtro').addEventListener('input', e => elegirColor(e.target.value));
marcarColor();
const SUGERIR_EL = document.getElementById('sugerir');
let sugerirTimer = 0;
function pedirSugerencia() {
  clearTimeout(sugerirTimer);
  sugerirTimer = setTimeout(async () => {
    const nombre = $('fname').value.trim(), cat = $('catSel').value;
    if (!nombre && !cat) return;
    try {
      const r = await fetch(SUGERIR_EL.dataset.url + '?' + new URLSearchParams({ nombre, categoria: cat }));
      if (!r.ok) return;
      const sug = await r.json();
      ATRIBUTOS.forEach(s => { if (!s.dataset.manual && sug[s.dataset.atributo]) s.value = sug[s.dataset.atributo]; });
    } catch (e) { /* sin sugerencia: quedan los valores actuales */ }
  }, 300);
}
if (SUGERIR_EL) {
  $('fname').addEventListener('input', pedirSugerencia);
  $('catSel').addEventListener('change', pedirSugerencia);
}
/* ---------- Pasos plegables: solo uno abierto a la vez ---------- */
const PASOS = [...document.querySelectorAll('details.paso')];
function abrirPaso(id) {
  PASOS.forEach(d => { d.open = d.id === id; });
}
PASOS.forEach(d => d.addEventListener('toggle', () => {
  if (d.open) PASOS.forEach(o => { if (o !== d) o.open = false; });
}));
document.querySelectorAll('button.siguiente').forEach(b => {
  b.onclick = () => { abrirPaso(b.dataset.abrir); $(b.dataset.abrir).scrollIntoView({ block: 'nearest', behavior: 'smooth' }); };
});

/* ---------- Vista previa "Así se verá" ---------- */
// Usa el mismo resultado que se guardaría (buildExport) y lo muestra como en el panel del
// probador (casilla 3:4 que se llena) y como en la imagen del outfit (foto completa sobre blanco).
let previaTimer = 0;
function programarPrevia() {
  clearTimeout(previaTimer);
  previaTimer = setTimeout(dibujarPrevia, 350);
}
function dibujarPrevia() {
  if (!S || $('showOrig').checked) return;
  const img = buildExport();
  const panel = $('previaPanel'), gp = panel.getContext('2d');
  gp.fillStyle = '#efeae0'; gp.fillRect(0, 0, panel.width, panel.height);
  const sc = Math.max(panel.width / img.width, panel.height / img.height);
  gp.drawImage(img, (panel.width - img.width * sc) / 2, (panel.height - img.height * sc) / 2, img.width * sc, img.height * sc);
  const out = $('previaOutfit'), go = out.getContext('2d');
  go.fillStyle = '#fff'; go.fillRect(0, 0, out.width, out.height);
  const s2 = Math.min(out.width / img.width, out.height / img.height);
  go.drawImage(img, (out.width - img.width * s2) / 2, (out.height - img.height * s2) / 2, img.width * s2, img.height * s2);
  pintarColores(coloresAprox(img));
}
// Aproximación en el navegador de probador/colores.py: si hay transparencia usa solo la prenda;
// si no, la zona central. Al guardar, el servidor calcula los colores definitivos.
function coloresAprox(img) {
  const k = Math.min(1, 120 / Math.max(img.width, img.height));
  const w = Math.max(1, Math.round(img.width * k)), h = Math.max(1, Math.round(img.height * k));
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  const g = c.getContext('2d', { willReadFrequently: true }); g.drawImage(img, 0, 0, w, h);
  const d = g.getImageData(0, 0, w, h).data;
  let transparente = false;
  for (let p = 3; p < d.length; p += 4) if (d[p] < 250) { transparente = true; break; }
  const x0 = transparente ? 0 : Math.floor(w * .2), x1 = transparente ? w : Math.ceil(w * .8);
  const y0 = transparente ? 0 : Math.floor(h * .15), y1 = transparente ? h : Math.ceil(h * .85);
  const cubetas = new Map();
  let total = 0;
  for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) {
    const p = (y * w + x) * 4;
    if (transparente && d[p + 3] <= 128) continue;
    const clave = (d[p] >> 4) << 8 | (d[p + 1] >> 4) << 4 | (d[p + 2] >> 4);
    const b = cubetas.get(clave) || [0, 0, 0, 0];
    b[0] += d[p]; b[1] += d[p + 1]; b[2] += d[p + 2]; b[3]++;
    cubetas.set(clave, b); total++;
  }
  if (total < 10) return [];
  // Los más presentes primero, saltando los casi iguales a uno ya elegido (como paleta_outfit en colores.py).
  const elegidos = [];
  for (const [r, g2, b, n] of [...cubetas.values()].sort((a, b) => b[3] - a[3])) {
    const c = [r / n, g2 / n, b / n];
    if (elegidos.some(e => Math.hypot(e[0] - c[0], e[1] - c[1], e[2] - c[2]) < 40)) continue;
    elegidos.push(c);
    if (elegidos.length === 3) break;
  }
  return elegidos.map(c => '#' + c.map(v => Math.round(v).toString(16).padStart(2, '0')).join(''));
}
function pintarColores(colores) {
  // En modo edición la muestra «Automático» es el color que ya calculó el servidor.
  if (!EDIT && colores[0]) $('tonoAuto').style.setProperty('--color', colores[0]);
  const ul = $('previaColores');
  ul.innerHTML = '';
  colores.forEach(hex => {
    const li = document.createElement('li');
    li.style.setProperty('--color', hex);
    li.title = hex + ' (aprox.)';
    ul.appendChild(li);
  });
}
['fmt', 'trim'].forEach(id => $(id).addEventListener('change', programarPrevia));