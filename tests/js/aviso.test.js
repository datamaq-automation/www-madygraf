/* SPDX-License-Identifier: AGPL-3.0-or-later */
// Comportamiento de static/js/aviso.js con un DOM mínimo. Se corre con `node --test tests/js/`.
const test = require("node:test");
const assert = require("node:assert/strict");
const { iniciar, CLAVE } = require("../../static/js/aviso.js");

class Nodo {
  constructor() {
    this.attrs = {};
    this.hidden = false;
    this.foco = false;
    this.escuchas = {};
    this.clases = new Set();
  }
  setAttribute(nombre, valor) {
    this.attrs[nombre] = String(valor);
  }
  removeAttribute(nombre) {
    delete this.attrs[nombre];
  }
  hasAttribute(nombre) {
    return nombre in this.attrs;
  }
  addEventListener(tipo, funcion) {
    (this.escuchas[tipo] ||= []).push(funcion);
  }
  removeEventListener(tipo, funcion) {
    this.escuchas[tipo] = (this.escuchas[tipo] || []).filter((f) => f !== funcion);
  }
  disparar(tipo, datos = {}) {
    const evento = { prevented: false, preventDefault() { this.prevented = true; }, ...datos };
    for (const funcion of [...(this.escuchas[tipo] || [])]) funcion(evento);
    return evento;
  }
  focus() {
    this.foco = true;
  }
  get classList() {
    const clases = this.clases;
    return {
      add: (c) => clases.add(c),
      remove: (c) => clases.delete(c),
      contains: (c) => clases.has(c),
    };
  }
}

function documentoConAviso() {
  const boton = new Nodo();
  const aviso = new Nodo();
  aviso.hidden = true;
  aviso.querySelector = () => boton;
  const cabecera = new Nodo();
  const contenido = new Nodo();
  const script = new Nodo();
  const body = new Nodo();
  body.children = [aviso, cabecera, contenido, script];
  return {
    body,
    aviso,
    boton,
    cabecera,
    contenido,
    getElementById: (id) => (id === "aviso-reconstruccion" ? aviso : null),
  };
}

function almacenamientoEn(datos = {}) {
  return {
    datos,
    getItem: (clave) => (clave in datos ? datos[clave] : null),
    setItem: (clave, valor) => {
      datos[clave] = String(valor);
    },
  };
}

function almacenamientoRoto() {
  const error = () => {
    throw new Error("sin almacenamiento");
  };
  return { getItem: error, setItem: error };
}

test("sin decisión guardada, la banda aparece y no bloquea nada: sin inert, sin robar el foco, sin clase en el body", () => {
  const doc = documentoConAviso();
  iniciar(doc, { sessionStorage: almacenamientoEn() });

  assert.equal(doc.aviso.hidden, false);
  assert.equal(doc.boton.foco, false);
  assert.equal(doc.body.classList.contains("aviso-abierto"), false);
  for (const nodo of [doc.cabecera, doc.contenido, doc.aviso, doc.body]) {
    assert.equal(nodo.hasAttribute("inert"), false);
  }
});

test("con decisión guardada, la banda no aparece", () => {
  const doc = documentoConAviso();
  iniciar(doc, { sessionStorage: almacenamientoEn({ [CLAVE]: "1" }) });

  assert.equal(doc.aviso.hidden, true);
  assert.equal(doc.boton.foco, false);
});

test("cerrar con el botón oculta la banda y guarda la decisión", () => {
  const doc = documentoConAviso();
  const almacen = almacenamientoEn();
  iniciar(doc, { sessionStorage: almacen });

  doc.boton.disparar("click");

  assert.equal(almacen.datos[CLAVE], "1");
  assert.equal(doc.aviso.hidden, true);
  assert.equal(doc.cabecera.hasAttribute("inert"), false);
});

test("después de cerrar, otra carga de la página en la misma visita no vuelve a mostrarla", () => {
  const almacen = almacenamientoEn();
  const primera = documentoConAviso();
  iniciar(primera, { sessionStorage: almacen });
  primera.boton.disparar("click");

  const segunda = documentoConAviso();
  iniciar(segunda, { sessionStorage: almacen });

  assert.equal(segunda.aviso.hidden, true);
});

test("Escape con el foco en la banda la cierra y guarda la decisión", () => {
  const doc = documentoConAviso();
  const almacen = almacenamientoEn();
  iniciar(doc, { sessionStorage: almacen });

  doc.aviso.disparar("keydown", { key: "Escape" });

  assert.equal(doc.aviso.hidden, true);
  assert.equal(almacen.datos[CLAVE], "1");
});

test("Tab no queda atrapado: el script no intercepta la tecla ni mueve el foco", () => {
  const doc = documentoConAviso();
  iniciar(doc, { sessionStorage: almacenamientoEn() });

  const evento = doc.aviso.disparar("keydown", { key: "Tab" });

  assert.equal(evento.prevented, false);
  assert.equal(doc.boton.foco, false);
  assert.equal(doc.aviso.hidden, false);
});

test("otras teclas no cierran la banda", () => {
  const doc = documentoConAviso();
  iniciar(doc, { sessionStorage: almacenamientoEn() });

  doc.aviso.disparar("keydown", { key: "Enter" });

  assert.equal(doc.aviso.hidden, false);
});

test("sin acceso al almacenamiento, la banda aparece igual y se puede cerrar", () => {
  const doc = documentoConAviso();
  const ventana = {
    get sessionStorage() {
      throw new Error("SecurityError");
    },
  };
  iniciar(doc, ventana);
  assert.equal(doc.aviso.hidden, false);

  doc.boton.disparar("click");

  assert.equal(doc.aviso.hidden, true);
});

test("si leer y guardar fallan, la banda igual aparece y se cierra sin lanzar errores", () => {
  const doc = documentoConAviso();
  iniciar(doc, { sessionStorage: almacenamientoRoto() });
  assert.equal(doc.aviso.hidden, false);

  assert.doesNotThrow(() => doc.boton.disparar("click"));
  assert.equal(doc.aviso.hidden, true);
});

test("una página sin banda no falla al cargar el script", () => {
  const sinAviso = { body: new Nodo(), getElementById: () => null };
  assert.doesNotThrow(() => iniciar(sinAviso, { sessionStorage: almacenamientoEn() }));
});
