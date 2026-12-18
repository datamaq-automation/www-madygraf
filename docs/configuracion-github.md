# Configuración de GitHub para el despliegue: guía del dueño

Para `datamaq-automation/www-madygraf`. La hace el dueño, en este orden. Ningún paso lo hace el agente. Cada paso
dice cómo se verifica y cómo se vuelve atrás. Los comandos son completos: copiar y pegar en una terminal con `gh`
autenticado como el dueño.

Antes de empezar: el despliegue no se puede activar mientras falte algo de esta lista. El job `desplegar` de
`desplegar-produccion.yml` falla **antes de cualquier conexión** si falta un secreto o la variable del instalador.

---

## 1. Borrar los secretos y la variable del flujo anterior

Son los del despliegue por SSH que se retiró (`MADYGRAF_*`). Ya no los usa nada.

```bash
gh secret delete MADYGRAF_SSH_KEY --repo datamaq-automation/www-madygraf
gh secret delete MADYGRAF_HOST --repo datamaq-automation/www-madygraf
gh secret delete MADYGRAF_PORT --repo datamaq-automation/www-madygraf
gh secret delete MADYGRAF_HOST_KEY --repo datamaq-automation/www-madygraf
gh variable delete MADYGRAF_DEPLOY_HABILITADO --repo datamaq-automation/www-madygraf
```

- **Verificar:** `gh secret list --repo datamaq-automation/www-madygraf` y `gh variable list --repo datamaq-automation/www-madygraf` no muestran ningún `MADYGRAF_*`.
- **Volver atrás:** **no hay vuelta atrás sin los valores.** Un secreto borrado no se puede recuperar desde GitHub.
  Si se quieren conservar, guardar los valores en el gestor de contraseñas antes de borrar. Como el flujo nuevo usa
  nombres `PROD_*` y el anterior ya no existe, no hace falta recuperarlos.

## 2. Cambiar la visibilidad a público

```bash
gh repo edit datamaq-automation/www-madygraf --visibility public --accept-visibility-change-consequences
```

- **Antes de este paso:** el historial completo tiene que estar auditado (ver el informe de la orquestadora sobre
  datos personales y gitleaks). Gitleaks ya pasa sobre todo el historial en `.github/workflows/ci.yml`.
- **Verificar:** `gh repo view datamaq-automation/www-madygraf --json visibility -q .visibility` da `PUBLIC`.
- **Volver atrás:** `gh repo edit datamaq-automation/www-madygraf --visibility private --accept-visibility-change-consequences`.
  **Volver a privado no borra las copias** que se hayan hecho (clones, forks, caché de buscadores) mientras fue público.
  Eso no se puede deshacer.

## 3. Crear el environment `produccion`: revisor y solo `main`

El dueño es el revisor. Al ser el repo público, GitHub permite el environment con revisores (en un repo privado de
plan Free no lo permite).

```bash
gh api --method PUT repos/datamaq-automation/www-madygraf/environments/produccion --input - <<JSON
{
  "reviewers": [{"type": "User", "id": $(gh api users/datamaq-automation --jq .id)}],
  "deployment_branch_policy": {"protected_branches": false, "custom_branch_policies": true}
}
JSON
gh api --method POST repos/datamaq-automation/www-madygraf/environments/produccion/deployment-branch-policies -f name=main -f type=branch
```

- **Verificar:**
  `gh api repos/datamaq-automation/www-madygraf/environments/produccion --jq '.protection_rules[] | .type'` muestra `required_reviewers`, y
  `gh api repos/datamaq-automation/www-madygraf/environments/produccion/deployment-branch-policies --jq '.branch_policies[].name'` muestra solo `main`.
- **Volver atrás:** `gh api --method DELETE repos/datamaq-automation/www-madygraf/environments/produccion`.
  Sin el environment, el job `desplegar` no tiene acceso a los secretos, así que el despliegue queda cerrado.

## 4. Proteger `main`: checks requeridos, sin force push ni borrado

Los checks requeridos son los nombres de los jobs de `ci.yml` (`pytest y ci local`) y `gitleaks` (`escaneo-secretos`).

```bash
gh api --method PUT repos/datamaq-automation/www-madygraf/branches/main/protection --input - <<JSON
{
  "required_status_checks": {"strict": true, "contexts": ["pytest y ci local", "gitleaks"]},
  "enforce_admins": false,
  "required_pull_request_reviews": {"required_approving_review_count": 0},
  "restrictions": null,
  "allow_force_pushes": false,
  "allow_deletions": false
}
JSON
```

- **Verificar:** `gh api repos/datamaq-automation/www-madygraf/branches/main/protection --jq '.required_status_checks.contexts, .allow_force_pushes.enabled, .allow_deletions.enabled'` da los dos checks, `false` y `false`.
- **Volver atrás:** `gh api --method DELETE repos/datamaq-automation/www-madygraf/branches/main/protection`.
  Con la protección quitada, `main` vuelve a aceptar push directo y force push sin control.

## 5. Reactivar el workflow `CI`

Hoy está desactivado desde el 22/11/2026. El paso 4 exige sus checks, así que tiene que estar activo.

