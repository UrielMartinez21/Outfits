/* Estado y UI del probador. Depende de: config.js, avisos.js, render.js */

const sel = new Set();
const imgs = {};

const $ = id => document.getElementById(id);
const itemsOf = catId => ITEMS.filter(i => i.cat === catId);

function chosen() {
  const out = [];
  CATS.forEach(c => itemsOf(c.id).filter(i => sel.has(i.id)).forEach(i => out.push(i)));
  return out;
}

// Las imágenes del lienzo se cargan al elegir la prenda (mismo origen, así toDataURL funciona).
function ensureImage(it) {
  if (imgs[it.id]) return;
  const im = new Image();
  im.onload = draw;
  im.src = it.img;
  imgs[it.id] = im;
}

function buildPanel() {
  const catsEl = $('cats');
  CATS.forEach(c => {
    const items = itemsOf(c.id);
    const h = document.createElement('h2');
    h.innerHTML = '<span></span><span class="count" data-cat="' + c.id + '">' + items.length + '</span>';
    h.firstChild.textContent = c.label;
    h.dataset.seccion = c.id;
    catsEl.appendChild(h);

    const g = document.createElement('div');
    g.className = 'grid';
    g.dataset.seccion = c.id;
    catsEl.appendChild(g);

    items.forEach(it => {
      const d = document.createElement('div');
      d.className = 'item';
      d.dataset.id = it.id;
      d.dataset.busqueda = normalizar(it.name + ' ' + c.label);
      d.innerHTML = '<img src="' + it.img + '" alt="" loading="lazy" decoding="async"><span></span>';
      d.querySelector('span').textContent = it.name;
      d.tabIndex = 0;
      d.setAttribute('role', 'button');
      d.title = it.name;
      if (esOlvidada(it, CATALOGO.historial)) {
        d.classList.add('olvidada');
        d.title = it.name + ' · la usaste por última vez ' + textoHace(it.sin_usar);
      }
      d.onclick = () => toggle(it, c);
      d.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); toggle(it, c); } };
      g.appendChild(d);
    });
  });
}

function toggle(it, c) {
  if (sel.has(it.id)) sel.delete(it.id);
  else {
    if (c.single) itemsOf(c.id).forEach(i => sel.delete(i.id));
    sel.add(it.id);
    ensureImage(it);
  }
  refresh();
}

function updateCounters() {
  CATS.forEach(c => {
    const tot = itemsOf(c.id).length;
    const n = itemsOf(c.id).filter(i => sel.has(i.id)).length;
    const el = document.querySelector('.count[data-cat="' + c.id + '"]');
    el.textContent = n ? n + ' / ' + tot : tot;
    el.classList.toggle('on', n > 0);
  });
  $('total').textContent = sel.size ? sel.size + (sel.size === 1 ? ' prenda' : ' prendas') : '';
}

function renderChips() {
  const el = $('chips');
  el.innerHTML = '';
  chosen().forEach(it => {
    const c = document.createElement('div');
    c.className = 'chip';
    c.tabIndex = 0;
    c.setAttribute('role', 'button');
    c.title = 'Quitar ' + it.name;
    const img = document.createElement('img');
    img.src = it.img;
    img.alt = '';
    const t = document.createElement('span');
    t.textContent = it.name;
    const x = document.createElement('i');
    x.textContent = '\u00d7';
    c.append(img, t, x);
    const quitar = () => { sel.delete(it.id); refresh(); };
    c.onclick = quitar;
    c.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); quitar(); } };
    el.appendChild(c);
  });
}

let toastTimer;
function toast(msg) {
  const t = $('toast');
  t.textContent = msg;
  t.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.classList.remove('show'), 2200);
}

function refresh() {
  document.querySelectorAll('.item').forEach(e => e.classList.toggle('sel', sel.has(e.dataset.id)));
  updateCounters();
  renderChips();
  draw();
  renderPuntaje();
  renderRecordatorios();
  renderAvisos();
  renderSugerencias();
}

function draw() {
  const list = chosen(), cv = $('cv');
  $('empty').style.display = list.length ? 'none' : 'flex';
  cv.style.display = list.length ? 'block' : 'none';
  $('btnSave').disabled = !list.length;
  if (list.length) drawOutfit(cv, list, imgs);
}

