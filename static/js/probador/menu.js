/* Menú desplegable de navegación. Se cierra al elegir fuera, con Esc o al volver a pulsar ☰. */
const btnMenu = document.getElementById('btnMenu');
const menuNav = document.getElementById('menuNav');
function setMenu(abierto) {
  menuNav.classList.toggle('abierto', abierto);
  btnMenu.setAttribute('aria-expanded', abierto);
  btnMenu.setAttribute('aria-label', abierto ? 'Cerrar menú' : 'Abrir menú');
}
btnMenu.addEventListener('click', e => { e.stopPropagation(); setMenu(!menuNav.classList.contains('abierto')); });
document.addEventListener('click', e => { if (!menuNav.contains(e.target)) setMenu(false); });
document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && menuNav.classList.contains('abierto')) { setMenu(false); btnMenu.focus(); }
});
