# Propuesta: medir madygraf.com con GA4 vía GTM y Consent Mode v2

Estado: **propuesta, sin código ni cambios en el sitio.** Decide el dueño. Ver `docs/OBJETIVOS.md` (medición: sin analítica en el sitio publicado).

## Punto de partida (verificado 23/11/2026)

- La portada y las páginas no traen GA4, GTM ni gtag. No hay banner de consentimiento.
- La única cookie es la CSRF de los formularios (HttpOnly, SameSite=Strict, `src/infrastructure/fastapi/csrf.py`).
- CSP actual (`src/infrastructure/fastapi/cabeceras.py`): `default-src 'self'`, `script-src 'self'`, sin `connect-src` ni `img-src` para terceros. Todo script es un archivo propio en `static/js/` (no hay scripts inline).
- Ya existe la solución probada en **www-madypack**: `frontend/assets/js/medicion/consentimiento.js` (funciones puras, con pruebas en Node) y `medicion.js` (carga por consentimiento). Se reutiliza el diseño, no se copia el código sin revisarlo.

## Qué se propone

1. **GTM como contenedor único**, con ID en configuración (formato `GTM-XXXXXXX`, validado como en madypack). GA4 se configura dentro del contenedor, no hardcodeado en las páginas.
2. **Consent Mode v2:** por defecto `denied` para `analytics_storage`, `ad_storage`, `ad_user_data` y `ad_personalization`. GA4 recibe datos con consentimiento denegado solo como señales sin cookies (modelado). Al aceptar, se actualiza a `granted`.
3. **Banner de consentimiento** (aceptar / rechazar, sin casilla premarcada), con la decisión guardada en `localStorage` (clave propia, p. ej. `madygraf-cookies`, distinta de la de madypack). Si no hay almacenamiento, el banner vuelve a aparecer: se acepta esa limitación.
4. **Carga condicional:** el script de GTM se inyecta solo si hay ID válido y el dominio es el de producción (o con `?probar-medicion=1` para staging, como en madypack).
5. **Sin datos personales en eventos.** Solo nombres de evento y contadores. Nunca correo, teléfono, nombre, IP ni texto de formulario.

## Eventos propuestos

| Evento | Disparador | Parámetros | Uso en KPI |
|---|---|---|---|
| `generate_lead` | Formulario enviado con éxito (contacto, cotización, emergencia, socio) | `formulario` (clave: contacto, cotizacion, emergencia, socio) | consultas por formulario |
| `click_mailto` | Clic en un enlace `mailto:` | `seccion` (nombre de la página) | contacto directo |
| `click_tel` | Clic en un enlace `tel:` | `seccion` | contacto directo |
| `click_whatsapp` | Clic en el botón de WhatsApp | ninguno | contacto directo |
| `page_view` | Carga de página (automático de GA4) | ruta sin query | visitas |

**Punto técnico a resolver:** los formularios hacen POST y responden una página nueva. Para detectar el envío exitoso, hace falta marcar la página de confirmación (por ejemplo, un atributo `data-evento="generate_lead"` renderizado por el servidor), sin pasar datos del visitante. Así el envío no depende de JavaScript.

## Impacto en la CSP

Cambios mínimos en `cabeceras.py`, todos explícitos (nada de `*`):

- `script-src 'self' https://www.googletagmanager.com`
- `connect-src 'self' https://www.google-analytics.com https://region1.google-analytics.com https://analytics.google.com https://www.googletagmanager.com`
- `img-src 'self' data: https://www.google-analytics.com https://www.googletagmanager.com`

Sin `unsafe-inline`. Cambiar la CSP es un cambio de la app: se prueba con los tests de cabeceras y se verifica en el sitio con `curl -4 -sI`. El cambio no requiere servidor, pero sí revisión del dueño.

## Impacto en la cookie CSRF

Ninguno directo: la cookie CSRF no es de medición y no cambia. El banner usa `localStorage`, que no se envía al servidor. No hace falta tocar `csrf.py`.

## Impacto en la política de privacidad

La sección 8 de `data/content/paginas/politica-de-privacidad.yml` (hoy `[COMPLETAR]`) tiene que describir:

- las cookies de GA4 (`_ga`, `_ga_<ID>`) y su plazo, según la configuración de GA4 (el dueño decide el plazo);
- que la medición requiere consentimiento y cómo retirarlo (botón de configuración del banner);
- que no se envían datos personales en los eventos.

Sin ese texto aprobado por el dueño y la revisión legal, la medición no se publica.

## Riesgos y decisiones abiertas

- **Consentimiento sin almacenamiento:** el banner reaparece en cada visita; la medición queda más baja de lo real. Aceptable para empezar.
- **Medición parcial con Consent Mode:** las métricas con consentimiento denegado son modeladas, no exactas. Los KPI en `docs/OBJETIVOS.md` tienen que decir eso.
- **Propiedad GA4:** no hay cuenta ni propiedad confirmada para madygraf.com. Hay que crearla o confirmar cuál existe antes de configurar el contenedor. parte-diario ya sabe leer GA4 si se configura.
- **Clarity y otras herramientas:** fuera de esta propuesta.

## Estimación

| Bloque | Horas (repo) | Quién |
|---|---|---|
| Módulo de consentimiento y carga condicional (adaptar de madypack, pruebas) | 4 | repo |
| Banner (HTML, estilos, accesibilidad) | 3 | repo |
| Eventos en formularios y enlaces (marcas en plantillas, pruebas) | 3 | repo |
| CSP y pruebas de cabeceras | 1 | repo |
| Sección de cookies de la política | 1 | dueño (texto y revisión legal) |
| Crear o confirmar la propiedad GA4 y el contenedor GTM | 1 | dueño |
| Verificación en el sitio y en GA4 (DebugView, Tag Assistant) | 2 | repo + dueño |
| **Total** | **~15 h** (de las cuales 11 en repo) | |

## Orden sugerido

1. Dueño: confirma propiedad GA4 y contenedor GTM (o los crea).
2. Repo: PR de consentimiento y carga condicional, sin eventos, con tests.
3. Repo: PR de eventos y CSP, con tests.
4. Dueño: revisa el texto de cookies y la política. Recién entonces se activa.
