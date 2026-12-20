/* Oculta los avisos de éxito (.aviso) pasados unos segundos. */
const TIEMPO_AVISO = 4000;
document.querySelectorAll('.aviso').forEach(el => {
  setTimeout(() => {
    el.classList.add('oculto');
    el.addEventListener('transitionend', () => el.remove(), { once: true });
  }, TIEMPO_AVISO);
});
