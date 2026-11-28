"""Contraste WCAG AA del color de error en modo oscuro."""



def test_error_de_formulario_usa_variable_con_contraste_en_modo_oscuro(cliente):
    css = cliente.get("/static/css/main.css").text
    assert ".formulario .error { color: var(--error);" in css
    assert css.count("--error: #ff8f8f") == 2
