"""robots.txt estático: todo permitido salvo /prize*, y el sitemap del dominio base."""


def test_robots_permite_todo_y_bloquea_prize(cliente):
    respuesta = cliente.get("/robots.txt")
    assert respuesta.status_code == 200
    assert respuesta.headers["content-type"].startswith("text/plain")
    assert "User-agent: *\nAllow: /\nDisallow: /prize*\n" in respuesta.text


def test_robots_apunta_al_sitemap_del_dominio_base(cliente):
    assert "Sitemap: https://ejemplo.test/sitemap.xml" in cliente.get("/robots.txt").text
