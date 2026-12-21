/* Muestra un outfit en grande dentro de la misma pestaña.
   Se cierra con ×, Esc o clic fuera de la imagen; ← y → (o las flechas en pantalla) pasan al anterior o siguiente. */
const visor = document.getElementById('visor');
const visorImg = document.getElementById('visorImg');
const visorFecha = document.getElementById('visorFecha');
const btnAnt = document.getElementById('btnVisorAnt');
const btnSig = document.getElementById('btnVisorSig');
const enlaces = [...document.querySelectorAll('.ver-outfit')];
let actual = -1;

function mostrar(i) {
  if (i < 0 || i >= enlaces.length) return;
  actual = i;
  const a = enlaces[i];
  visorImg.src = a.href;
  visorImg.alt = a.getAttribute('aria-label') || '';
  visorFecha.textContent = a.dataset.fecha + (enlaces.length > 1 ? '  ·  ' + (i + 1) + ' de ' + enlaces.length : '');
  btnAnt.disabled = i === 0;
  btnSig.disabled = i === enlaces.length - 1;
  const unico = enlaces.length < 2;
  btnAnt.hidden = unico;
  btnSig.hidden = unico;
}

enlaces.forEach((a, i) => {
  a.addEventListener('click', e => {
    e.preventDefault();
    mostrar(i);
    visor.showModal();
  });
});
btnAnt.onclick = () => mostrar(actual - 1);
btnSig.onclick = () => mostrar(actual + 1);
visor.addEventListener('keydown', e => {
  if (e.key === 'ArrowLeft') { e.preventDefault(); mostrar(actual - 1); }
  else if (e.key === 'ArrowRight') { e.preventDefault(); mostrar(actual + 1); }
});
document.getElementById('btnCerrarVisor').onclick = () => visor.close();
// Un clic en el fondo oscuro (fuera de la imagen) cierra el visor.
visor.addEventListener('click', e => { if (e.target === visor) visor.close(); });
visor.addEventListener('close', () => {
  visorImg.removeAttribute('src');
  // Devuelve el foco a la tarjeta que se estaba viendo.
  if (enlaces[actual]) enlaces[actual].focus();
});
