# Licencias y origen de los recursos de terceros

Detalle del `NOTICE` de la raíz. Registra qué recursos del repo **no** son código propio y bajo qué
condiciones se usan. Licencia del código: `AGPL-3.0-or-later`, titular «Madygraf y colaboradores»
(misma decisión que en www-madypack, `NOTICE` y `LICENSE`).

## Contenido excluido de la licencia

| Recurso | Titular | Nota |
|---|---|---|
| `static/uploads/2015/11/partner-*.jpg` (20 logos de clientes y socios, en `data/content/paginas/home.yml`) | Cada cliente o socio (revistas, empresas y organismos) | Se muestran como referencias comerciales. No son de Madygraf: quedan fuera de la licencia del código. |
| `static/wp-content/uploads/` y `static/uploads/` (fotos, logos, PDF de catálogo y de protocolo, 2015 a 2020) | Madygraf | Vienen del sitio WordPress anterior. Reservados. Pendiente: que el dueño confirme titularidad y publicación de cada archivo antes de la publicación del repo. |
| Marca WhatsApp (SVG en `templates/layouts/base.html`) | Meta Platforms | Se usa para identificar el canal de contacto. Queda fuera de la licencia del código. |
| Logos de Madygraf (`static/wp-content/uploads/2015/11/*logo*`) | Madygraf | Marca propia, reservada. |

## Dependencias

Las dependencias Python de `requirements.txt` se distribuyen con sus licencias propias. `tests/test_licencias.py`
verifica que cada paquete instalado tenga una licencia de la lista compatible con AGPL-3.0-or-later. Si aparece
una licencia nueva, el test falla y hay que revisarla antes de agregar el paquete.

## Código propio

Todo archivo de `src/`, `tests/`, `scripts/`, `deploy/` y `static/js|css` lleva la cabecera
`SPDX-License-Identifier: AGPL-3.0-or-later`. El test de licencias lo verifica.
