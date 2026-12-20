/* Muestra un outfit en grande dentro de la misma pestaña. Se cierra con ×, Esc o clic fuera de la imagen. */
const visor = document.getElementById('visor');
const visorImg = document.getElementById('visorImg');
const visorFecha = document.getElementById('visorFecha');
document.querySelectorAll('.ver-outfit').forEach(a => {
  a.addEventListener('click', e => {
    e.preventDefault();
    visorImg.src = a.href;
    visorImg.alt = a.getAttribute('aria-label') || '';
    visorFecha.textContent = a.dataset.fecha || '';
    visor.showModal();
  });
});
document.getElementById('btnCerrarVisor').onclick = () => visor.close();
// Un clic en el fondo oscuro (fuera de la imagen) cierra el visor.
visor.addEventListener('click', e => { if (e.target === visor) visor.close(); });
visor.addEventListener('close', () => { visorImg.removeAttribute('src'); });
