/* Pantalla Ocasiones y climas: renombrar en la misma fila y texto del modal de eliminar. */
document.querySelectorAll('.lista li').forEach(li => {
  const ver = li.querySelector('.ver'), form = li.querySelector('.renombrar');
  if (!ver || !form) return;
  const input = form.querySelector('input[name=nombre]'), original = input.value;
  const abrir = abierto => {
    ver.hidden = abierto;
    form.hidden = !abierto;
    if (abierto) { input.focus(); input.select(); } else input.value = original;
  };
  li.querySelector('.btn-renombrar').onclick = () => abrir(true);
  li.querySelector('.btn-cancelar').onclick = () => abrir(false);
  input.addEventListener('keydown', e => { if (e.key === 'Escape') abrir(false); });
});

// El modal de eliminar (eliminar.js) se abre en el submit; aquí solo ajustamos su texto antes.
document.querySelectorAll('.form-eliminar').forEach(f => {
  f.addEventListener('submit', () => {
    const usos = +f.dataset.usos;
    document.getElementById('dlgElimTitulo').textContent = '¿Eliminar «' + f.dataset.nombre + '»?';
    document.getElementById('dlgElimTexto').textContent = usos
      ? 'Se usa en ' + (usos === 1 ? '1 outfit, que quedará' : usos + ' outfits, que quedarán') + ' como «sin especificar». No se puede deshacer.'
      : 'No se usa en ningún outfit. No se puede deshacer.';
  }, true);
});
