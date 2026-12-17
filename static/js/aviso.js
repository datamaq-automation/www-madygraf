/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Aviso de reconstrucción: banda no modal arriba. Se muestra hasta que el visitante la cierra en esta visita.
 * No bloquea ni oscurece la página (sin inert, sin captura de foco). Escape la cierra si el foco está en ella.
 * Sin script, la banda queda oculta (atributo hidden en la plantilla).
 * Sin almacenamiento del navegador, el aviso igual funciona; aparece otra vez en la próxima página.
 */
(function () {
  "use strict";

  var CLAVE = "madygraf-aviso-reconstruccion";
  var ACEPTADO = "1";

  function obtenerAlmacenamiento(ventana) {
    try {
      return ventana.sessionStorage;
    } catch (error) {
      return null;
    }
  }

  function yaAceptado(almacenamiento) {
    try {
      return almacenamiento !== null && almacenamiento.getItem(CLAVE) === ACEPTADO;
    } catch (error) {
      return false;
    }
  }

  function recordarAceptacion(almacenamiento) {
    try {
      almacenamiento.setItem(CLAVE, ACEPTADO);
    } catch (error) {
      // Sin almacenamiento no se guarda la decisión: el aviso vuelve a aparecer.
    }
  }

  function iniciar(documento, ventana) {
    var aviso = documento.getElementById("aviso-reconstruccion");
    if (!aviso) {
      return;
    }
    var almacenamiento = obtenerAlmacenamiento(ventana);
    if (yaAceptado(almacenamiento)) {
      return;
    }

    var boton = aviso.querySelector("[data-aviso-aceptar]");

    function cerrar() {
      recordarAceptacion(almacenamiento);
      aviso.hidden = true;
      boton.removeEventListener("click", cerrar);
      aviso.removeEventListener("keydown", alTeclear);
    }

    function alTeclear(evento) {
      if (evento.key === "Escape") {
        cerrar();
      }
    }

    aviso.hidden = false;
    boton.addEventListener("click", cerrar);
    aviso.addEventListener("keydown", alTeclear);
  }

  if (typeof window !== "undefined") {
    iniciar(document, window);
  }

  if (typeof module !== "undefined") {
    module.exports = { iniciar: iniciar, CLAVE: CLAVE };
  }
})();
