# Despliegue de www-madygraf (fase 3)

Runbook para poner la app detrás del proxy de la cuenta de madygraf.com. Es una
**plantilla**: no contiene valores reales ni secretos. Nada de esto se ejecutó en el
VPS. Cada paso lo corre el operador, con OK previo del dueño (ver CLAUDE.md del padre).

Marcas:
- **TODO-DUEÑO**: depende de una decisión del dueño. No ejecutar hasta resolverla.
- **TODO-VERIFICAR**: depende de un dato del hosting que hay que confirmar antes.

## 1. Requisitos previos

- [ ] TODO-DUEÑO: nombre del usuario dedicado. Propuesto: `madygraf-app`. No usar el usuario
      de la cuenta (`i6000695`).
- [ ] TODO-DUEÑO: ruta de instalación en el servidor. Plantilla: `RUTA_APP`.
- [ ] TODO-VERIFICAR: que el hosting permita `mod_proxy` desde el `.htaccess` de la cuenta
      (Panel Ferozo). Si no lo permite, este runbook no sirve tal como está.
- [ ] TODO-DUEÑO: contenido pendiente. Política de privacidad (hoy 404), y las páginas
      clientes, hacete-socio, talleres y support-madygraf (hoy 404 hasta confirmación).
- [ ] TODO-DUEÑO: imágenes (`static/uploads/`) y `data/redirects.yml` sin commitear. Hasta
      que se commiteen, el sitio desplegado no tendrá sus imágenes ni las redirecciones.
- [ ] TODO-DUEÑO: decisión sobre protección CSRF en formularios (hoy no hay).

## 2. Usuario y directorios (plantilla, no ejecutar sin OK)

```bash
# Plantilla: ejecutar como root, sólo con OK del dueño.
useradd --system --no-create-home --shell /usr/sbin/nologin madygraf-app
install -d -o root -g root -m 0755 RUTA_APP
# El código es de root, la app lo lee pero no lo escribe.
```

La app no escribe en disco (ver SPEC 01, entrega 2b). No necesita directorio de datos.

## 3. Entorno y secretos

Un archivo de entorno, dueño root, permisos 0600, legible sólo por systemd:

```
# /etc/madygraf/madygraf.env  (plantilla)
SITE_BASE_URL=https://madygraf.com
CONTENT_DIR=RUTA_APP/data/content
REDIRECTS_FILE=RUTA_APP/data/redirects.yml
SMTP_HOST=TODO-DUEÑO
SMTP_PORT=587
SMTP_USER=TODO-DUEÑO
SMTP_PASSWORD=<secreto, no commitear>
SMTP_FROM=TODO-DUEÑO
SMTP_TO=TODO-DUEÑO
```

| Variable | Secreto | Notas |
|---|---|---|
| `SITE_BASE_URL` | no | Origen público, sin ruta. Se usa en el sitemap. |
| `CONTENT_DIR` | no | Ruta al contenido. Default: `data/content` del repo. |
| `REDIRECTS_FILE` | no | Ruta al `redirects.yml`. |
| `SMTP_HOST` | no | TODO-DUEÑO: servidor de correo. |
| `SMTP_PORT` | no | 587 (STARTTLS, obligatorio) o 465 (TLS implícito). |
| `SMTP_USER` | no (credencial de cuenta) | TODO-DUEÑO. |
| `SMTP_PASSWORD` | **sí, secreto** | Nunca en el repo, en logs ni en el repr. |
| `SMTP_FROM` | no | Remitente de los correos. |
| `SMTP_TO` | no | Destinatario interno. |

Si faltan las variables SMTP, los formularios responden 503 y no envían nada.

## 4. Unidad systemd (plantilla, **no activar**)

```ini
# /etc/systemd/system/madygraf-web.service  (plantilla)
[Unit]
Description=Madygraf web (FastAPI, uvicorn en loopback)
After=network.target

[Service]
User=madygraf-app
Group=madygraf-app
WorkingDirectory=RUTA_APP
EnvironmentFile=/etc/madygraf/madygraf.env
ExecStart=RUTA_APP/venv/bin/uvicorn src.infrastructure.fastapi.main:app --host 127.0.0.1 --port 8010 --proxy-headers --forwarded-allow-ips=127.0.0.1
Restart=on-failure
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes

[Install]
WantedBy=multi-user.target
```

