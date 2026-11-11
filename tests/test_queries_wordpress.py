"""Queries de WordPress (`?s=`, `?author=`, `?page_id=`, `?xmlrpc=`, `?p=` sin mapear): 404, no 200 con la portada."""
import pytest


@pytest.mark.parametrize(
    "consulta",
    ["?s=test", "?author=1", "?page_id=2", "?xmlrpc=1", "?p=1", "?s="],
)
@pytest.mark.parametrize("ruta", ["/", "/servicios/", "/nota-prueba/"])
def test_query_de_wordpress_responde_404(cliente, ruta, consulta):
    respuesta = cliente.get(ruta + consulta, follow_redirects=False)
    assert respuesta.status_code == 404
    assert respuesta.headers["x-robots-tag"] == "noindex, nofollow"


def test_query_comun_no_cambia_la_portada(cliente):
    respuesta = cliente.get("/?utm_source=x", follow_redirects=False)
    assert respuesta.status_code == 200
    assert "Inicio de prueba" in respuesta.text

