# SPDX-License-Identifier: AGPL-3.0-or-later
"""Cache larga solo para estáticos con ?v=: un release nuevo cambia la URL y rompe la caché."""


def test_estatico_versionado_es_inmutable(cliente):
    r = cliente.get("/static/css/main.css?v=abc1234567")
    assert r.status_code == 200
    assert r.headers["cache-control"] == "public, max-age=31536000, immutable"


def test_estatico_sin_version_no_se_cachea_por_la_app(cliente):
    assert "cache-control" not in cliente.get("/static/css/main.css").headers


def test_paginas_y_errores_no_llevan_cache_larga(cliente):
    assert "cache-control" not in cliente.get("/").headers
    assert "cache-control" not in cliente.get("/static/no-existe.css?v=abc").headers