function renderAvisos() {
  const el = $('avisos');
  el.innerHTML = '';
  if (!sel.size) return;
  const w = calcularAvisos(sel, chosen());
  if (!w.length) {
    el.innerHTML = '<div class="ok"><span>Sin avisos de combinaci\u00f3n.</span></div>';
    return;
  }
  w.forEach(t => {
    const d = document.createElement('div');
    d.className = 'warn';
    const s = document.createElement('span');
    s.textContent = t;
    d.appendChild(s);
    el.appendChild(d);
  });
}

// Nota del outfit (0 a 100) con una explicación de lo que funciona.
function renderPuntaje() {
  const el = $('puntaje');
  el.innerHTML = '';
  el.className = '';
  const list = chosen();
  if (!list.length) return;
  const ev = evaluarOutfit(list);
  el.className = 'nivel-' + ev.nivel;
  const nota = document.createElement('div');
  nota.className = 'nota';
  const num = document.createElement('b');
  num.textContent = ev.puntaje;
  const de = document.createElement('small');
  de.textContent = 'de 100';
  const barra = document.createElement('div');
  barra.className = 'barra';
  const relleno = document.createElement('i');
  relleno.style.width = ev.puntaje + '%';
  barra.appendChild(relleno);
  nota.append(num, de, barra);
  const texto = document.createElement('div');
  texto.className = 'explicacion';
  const v = document.createElement('strong');
  v.textContent = ev.veredicto;
  texto.appendChild(v);
  if (ev.aciertos.length) {
    const ul = document.createElement('ul');
    ev.aciertos.forEach(t => {
      const li = document.createElement('li');
      li.textContent = t;
      ul.appendChild(li);
    });
    texto.appendChild(ul);
  }
  el.append(nota, texto);
}
// Rotación: avisa si el outfit se repite esta semana y recuerda prendas que llevaban tiempo sin usarse.
function renderRecordatorios() {
  const el = $('recordatorios');
  el.innerHTML = '';
  // Al editar un outfit guardado, sus propios usos no cuentan como repetición.
  const usos = EDIT ? [] : CATALOGO.usos_recientes;
  recordatoriosDeRotacion(chosen(), usos, CATALOGO.historial).forEach(r => {
    const d = document.createElement('div');
    d.className = r.tipo === 'repetido' ? 'warn' : 'ok';
    const s = document.createElement('span');
    s.textContent = r.texto;
    d.appendChild(s);
    el.appendChild(d);
  });
}
// «Completa tu outfit»: prendas que faltan, ordenadas de la que mejor combina a la que peor.
function renderSugerencias() {
  const el = $('sugerencias');
  el.innerHTML = '';
  sugerirParaCompletar(chosen(), ITEMS).forEach(({ cat, opciones }) => {
    const c = CATS.find(x => x.id === cat);
    const grupo = document.createElement('div');
    grupo.className = 'sug-grupo';
    const h = document.createElement('h3');
    h.textContent = cat === 'capa' ? 'Añade una capa (opcional)' : 'Elige ' + (cat === 'pantalon' ? 'un pantalón' : 'el calzado');
    const fila = document.createElement('div');
    fila.className = 'sug-fila';
    opciones.forEach(o => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'sug-card ' + (o.avisos.length ? 'con-avisos' : 'combina');
      b.title = o.motivo;
      const img = document.createElement('img');
      img.src = o.item.img;
      img.alt = '';
      img.loading = 'lazy';
      const nombre = document.createElement('span');
      nombre.className = 'sug-nombre';
      nombre.textContent = o.item.name;
      const nota = document.createElement('span');
      nota.className = 'sug-nota';
      nota.textContent = o.avisos.length ? o.avisos.length + (o.avisos.length === 1 ? ' aviso' : ' avisos') : 'Combina bien';
      const motivo = document.createElement('span');
      motivo.className = 'sug-motivo';
      motivo.textContent = o.motivo;
      b.append(img, nombre, nota, motivo);
      b.onclick = () => toggle(o.item, c);
      fila.appendChild(b);
    });
    grupo.append(h, fila);
    el.appendChild(grupo);
  });
}
function csrfToken() { return document.querySelector('[name=csrfmiddlewaretoken]').value; }
function canvasBlob(cv) {
  return new Promise(resolve => cv.toBlob(resolve, 'image/jpeg', 0.92));
}
// nuevo=true crea otro outfit; en modo edición, nuevo=false reemplaza el original.
async function saveImage(nuevo = true) {
  const btn = $('btnSave');
  cargando(btn, true);
  try {
    // Redibuja y comprueba el lienzo antes de subirlo: si el dibujo falla, el canvas
    // se queda en su tamaño por defecto (300x150, transparente) y se guardaría negro.
    const cv = $('cv'), list = chosen();
    if (!list.every(it => imgs[it.id] && imgs[it.id].complete && imgs[it.id].naturalWidth)) {
      throw new Error('Espera a que carguen todas las fotos e inténtalo de nuevo.');
    }
    drawOutfit(cv, list, imgs);
    if (cv.width < CANVAS.minWidth) throw new Error('No se pudo dibujar el outfit. Recarga la página (Ctrl + F5).');
    const blob = await canvasBlob(cv);
    if (!blob) throw new Error('No se pudo generar la imagen.');
    const fd = new FormData();
    fd.append('imagen', blob, 'outfit.jpg');
    fd.append('ocasion', $('selOcasion').value);
    fd.append('clima', $('selClima').value);
    chosen().forEach(it => fd.append('prendas', it.id));
    if (EDIT && nuevo) fd.append('desde_edicion', '1');
    const url = EDIT && !nuevo ? EDIT.url : GUARDAR_URL;
    const r = await fetch(url, { method: 'POST', body: fd, headers: { 'X-CSRFToken': csrfToken() } });
    let data = {};
    try { data = await r.json(); } catch (e) {}
    if (!r.ok || !data.ok) throw new Error(data.error || 'No se pudo guardar el outfit.');
    if (EDIT) { permitirSalida(); location.href = EDIT.volver; return; } // el aviso se muestra en Mis outfits
    sel.clear();
    $('selOcasion').value = '';
    $('selClima').value = '';
    refresh();
    toast('Outfit guardado en Mis outfits');
  } catch (e) {
    toast(e.message);
  } finally {
    cargando(btn, false);
    btn.disabled = !chosen().length;
  }
}
$('btnClear').onclick = () => { sel.clear(); refresh(); toast('Outfit limpio'); };
const dlg = $('dlgGuardar');
$('btnSave').onclick = () => dlg.showModal();
$('btnCancelar').onclick = () => dlg.close();
$('frmGuardar').onsubmit = e => { e.preventDefault(); dlg.close(); saveImage(!EDIT); };
if (EDIT) $('btnComoNuevo').onclick = () => { dlg.close(); saveImage(true); };

