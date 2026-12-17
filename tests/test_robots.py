# SPDX-License-Identifier: AGPL-3.0-or-later
"""robots.txt estático: todo permitido y el sitemap del dominio base.

No bloquea /prize*: los crawlers deben poder ver el 410 para desindexar esas URL."""


def test_robots_permite_todo_sin_bloquear_prize(cliente):
    respuesta = cliente.get("/robots.txt")
    assert respuesta.status_code == 200
    assert respuesta.headers["content-type"].startswith("text/plain")
    assert "User-agent: *\nAllow: /\n" in respuesta.text
    assert "Disallow" not in respuesta.text


def test_prize_sigue_dando_410(cliente):
    assert cliente.get("/prize/123").status_code == 410
    assert cliente.get("/prize").status_code == 410


def test_robots_apunta_al_sitemap_del_dominio_base(cliente):
    assert "Sitemap: https://ejemplo.test/sitemap.xml" in cliente.get("/robots.txt").text