- Escucha sólo en `127.0.0.1:8010`. Nada expuesto directamente.
- `--forwarded-allow-ips=127.0.0.1`: sólo confía en `X-Forwarded-For` del proxy local.
- **No ejecutar** `systemctl enable` ni `start` hasta el paso 6 y el OK del dueño.

## 5. Proxy desde el `.htaccess` de la cuenta (plantilla)

Fragmento a agregar al `.htaccess` de la cuenta, **antes** de las reglas existentes:

```apache
# Plantilla. Requiere mod_proxy y mod_proxy_http (TODO-VERIFICAR).
RewriteEngine On
RewriteCond %{HTTP_HOST} ^(www\.)?madygraf\.com$ [NC]
RewriteRule ^(.*)$ http://127.0.0.1:8010/$1 [P,L,QSA]
```

- Antes de tocar el `.htaccess`, guardar una copia del original (ver rollback).
- `[P]` pasa la petición al backend; `[L]` corta las demás reglas; `QSA` conserva el query.
- TODO-DUEÑO: si el sitio vivo debe quedar en 503 mientras tanto, dejar esa regla como estaba
  hasta el paso 6.

## 6. Pasos de despliegue (con OK del dueño)

1. Verificar en local: `scripts/ci.sh` en verde y `SMOKE_SIN_SMTP=1 scripts/smoke.sh` contra un uvicorn local sin SMTP.
2. Copiar el código a `RUTA_APP` y crear el venv con `requirements.txt`.
3. Crear `/etc/madygraf/madygraf.env` con los valores reales (secreto fuera del repo).
4. Instalar la unidad, `systemctl daemon-reload`, y **luego** `systemctl start madygraf-web`.
5. Verificar en el servidor: `curl -4 -sI http://127.0.0.1:8010/` → 200. Sin tráfico público todavía.
6. Recién con OK: agregar el fragmento del paso 5 al `.htaccess` de la cuenta.
7. Verificar desde afuera: `curl -4 -sI https://madygraf.com/` → 200, y `/prize/x` → 410.
8. Revisar logs: `journalctl -u madygraf-web -n 100`. No deben aparecer datos personales.

## 7. Verificación

- `SMOKE_SIN_SMTP=1 scripts/smoke.sh http://127.0.0.1:8010`, desde el servidor, antes y
  después del proxy. Debe salir con 0; cualquier diferencia sale con código distinto de 0.
- **Ojo con `SMOKE_SIN_SMTP=1`:** su único fin es confirmar que el servidor NO tiene SMTP. Si
  el servidor tiene SMTP configurado, el paso de POST enviaría un correo real. En producción
  con SMTP, correr el smoke sin esa variable (el script se niega) y verificar a mano.
- El script sólo acepta `localhost` y `127.0.0.1`; no hace requests a red externa.

## 8. Rollback

1. Restaurar el `.htaccess` original guardado en el paso 6 (quita el proxy).
2. `systemctl stop madygraf-web` y `systemctl disable madygraf-web` si se habilitó.
3. Verificar `curl -4 -sI https://madygraf.com/`. Si el sitio sigue caído, el problema es
   anterior a esta app: revisar con el dueño antes de tocar nada más.
4. No borrar `/etc/madygraf/` ni el código: quedan para diagnóstico.

## 9. Pendientes que este runbook no cierra

- TODO-DUEÑO: reescritura de la política de privacidad.
- TODO-DUEÑO: HSTS. Lo pone el proxy, no la app.
- TODO-DUEÑO: CSRF en formularios.
- TODO-VERIFICAR: que el `X-Forwarded-For` del proxy llegue y sea el de la IP del visitante.
  Sin eso, el límite de 5 envíos por hora compartiría cupo entre todos los visitantes.
