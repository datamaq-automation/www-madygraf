"""Escape del contenido de origen y cabeceras de seguridad."""


def test_html_crudo_del_origen_se_escapa(cliente):
    cuerpo = cliente.get("/notas/nota-prueba/").text
    assert "<script>alert" not in cuerpo
    assert "&lt;script&gt;" in cuerpo
    assert "href=\"javascript" not in cuerpo


def test_cabeceras_de_seguridad_en_respuestas(cliente):
    respuesta = cliente.get("/")
    assert "default-src 'self'" in respuesta.headers["content-security-policy"]
    assert respuesta.headers["x-content-type-options"] == "nosniff"
    assert respuesta.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert respuesta.headers["x-frame-options"] == "DENY"


def test_error_no_se_indexa(cliente):
    respuesta = cliente.get("/prize/x")
    assert respuesta.headers["x-robots-tag"] == "noindex, nofollow"
