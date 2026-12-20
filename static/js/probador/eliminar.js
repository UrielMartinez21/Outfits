/* Confirmación de eliminación con modal (galería de outfits y de prendas). */
const dlg = document.getElementById('dlgEliminar');
let formPendiente = null;
document.querySelectorAll('.form-eliminar').forEach(f => {
  f.addEventListener('submit', e => {
    e.preventDefault();
    formPendiente = f;
    dlg.showModal();
  });
});
document.getElementById('btnElimCancelar').onclick = () => dlg.close();
document.getElementById('btnElimConfirmar').onclick = () => {
  const f = formPendiente;
  dlg.close();
  if (f) f.submit();
};
dlg.addEventListener('close', () => { formPendiente = null; });
