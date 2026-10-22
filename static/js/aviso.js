/* Aviso de reconstrucción: se muestra hasta que el visitante lo acepta en esta visita.
 * Sin script, el diálogo queda oculto (atributo hidden en la plantilla).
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
    var inertes = [];
    for (var i = 0; i < documento.body.children.length; i++) {
      if (documento.body.children[i] !== aviso) {
        inertes.push(documento.body.children[i]);
      }
    }

    function cerrar() {
      recordarAceptacion(almacenamiento);
      aviso.hidden = true;
      for (var j = 0; j < inertes.length; j++) {
        inertes[j].removeAttribute("inert");
      }
      documento.body.classList.remove("aviso-abierto");
      boton.removeEventListener("click", cerrar);
      aviso.removeEventListener("keydown", alTeclear);
    }

    // Mientras está abierto, el foco no sale del diálogo: el botón es lo único enfocable.
    function alTeclear(evento) {
      if (evento.key === "Escape") {
        evento.preventDefault();
        cerrar();
      } else if (evento.key === "Tab") {
        evento.preventDefault();
        boton.focus();
      }
    }

    aviso.hidden = false;
    for (var k = 0; k < inertes.length; k++) {
      inertes[k].setAttribute("inert", "");
    }
    documento.body.classList.add("aviso-abierto");
    boton.addEventListener("click", cerrar);
    aviso.addEventListener("keydown", alTeclear);
    boton.focus();
  }

  if (typeof window !== "undefined") {
    iniciar(document, window);
  }

  if (typeof module !== "undefined") {
    module.exports = { iniciar: iniciar, CLAVE: CLAVE };
  }
})();