/* ---------- Buscador del panel ---------- */
// Cada palabra debe aparecer en el nombre o la categoría: "camisa azul" encuentra "Camisa cuadros azul marino".
function filtrarPrendas() {
  const palabras = normalizar($('buscar').value).split(/\s+/).filter(Boolean);
  let total = 0;
  document.querySelectorAll('#cats .grid').forEach(g => {
    let visibles = 0;
    g.querySelectorAll('.item').forEach(d => {
      const ok = palabras.every(p => d.dataset.busqueda.includes(p));
      d.classList.toggle('oculto-busqueda', !ok);
      if (ok) visibles++;
    });
    g.classList.toggle('oculto-busqueda', !visibles);
    document.querySelector('#cats h2[data-seccion="' + g.dataset.seccion + '"]').classList.toggle('oculto-busqueda', !visibles);
    total += visibles;
  });
  $('sinResultados').hidden = total > 0;
}
$('buscar').addEventListener('input', filtrarPrendas);
$('buscar').addEventListener('keydown', e => { if (e.key === 'Escape' && e.target.value) { e.target.value = ''; filtrarPrendas(); } });

/* ---------- Aviso al salir con cambios sin guardar ---------- */
// Al crear: hay algo pendiente si elegiste prendas. Al editar: si cambiaste prendas, ocasión o clima.
const estadoActual = () => JSON.stringify([[...sel].sort(), $('selOcasion').value, $('selClima').value]);
let estadoInicial = null;
const permitirSalida = avisarAlSalir(() => EDIT ? estadoActual() !== estadoInicial : sel.size > 0);

buildPanel();
// Modo edición: arranca con las prendas, ocasión y clima del outfit.
if (EDIT) {
  const ids = new Set(ITEMS.map(i => i.id));
  const faltan = EDIT.prendas.filter(id => !ids.has(id)).length;
  EDIT.prendas.filter(id => ids.has(id)).forEach(id => { sel.add(id); ensureImage(ITEMS.find(i => i.id === id)); });
  $('selOcasion').value = EDIT.ocasion;
  $('selClima').value = EDIT.clima;
  if (faltan) toast(faltan === 1 ? 'Una prenda de este outfit ya no existe.' : faltan + ' prendas de este outfit ya no existen.');
  estadoInicial = estadoActual();
}
refresh();
