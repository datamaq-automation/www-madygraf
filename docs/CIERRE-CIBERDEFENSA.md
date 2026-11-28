# Cierre de ciberdefensa de madygraf (estado al 28/11/2026)

Tabla final de lo que quedó de ciberdefensa, con estado y a quién le toca. "En main" significa que el código
está en `main`, pero **no** está desplegado. Verificado el 28/11 con `curl -4`: `/index.php` responde 404 (sin el 410 de #41) y la portada no trae canonical ni Open Graph (#42), así que producción sigue en el release `4f9daff` (instalado el 23/11). El hash exacto no se ve desde afuera: `/salud` público no lo muestra. Nada de lo que está en
"plan de DevOps" o "decisión del dueño" se aplica desde el repo.

## Tabla

| Punto | Estado | Dónde está (repo) | A quién le toca |
|---|---|---|---|
| HSTS del sitio (#38) | Decidido por el dueño el 28/11, en dos pasos, sin `includeSubDomains` ni `preload`: paso 1 `max-age=300`; paso 2 `max-age=15552000` (6 meses), **pendiente de autorización del dueño**. Ninguno aplicado: hoy Cloudflare responde `max-age=0` (verificado el 28/11). | Issue #38; `docs/PUBLICAR.md` §6; `docs/DEPLOY.md` (PR #43 en main) | **Dueño**, en el panel de Cloudflare (aplica cada paso) |
| `--no-server-header` en uvicorn (#40) | En main (plantilla). Falta aplicar la unidad en el servidor. | `deploy/madygraf-web.service`; `docs/CAMBIOS-SERVIDOR-DEVOPS.md` punto 1 | **DevOps**, con OK del dueño |
| `--no-access-log` en uvicorn | En main (commit `9c40e60`, PR #47 mergeado). Falta aplicar la unidad en el servidor. | `deploy/madygraf-web.service`; test en `tests/deploy/test_unidad_uvicorn.py` | **DevOps**, con OK del dueño |
| Contador de formularios (`FORMULARIOS_CONTADOR`) | En main (#54, #55, #56 mergeados). Vacía: no escribe nada. Falta crear el directorio y definir la variable. | `docs/CONTADOR-FORMULARIOS.md` | **DevOps** (directorio, permisos) y **dueño** (OK para activar) |
| 410 de `/index.php` | En main (#41). Falta desplegar. | `src/application/catalogo.py` (`RUTAS_INDEX_PHP_GONE`) | Release, con OK del dueño |
| Canonical y Open Graph | En main (#42). Falta desplegar. Depende de que `SITE_BASE_URL` en el servidor sea el origen correcto. | `templates/layouts/base.html`; `docs/RELEASE-2026-11-23.md` (riesgos) | **Dueño** (origen apex o www), luego release |
| Candidato a release | Documento mergeado (#57); plan ejecutable para DevOps en `docs/PLAN-RELEASE-2026-11-28.md`. No desplegado. | `docs/RELEASE-2026-11-23.md`; `docs/PLAN-RELEASE-2026-11-28.md` | **DevOps** (ejecuta), **dueño** (aprueba el despliegue) |
| Inventario de secretos y rotación | Documento mergeado (#58). | `docs/SECRETOS.md` | **Orquestadora** (mergea), **dueño** (valida el procedimiento) |
| Política de privacidad (#48, draft) | Razón social completa. Faltan domicilio, correo, plazo de conservación, sección de cookies y fecha. | `data/content/paginas/politica-de-privacidad.yml` | **Dueño** (datos, revisión legal y merge) |
| Contador: directorio y permisos del servidor | Plan escrito, sin ejecutar. | `docs/CONTADOR-FORMULARIOS.md` (pasos 1 a 5) | **DevOps**, con OK del dueño |
| Rama `feat/unidad-sin-server-header` | No mergeada; su único cambio útil ya está en main. Local y remota. | Ramas del repo | **Dueño** (borrar o no) |
| Puerto 80 del origen cerrado salvo Cloudflare | Reportado por DevOps el 23/11. No verificable desde el repo. | `docs/CAMBIOS-SERVIDOR-DEVOPS.md` punto 10 | **DevOps** (confirmar) y **dueño** (decisión) |
| Medición de acceso directo al origen | Propuesta. El log de Apache ya cuenta `directas_al_origen` en parte-diario. | `docs/CAMBIOS-SERVIDOR-DEVOPS.md` punto 9 | **DevOps** (si se quiere medir más) |
| Cabeceras de caché de 410/404 | Opcional, a evaluar. | `docs/CAMBIOS-SERVIDOR-DEVOPS.md` punto 4 | **DevOps** |
| Ocultar versión de Apache (`ServerTokens Prod`) | Pendiente. | `docs/CAMBIOS-SERVIDOR-DEVOPS.md` punto 3 | **DevOps** |
| Sondeos cortados en Apache antes de `ProxyPass` | Pendiente; reglas fijadas por tests. | `docs/CAMBIOS-SERVIDOR-DEVOPS.md` punto 5 | **DevOps**, con OK del dueño |
| fail2ban a bloqueo (solo log de madygraf) | Pendiente. | `docs/CAMBIOS-SERVIDOR-DEVOPS.md` punto 6 | **DevOps**, con OK del dueño |
| `logrotate` con `graceful` | Pendiente. | `docs/CAMBIOS-SERVIDOR-DEVOPS.md` punto 7 | **DevOps** |
| Opciones de Cloudflare (WAF, rate limit) | Decisión, no aplicada. | `docs/CAMBIOS-SERVIDOR-DEVOPS.md` punto 8 | **Dueño** |
| Respaldo de `legacy/` (material del sitio viejo, no versionado) | Sin respaldo escrito. | `docs/RECONSTRUIR.md` §9 | **Dueño** |
| Typos del contenido ("Contactenos", "Revsita El Gráfico") | Sin corregir (texto público). | `data/content/paginas/contactenos.yml`; `trayectoria.yml` | **Dueño** |
| Meta descripciones (13 páginas y 4 notas) | Propuesta lista, sin aplicar (texto público). | `docs/propuesta-meta-descripciones.md` | **Dueño** |
| Procedimiento de incidentes y registro | En main. | `docs/INCIDENTES.md` | Dueño (validar) |
| Objetivos y KPI del sitio | En main, metas en blanco. Medición: sin analítica en el sitio publicado. | `docs/OBJETIVOS.md` | **Dueño** (metas) |
| Propuesta de analítica (GA4 vía GTM, Consent Mode v2) | Propuesta. Sin implementar. | `docs/propuesta-analitica.md` | **Dueño** (propiedad GA4, consentimiento y revisión legal) |
| Alerta de formularios fallidos | Contador implementado (ver fila del contador). | `docs/CONTADOR-FORMULARIOS.md` | Ver fila del contador |

## Qué ya está hecho y no requiere acción

- Cabeceras de seguridad de la app (CSP, nosniff, Referrer-Policy, X-Frame-Options, COOP, X-Permitted-Cross-Domain-Policies, Permissions-Policy): en main y verificadas en vivo desde afuera.
- Redirecciones y 410/404 de spam, WordPress y `.php`: en main; en producción desde `4f9daff`.
- Política de no persistencia de formularios: verificada en código (`src/adapters/correo_smtp.py`, logs sin cuerpo ni correo).
- Sin secretos versionados: verificado (ver `docs/SECRETOS.md`).
- Sitemap, robots y enlaces internos: verificados (18 slugs y 112 enlaces, todos 200).

## Orden sugerido

1. Hecho: #57 y #58 mergeados (los tres PR de documentos, #57 a #59, están en `main`).
2. Dueño: decidir origen (apex o www); aplicar HSTS paso 1 en Cloudflare; completar la política (#48).
3. Release: DevOps ejecuta `docs/PLAN-RELEASE-2026-11-28.md`; el dueño lo aprueba.
4. Plan de DevOps aparte: unidad con `--no-server-header` y `--no-access-log`; directorio y variable del contador.
5. Dueño: decidir borrar `feat/unidad-sin-server-header` y el respaldo de `legacy/`.
