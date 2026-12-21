/* Utilidades compartidas por todas las pantallas. Se carga desde base.html antes que los demás scripts. */

/** Pone un botón en estado "cargando" (spinner + texto) o lo regresa a su estado normal. */
function cargando(btn, activo, texto = 'Guardando…') {
  if (!btn) return;
  if (activo) {
    if (!btn.dataset.textoOriginal) btn.dataset.textoOriginal = btn.textContent;
    btn.textContent = texto;
    btn.classList.add('cargando');
    btn.disabled = true;
    btn.setAttribute('aria-busy', 'true');
  } else {
    if (btn.dataset.textoOriginal) btn.textContent = btn.dataset.textoOriginal;
    delete btn.dataset.textoOriginal;
    btn.classList.remove('cargando');
    btn.removeAttribute('aria-busy');
  }
}

/**
 * Pregunta antes de salir de la página si hay cambios sin guardar.
 * `haySinGuardar` es una función que devuelve true cuando hay algo pendiente.
 * Devuelve `permitirSalida()`, para no preguntar al navegar después de guardar.
 */
function avisarAlSalir(haySinGuardar) {
  let permitir = false;
  window.addEventListener('beforeunload', e => {
    if (permitir || !haySinGuardar()) return;
    e.preventDefault();
    e.returnValue = ''; // necesario en algunos navegadores para mostrar el aviso
  });
  return () => { permitir = true; };
}

/** Quita acentos y pasa a minúsculas, para buscar "sueter" y encontrar "Suéter". */
function normalizar(texto) {
  return texto.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
}
