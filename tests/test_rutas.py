"""Slugs, barra final, contenido publicado y rutas de notas."""


def test_inicio_responde_200_y_arma_menu(cliente):
    respuesta = cliente.get("/", follow_redirects=False)
    assert respuesta.status_code == 200
    assert "Inicio de prueba" in respuesta.text
    assert 'href="/servicios/"' in respuesta.text


def test_pagina_sin_barra_final_redirige_301(cliente):
    respuesta = cliente.get("/servicios", follow_redirects=False)
    assert respuesta.status_code == 301
    assert respuesta.headers["location"] == "/servicios/"


def test_barra_final_conserva_query(cliente):
    respuesta = cliente.get("/servicios?a=1", follow_redirects=False)
    assert respuesta.status_code == 301
    assert respuesta.headers["location"] == "/servicios/?a=1"


def test_pagina_con_barra_final_responde_200(cliente):
    respuesta = cliente.get("/servicios/", follow_redirects=False)
    assert respuesta.status_code == 200
    assert "Servicios de prueba" in respuesta.text
    assert "<strong>sintéticos</strong>" in respuesta.text


def test_slug_de_inicio_redirige_a_raiz(cliente):
    respuesta = cliente.get("/inicio/", follow_redirects=False)
    assert respuesta.status_code == 301
    assert respuesta.headers["location"] == "/"


def test_pagina_no_publicada_responde_404(cliente):
    assert cliente.get("/borrador/", follow_redirects=False).status_code == 404


def test_ruta_inexistente_responde_404(cliente):
    assert cliente.get("/no-existe/", follow_redirects=False).status_code == 404


def test_indice_de_notas_solo_publicadas(cliente):
    respuesta = cliente.get("/notas/", follow_redirects=False)
    assert respuesta.status_code == 200
    assert "Nota de prueba" in respuesta.text
    assert "Nota borrador" not in respuesta.text


def test_notas_sin_barra_final_redirige(cliente):
    respuesta = cliente.get("/notas", follow_redirects=False)
    assert respuesta.status_code == 301
    assert respuesta.headers["location"] == "/notas/"


def test_nota_publicada_responde_200(cliente):
    respuesta = cliente.get("/notas/nota-prueba/", follow_redirects=False)
    assert respuesta.status_code == 200
    assert "2026-02-01" in respuesta.text


def test_nota_no_publicada_responde_404(cliente):
    assert cliente.get("/notas/nota-borrador/", follow_redirects=False).status_code == 404


def test_metodo_no_permitido_en_contenido_responde_405(cliente):
    respuesta = cliente.post("/servicios/", follow_redirects=False)
    assert respuesta.status_code == 405
    assert respuesta.headers["allow"] == "GET, HEAD"


def test_barra_invertida_codificada_no_redirige(cliente):
    # Una barra invertida en la ruta podría terminar en Location como //host: se rechaza.
    respuesta = cliente.get("/servicios%5C", follow_redirects=False)
    assert respuesta.status_code == 404
