# Objetivos y KPI de madygraf.com

Plantilla de objetivos medibles del sitio. **Las metas están en blanco: las define el dueño.** No hay números
inventados aquí. Este documento describe qué se mide y de dónde sale cada dato, no cuánto hay que lograr.

## Estado de la medición (verificado 23/11/2026)

- **Medición: sin analítica en el sitio publicado.** La portada no trae etiqueta de GA4, GTM ni gtag, y no hay
  banner de consentimiento. Verificado con GET en `madygraf.com` y en el repo (`templates/`, `static/js/`).
- El único consentimiento existente es la cookie CSRF de los formularios (HttpOnly, SameSite=Strict). No es de medición.
- parte-diario sabe leer GA4 (visitas y consultas de D-2) si está configurado. Hoy no hay propiedad que alimentar
  desde el sitio nuevo. Ver `docs/propuesta-analitica.md` (en preparación) para la propuesta.

## Objetivos y KPI

| Objetivo | KPI | Fuente del dato | Estado de la fuente | Meta |
|---|---|---|---|---|
| Recibir consultas por formulario | Formularios enviados por día y por tipo (contacto, cotización, emergencia, socio) | Logs de la app (`envio_correcto`, `formulario=<clave>`) | Existe en el journal. Sin alerta de fallo. | a definir por el dueño |
| Llegar a visitantes | Visitas por día (sesiones) | GA4 vía GTM | Sin analítica en el sitio | a definir por el dueño |
| Llegar a visitantes (sin medición web) | Peticiones por día y por tipo, sin IP | Log de acceso de Apache, vía parte-diario | Existe; solo conteos | a definir por el dueño |
| Contacto directo | Clics en correo, teléfono y WhatsApp | GA4 (eventos a definir) | Sin analítica en el sitio | a definir por el dueño |
| Tiempo de respuesta a consultas | Horas entre el envío de un formulario y la primera respuesta | Bandeja de correo del equipo (no está en el sistema) | No medido | a definir por el dueño |
| Disponibilidad del sitio | Porcentaje de chequeos de `/salud` y de `madygraf.com` que responden 200 | parte-diario (chequeo de salud, certificados, servicios) | Existe | a definir por el dueño |
| Calidad técnica | Errores 5xx por día de la app | Log de acceso (`errores_5xx`) | Existe | a definir por el dueño |

## Notas de medición

- Los formularios no guardan datos. El KPI de consultas sale de conteos del log de la app, nunca del contenido.
- El tiempo de respuesta depende de un proceso humano (la bandeja). Hoy no hay forma de medirlo desde el sitio.
- GA4 requiere consentimiento antes de cargar la etiqueta (Consent Mode v2). Sin consentimiento, las métricas
  de GA4 serían parciales: el dueño decide si se acepta esa limitación.
- Cualquier medición nueva que use datos personales pasa por la política de privacidad (ver
  `data/content/paginas/politica-de-privacidad.yml`, borrador pendiente de revisión legal).

## Revisión

- Responsable de definir metas: el dueño.
- Revisión sugerida: mensual, con el informe de parte-diario.
- Cambios de esta plantilla: se hacen en PR a `main`, igual que el resto de la documentación.