```bash
gh workflow enable ci.yml --repo datamaq-automation/www-madygraf
```

- **Verificar:** `gh workflow view ci.yml --repo datamaq-automation/www-madygraf --json state -q .state` da `active`.
  Después, en la pestaña Actions, el próximo push o PR corre `pytest y ci local` y `gitleaks`.
- **Volver atrás:** `gh workflow disable ci.yml --repo datamaq-automation/www-madygraf`. Ojo: sin CI activo, el paso 4 bloquea los merges a `main`. Si se desactiva, quitar la protección antes (paso 4).

## 6. Cargar los secretos y la variable del environment (al final)

Este paso depende del servidor: los valores vienen de DevOps. Va al final porque sin el environment de los pasos 3 y
sin el instalador verificado, el despliegue no corre igual.

Los secretos se cargan en el environment `produccion`, no en el repo. Cada `gh secret set` lee el valor de la entrada
estándar: pegarlo y cerrar con Ctrl+D.

```bash
gh secret set PROD_SSH_KEY --env produccion --repo datamaq-automation/www-madygraf
gh secret set PROD_HOST --env produccion --repo datamaq-automation/www-madygraf
gh secret set PROD_PORT --env produccion --repo datamaq-automation/www-madygraf
gh secret set PROD_HOST_KEY --env produccion --repo datamaq-automation/www-madygraf
gh variable set PROD_INSTALADOR_SHA256 --env produccion --repo datamaq-automation/www-madygraf
```

`PROD_PORT` tiene que ser el mismo puerto SSH que el secreto `PROD_PORT` del environment `produccion` de www-madypack,
que ya entra desde GitHub Actions. Ese valor es secreto: no se puede leer desde acá, lo sabe el dueño. Para confirmarlo,
el bloque `revision` del plan de DevOps muestra las reglas del firewall para los puertos 22 y 5749.

`PROD_INSTALADOR_SHA256` es el SHA256 completo del instalador del servidor, 64 caracteres. Valor exacto, verificado
por root en solo lectura el 17/12/2026:

```bash
gh variable set PROD_INSTALADOR_SHA256 --env produccion --repo datamaq-automation/www-madygraf --body aac00a28dd1c0a2541a0e747f9ee90a9bf56bd0e6322d3bcb1a1d0dfb903e029
```

Cargarla **después** de que el dueño corra el bloque `instalador` del plan de DevOps, que instala el instalador nuevo.
Antes de eso, el sha del servidor no coincide y `verificar-instalador.sh` falla cerrado. Para comprobarlo después: `sha256sum /usr/local/sbin/madygraf-install` tiene que dar ese mismo valor.

Estado verificado el 17/12/2026 (solo lectura, por root): el sudoers de `deploy-madygraf` es idéntico al ejemplo del repo y no incluye `--revertir`; el firewall no filtra los puertos 22 ni 5749; el wrapper del servidor coincide con el del repo. `PROD_SSH_KEY` es la llave privada nueva de la cuenta de despliegue. Se genera con el bloque `llave` del plan de
DevOps, queda en `~/.ssh/madygraf-deploy-gh` y se carga desde el archivo, sin pegarla en la terminal:

```bash
gh secret set PROD_SSH_KEY --env produccion --repo datamaq-automation/www-madygraf < ~/.ssh/madygraf-deploy-gh
```

`PROD_HOST_KEY` es la línea que imprime el bloque `host-key` del plan de DevOps. Antes de cargarla, su huella tiene que
coincidir con la ed25519 del servidor, `SHA256:8KIsHfEF4D59JLfoEp7RpnQA546Zi6DdqiTM8mt+J9g`. Si no coincide, no se carga. `PROD_HOST_KEY` es la línea de `known_hosts` del servidor, fijada (no `StrictHostKeyChecking=no`).

- **Verificar:** `gh secret list --env produccion --repo datamaq-automation/www-madygraf` muestra los cuatro `PROD_*`
  y `gh variable list --env produccion --repo datamaq-automation/www-madygraf` muestra `PROD_INSTALADOR_SHA256`.
  Los valores no se leen: GitHub no los muestra.
- **Volver atrás:** `gh secret delete PROD_SSH_KEY --env produccion --repo datamaq-automation/www-madygraf` (igual con los demás),
  y `gh variable delete PROD_INSTALADOR_SHA256 --env produccion --repo datamaq-automation/www-madygraf`.
  Sin secretos, el job falla antes de conectarse.

---

## Primer despliegue

Con todo lo anterior hecho: ver `deploy/LEEME.md`, sección «Primer despliegue por botón».

## Resumen de vuelta atrás

| Paso | Se deshace con | Irreversible |
|---|---|---|
| 1. Borrar `MADYGRAF_*` | No: recargar valores desde el gestor | Sí, sin copia previa |
| 2. Público | Volver a privado | Las copias hechas mientras fue público no se borran |
| 3. Environment | `DELETE .../environments/produccion` | No |
| 4. Protección de `main` | `DELETE .../branches/main/protection` | No |
| 5. Reactivar CI | `gh workflow disable ci.yml` | No |
| 6. Secretos y variable | `gh secret delete` y `gh variable delete` | No |
