# Flujo de ramas de www-madygraf

Adaptado de `www-madypack/docs/flujo-de-ramas.md`. Este repo usa **una sola rama de integración: `main`**
(decisión del dueño, 17/12/2026). `develop` se archivó como la etiqueta `develop-archivo-20261217` y se borra.

## Ramas

- `main` es la rama por defecto y la única de integración. Es lo que está en producción.
- Toda rama de trabajo sale de `main` actualizado: `{tipo}/{detalle}`, por ejemplo `fix/contacto-cabeceras`,
  `docs/licencia`, `ci/gitleaks`. Los tipos son los de los commits: `feat`, `fix`, `docs`, `ci`, `test`.
- Push solo de ramas de trabajo, nunca de `main`, y nunca forzado.

## Pull requests

- Cada rama va a `main` por PR, con `gh pr create --base main`.
- El PR dice qué cambia, qué no cambia, la verificación (`./scripts/ci.sh` en un checkout limpio) y, si lo hay,
  el riesgo y la marcha atrás. Ningún PR supera 500 líneas cambiadas; lo mayor se parte en PRs apilados.
- PRs apilados: el PR siguiente sale de la rama anterior. Antes de mergear la base, el PR siguiente pasa a
  `main`. Un PR no se mergea si su CI está en rojo o si no es mergeable.
- **Quién mergea a `main`: pendiente de decisión del dueño.** Hasta entonces, los PRs quedan abiertos y listos.

## Ramas después del merge

- La rama de trabajo se borra al mergear, en remoto y en local (`gh pr merge --merge --delete-branch`).
- Nunca se borra `main`.

## Publicación y etiquetas

- Publicar es un merge a `main` seguido de una etiqueta anotada `vYYYY.MM.DD` sobre ese commit de `main`.
- El despliegue por botón (`desplegar-produccion.yml`, con environment `produccion` y revisor) está pendiente.
  Mientras tanto, el procedimiento vigente es `deploy/LEEME.md`.
- La etiqueta indica qué versión está en producción. Hoy, `v2026.12.17` es la última publicada.

## Verificación antes de un merge

- `./scripts/ci.sh` en verde en un checkout limpio del commit.
- `scripts/verificar-sitio.sh <url>` contra el sitio después de publicar (solo lectura).
- `scripts/verificar-instalador.sh` antes de desplegar, para confirmar que el instalador del servidor es el del commit.
