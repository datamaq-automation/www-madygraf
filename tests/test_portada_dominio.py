# SPDX-License-Identifier: AGPL-3.0-or-later
"""Modelo de la portada de inicio: datos validados, sin HTML ni rutas fuera de uploads."""

import pytest
from pydantic import ValidationError

from src.domain.contenido import Pagina, Portada


def _portada(**campos):
    base = {"encabezado": "COOPERATIVA MADYGRAF"}
    return {**base, **campos}


def test_pagina_sin_portada_sigue_siendo_valida():
    pagina = Pagina(slug="servicios", titulo="Servicios")
    assert pagina.portada is None


def test_portada_completa_se_valida():
    pagina = Pagina.model_validate(
        {
            "slug": "inicio-prueba",
            "titulo": "Inicio",
            "portada": _portada(
                frases=["23 AÑOS", "EXPERIENCIA", "SERVICIOS"],
                fondo="/static/uploads/2015/11/bg05-1030x580.jpg",
                servicios_titulo="CONOCÉ NUESTROS SERVICIOS",
                servicios_fondo="/static/uploads/2015/02/photoMG-26.jpg",
                botones=[{"titulo": "PREIMPRESIÓN", "enlace": "/preimpresion/"}],
                socios=[
                    {
                        "imagen": "/static/uploads/2015/11/partner-gente.jpg",
                        "alt": "Gente",
                    }
                ],
            ),
        }
    )
    assert pagina.portada is not None
    assert pagina.portada.botones[0].enlace == "/preimpresion/"


@pytest.mark.parametrize(
    "campos",
    [
        {"frases": ["a", "b", "c", "d"]},
        {"frases": ["   "]},
        {"fondo": "https://ejemplo.test/x.jpg"},
        {"fondo": "/static/uploads/../../data/redirects.yml"},
        {"servicios_fondo": "/static/otra/x.jpg"},
        {"socios": [{"imagen": "/static/uploads/../x.jpg", "alt": "x"}]},
        {"botones": [{"titulo": "x", "enlace": "//otro-dominio.test/"}]},
        {"botones": [{"titulo": "x", "enlace": "/x/", "html": "<b>"}]},
        {"encabezado": ""},
        {"video_url": "https://evil.test/x"},
        {"video_url": "https://vimeo.com/145256972/../x"},
    ],
)
def test_portada_rechaza_valores_fuera_de_regla(campos):
    with pytest.raises(ValidationError):
        Portada.model_validate(_portada(**campos))


def test_portada_rechaza_campos_desconocidos():
    with pytest.raises(ValidationError):
        Portada.model_validate(_portada(script="alert(1)"))
