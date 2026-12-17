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
- [x] `mod_proxy` y `mod_proxy_http` cargados en `/opt/apache` (confirmado por el dueño).
- [x] Vhost `/opt/apache/conf/vhosts/madygraf.com.conf` existe (verificado por el dueño).
- [x] Proxy: opción B (vhost `madygraf.com.conf`) elegida por el dueño. La A se descartó (ver sección 5).
- [ ] TODO-DUEÑO: contenido pendiente. Política de privacidad (publicada como borrador con aviso;
      falta revisión legal y completar los campos entre corchetes), y las páginas
      clientes, hacete-socio, talleres y support-madygraf (hoy 404 hasta confirmación).
- [x] `data/redirects.yml` commiteado en `20e9370` (las imágenes ya estaban commiteadas). Sin
      este commit el sitio desplegado no tendría sus imágenes ni las redirecciones.
- [x] Protección CSRF en formularios (contacto, cotización, emergencia): token firmado y cookie
      de semilla HttpOnly y SameSite=Strict. Implementado en `f745a1e`.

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
# /etc/www-madygraf/madygraf.env  (plantilla)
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
| `ALLOWED_HOSTS` | no | Lista separada por comas de hosts válidos en la cabecera `Host` (ej. `madygraf.com,www.madygraf.com`). Vacía (default) = sin filtro. Con lista, un `Host` ajeno responde 400 antes de llegar a las rutas. Sin esquema, sin `/`, sin espacios; si el formato es inválido la app no arranca. Configurarla solo cuando el proxy mande el `Host` público; los health checks también deben mandarlo. |
| `COOKIE_SECURE` | no | `true` o `false`. Default `true`: la cookie CSRF sale con flag `Secure` (solo HTTPS). Poner `false` únicamente para desarrollo sobre HTTP local; cualquier otro valor no arranca la app. |
| `FORMULARIOS_TOPE_DIARIO` | no | Máximo de envíos de formularios por día (hora de Argentina), en todo el sitio. Default `50`. `0` = sin tope. Al alcanzarlo responde 429 con un mensaje claro y no envía. Contador en memoria: se reinicia con el proceso. Valor inválido (negativo, decimal, texto) no arranca la app. |
| `FORMULARIOS_TOPE_POR_CORREO` | no | Máximo de envíos por día desde una misma dirección de correo del visitante. Default `3`. `0` = sin tope. No aplica al formulario de emergencia (no pide correo). |

Si faltan las variables SMTP, los formularios responden 503 y no envían nada.

## 4. Unidad systemd (plantilla, **no activar**)

La unidad vive en `deploy/madygraf-web.service` (fuente única). Esta sección no repite el contenido.
Detalle del endurecimiento y de qué se midió: `docs/SYSTEMD.md`.

- Escucha sólo en `127.0.0.1:8010`. Nada expuesto directamente.
- `--forwarded-allow-ips=127.0.0.1`: sólo confía en `X-Forwarded-For` del proxy local.
- `--no-access-log`: uvicorn no escribe una línea por petición (IP y ruta) en el journal. Los logs de acceso quedan en Apache.
  Aplicarlo en el servidor es un plan de DevOps con OK previo del dueño (reinicio de `madygraf-web.service`); el repo solo cambia la plantilla.
- **No ejecutar** `systemctl enable` ni `start` hasta el paso 6 y el OK del dueño.

## 5. Proxy hacia uvicorn: opción B elegida (vhost)

**Decisión del dueño:** opción **B**, el vhost `/opt/apache/conf/vhosts/madygraf.com.conf`.
`mod_proxy` y `mod_proxy_http` están cargados en `/opt/apache` (confirmado por el dueño).

### Opción descartada: A (`.htaccess` de la cuenta)

No se usa. Motivo, según el dueño: el `.htaccess` tiene `chattr +i` de la contención, y es el
archivo que se comprometió. No se edita, no se copia ni se restaura desde esta sección.

### Cabeceras de seguridad: una sola fuente

La app manda estas siete cabeceras, una vez por respuesta (`src/infrastructure/fastapi/cabeceras.py`):

- `Content-Security-Policy`
- `X-Content-Type-Options: nosniff`
- `Referrer-Policy: strict-origin-when-cross-origin`
- `X-Frame-Options: DENY`
- `Permissions-Policy`
- `Cross-Origin-Opener-Policy: same-origin`
- `X-Permitted-Cross-Domain-Policies: none`

La app **no** manda `Strict-Transport-Security`. Hoy HSTS lo responde Cloudflare: `max-age=0` (verificado 23/11/2026) y el origen no lo manda. El primer paso (`max-age=300`) se decide y se aplica en Cloudflare, decisión del dueño (issue #38). No se activa HSTS en Apache y en Cloudflare a la vez.

En el vhost que se aplique, Apache **quita** solo cuatro de las siete (`Header unset`): `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` y `Permissions-Policy`. Esas cuatro son las que la propuesta de Apache repetiría. `Content-Security-Policy` **no** se quita: Apache no la toca, y quitarla dejaría la página sin CSP. La propuesta de Apache **deja** HSTS con `max-age=300`, pero solo aplica si HSTS se decide en Apache; con HSTS en Cloudflare no se agrega esa línea. Hoy el vhost activo (el de 503) no tiene líneas `Header`, así que en producción no hay duplicado. El duplicado aparecería solo si se aplica la propuesta con esas cuatro líneas. `Cross-Origin-Opener-Policy` y `X-Permitted-Cross-Domain-Policies` no están en esas cuatro: si el vhost las agrega, hay que quitarlas también o se duplican. Cambiar el vhost es un cambio en el servidor y requiere OK previo del dueño.

Verificación después de aplicar: `curl -sI https://madygraf.com/`. Cada una de las siete de la app debe aparecer una vez. `Strict-Transport-Security` debe aparecer una sola vez, y el lugar que la emite (Cloudflare o Apache) se elige según el issue #38.

### Opción B: pasos del dueño (comandos exactos)

Todos los comandos son de **root** en el servidor, y los corre el dueño. La unidad de la app
tiene que estar arrancada (paso 7 de la sección 10) antes de tocar Apache.

1. Respaldo del vhost, con fecha en el nombre:

   ```bash
   cp -p /opt/apache/conf/vhosts/madygraf.com.conf /opt/apache/conf/vhosts/madygraf.com.conf.bak-$(date +%Y%m%d-%H%M%S)
   ls -l /opt/apache/conf/vhosts/ | grep madygraf
   ```

   Esperado: aparece el `.bak-AAAAMMDD-HHMMSS` con el mismo tamaño que el original.
   Pegar de vuelta: la línea `ls` del respaldo.

2. Editar `/opt/apache/conf/vhosts/madygraf.com.conf` y agregar **dentro del `<VirtualHost>`
   de madygraf.com**:

   ```apache
   ProxyPreserveHost On
   ProxyPass / http://127.0.0.1:8010/
   ProxyPassReverse / http://127.0.0.1:8010/
   ```

3. Validar la sintaxis (no recargar todavía):

   ```bash
   /opt/apache/bin/httpd -t
   ```

   Esperado: `Syntax OK`. Si dice otra cosa, **no** recargar: ir al rollback.
   Pegar de vuelta: la salida completa de `httpd -t`.

4. Recargar sólo si el paso 3 dio `Syntax OK`:

   ```bash
   /opt/apache/bin/apachectl graceful
   ```

   Esperado: sin salida o sin error. `graceful` no corta las conexiones abiertas.

5. Verificar desde la PC, con el sitio real:

   ```bash
   curl -4 -sI https://madygraf.com/ | head -1
   curl -4 -sI https://madygraf.com/prize/x | head -1
   curl -4 -sI https://juegoteca.madygraf.com/ | head -1
   ```

   Esperado: `200` en la portada, `410` en `/prize/x`, y los otros vhosts igual que antes.
   Si la portada no da 200, o si algún otro vhost cambió, hacer el rollback **sin** más cambios.
   Pegar de vuelta: las tres líneas.

Riesgos de la opción B:
- `ProxyPass /` tapa `Alias`, `RewriteRule` o `DocumentRoot` del vhost que atiendan rutas.
  Revisar el vhost antes del paso 2.
- Un error de configuración afecta **todos** los vhosts del servidor (juegoteca, xubio y vault).
  `httpd -t` valida la sintaxis, no el comportamiento: por eso el paso 5 es obligatorio.
- TODO-VERIFICAR (bloqueante): que `madygraf.com.conf` **esté cargado** por Apache. En
  `httpd.conf` los `Include` visibles son `conf.modules.d/*.conf`, `conf.d/*.conf` y dos archivos
  de odoo; no aparece `conf/vhosts/`. Si el vhost no se carga, la opción B no tiene efecto y
  `httpd -t` no lo avisa. Verificar con el dueño, en modo lectura:

  ```bash
  /opt/apache/bin/httpd -S 2>/dev/null | grep -i madygraf
  grep -rn "vhosts" /opt/apache/conf/ /opt/apache/conf.d/ 2>/dev/null | head
  ```

  Esperado: `httpd -S` lista `madygraf.com` con `madygraf.com.conf:NN` en la línea de
  origen. Si no aparece, **no** aplicar la opción B hasta saber cómo se carga ese vhost.
  Pegar de vuelta: las dos salidas.
- TODO-VERIFICAR: que el respaldo `.bak-…` no sea cargado por Apache. Un `Include` con comodín
  (`conf.d/*.conf`, `vhosts/*.conf`) cargaría cualquier archivo que termine en `.conf`; el
  `.bak-…` no termina en `.conf`, pero hay que confirmar que ningún `Include` apunta a un
  comodín distinto. El dueño lo verifica con `httpd -S` y el `grep` de arriba.
- Verificado por el dueño (`!`): existen `/opt/apache/bin/httpd` y `/opt/apache/bin/apachectl`
  (root, ejecutables); Apache 2.4.69. Pendiente: confirmar que `apachectl graceful` es la recarga
  que se usa en este servidor (TODO-DUEÑO).

### Rollback de la opción B

```bash
cp -p /opt/apache/conf/vhosts/madygraf.com.conf.bak-AAAAMMDD-HHMMSS /opt/apache/conf/vhosts/madygraf.com.conf
/opt/apache/bin/httpd -t
/opt/apache/bin/apachectl graceful
curl -4 -sI https://madygraf.com/ | head -1
```

- Reemplazar `AAAAMMDD-HHMMSS` por el nombre del respaldo del paso 1.
- Recargar sólo si `httpd -t` dio `Syntax OK`.
- Esperado tras el rollback: la portada vuelve al estado anterior al cambio.

### Cloudflare delante: IP real del visitante y origen cerrado

Plantilla para DevOps y el dueño; no se aplica sin OK previo. Aplica solo si Cloudflare va delante (`docs/PUBLICAR.md` §5).
La app no lee `CF-Connecting-IP`: Apache resuelve la IP real con `mod_remoteip` y `mod_proxy` la pasa como `X-Forwarded-For`
(uvicorn toma la IP más a la derecha que no es de confianza). Sin esto, todos los visitantes llegan con IP de Cloudflare y
comparten un solo cupo de formularios (5 por hora).

1. Bajar los rangos vigentes desde las listas oficiales, no copiarlos de memoria (cambian): `https://www.cloudflare.com/ips-v4`
   y `https://www.cloudflare.com/ips-v6`. Guardarlos, uno por línea, en `/opt/apache/conf/cloudflare-ips.txt`.
2. Confirmar que el módulo está cargado: `/opt/apache/bin/httpd -M | grep remoteip`. Si no aparece, cargarlo (`LoadModule remoteip_module ...`).
3. En el vhost de madygraf.com, con respaldo `.bak-…` previo:

   ```apache
   RemoteIPHeader CF-Connecting-IP
   RemoteIPTrustedProxyList /opt/apache/conf/cloudflare-ips.txt
   ```

   `mod_remoteip` solo cree en `CF-Connecting-IP` si la conexión viene de un rango de esa lista. Un acceso directo no lo logra.
4. `httpd -t` y recargar solo con OK del dueño (`apachectl graceful`). Rollback: restaurar el `.bak-…`, como en la sección 8.
5. Verificar con **dos IP distintas**: pedir una página desde la PC y otra desde un celular con datos móviles (IP de otra red) y
   mirar el registro de acceso de Apache, que debe mostrar dos IP de cliente distintas (no la de Cloudflare). Si el formato de log
   usa `%h` o `%a`, ambos reflejan la IP resuelta por `mod_remoteip`. Resultado esperado: dos IP distintas. Si aparece la misma
   en ambas (o la de Cloudflare), **no** abrir los formularios: el límite por IP quedaría compartido.
6. Origen cerrado: con el firewall limitado a los rangos de Cloudflare (cambio del dueño; no está en este repo), desde una
   máquina que **no** sea de Cloudflare:

   ```bash
   curl -4 -sS --max-time 10 --resolve madygraf.com:443:IP_DEL_ORIGEN https://madygraf.com/ -o /dev/null -w '%{http_code}\n'
   ```

   Esperado: falla (tiempo agotado o conexión rechazada). Si responde `200`, el origen sigue aceptando tráfico directo y
   se saltea Cloudflare. Pegar de vuelta: el resultado y la línea del firewall que lo limita.

## 6. Pasos de despliegue (con OK del dueño)

1. Verificar en local: `scripts/ci.sh` en verde y `SMOKE_SIN_SMTP=1 scripts/smoke.sh` contra un uvicorn local sin SMTP.
2. Copiar el código a `RUTA_APP` y crear el venv con `requirements.txt`.
3. Crear `/etc/www-madygraf/madygraf.env` con los valores reales (secreto fuera del repo).
4. Instalar la unidad, `systemctl daemon-reload`, y **luego** `systemctl start madygraf-web`.
5. Verificar en el servidor: `curl -4 -sI http://127.0.0.1:8010/` → 200. Sin tráfico público todavía.
6. Recién con OK: aplicar el proxy por vhost (opción B, sección 5).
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

1. Quitar el proxy del vhost según la sección 5 (opción B): restaurar el `.bak-…`,
   `httpd -t`, `apachectl graceful`.
2. `systemctl stop madygraf-web` y `systemctl disable madygraf-web` si se habilitó.
3. Verificar `curl -4 -sI https://madygraf.com/`. Si el sitio sigue caído, el problema es
   anterior a esta app: revisar con el dueño antes de tocar nada más.
4. No borrar `/etc/www-madygraf/` ni el código: quedan para diagnóstico.

## 9. Pendientes que este runbook no cierra

- TODO-DUEÑO: revisión legal de la política de privacidad (borrador) y completar sus campos.
- TODO-DUEÑO: HSTS. Hoy lo responde Cloudflare (`max-age=0`); decidido en dos pasos (`max-age=300` y luego `15552000`, sin `includeSubDomains` ni `preload`), a aplicar en Cloudflare (issue #38).
- X-Forwarded-For (verificado por DevOps el 28/11/2026 con una prueba real; ver `docs/CAMBIOS-SERVIDOR-DEVOPS.md`):
  uvicorn corre con `--proxy-headers --forwarded-allow-ips=127.0.0.1` y toma la IP más a la derecha que no es de confianza,
  que es la que agrega Apache; un `X-Forwarded-For` falso enviado por el cliente no la reemplaza. Por eso el límite de
  formularios (5 por hora por IP, en memoria) cuenta por visitante real. Si se cambia la unidad o el vhost, hay que volver
  a comprobarlo: sin esos flags, o sin que Apache mande la cabecera, todos los visitantes compartirían un solo cupo.
- Límite de tasa general (escaneos, fuerza bruta): **no está en la app**. La contención va en Apache
  (la analiza DevOps). La app solo responde 404/410 a los patrones conocidos.
- `ALLOWED_HOSTS` (sección 3): queda vacía hasta que el dueño o DevOps definan los hosts públicos.
- **Chequeo de salud (incidente 10/11/2026, deploy de 7d374c6 revertido): resuelto.** El instalador manda
  `Host: madygraf.com` (`MADY_SALUD_HOST`, configurable; `deploy/instalar.sh:34`), así que el chequeo no depende de
  `ALLOWED_HOSTS`. Conviene seguir incluyendo `127.0.0.1` y `localhost` en la lista por otros chequeos manuales.

## 10. Ejecución por el dueño

> **Alternativa automatizada (22/10/2026).** El despliegue por release atómico (`/opt/www-madygraf/releases/<commit>`,
> enlace `current`, instalador y chequeo contra `/salud`) está en `deploy/LEEME.md`. Ese procedimiento
> reemplaza los pasos 2, 3, 4, 6 y el arranque del 7 (los hace el instalador). Siguen valiendo el 0, el 1
> (cuenta `madygraf-app`), el 5 (archivo de entorno), la verificación del 7 (con `/salud`), el 8 (proxy) y el 9.
> Elegir un camino y no mezclarlos.

Esta sección la ejecuta el **dueño**, paso a paso, sobre el servidor. Ninguna sesión de
Claude entra al VPS. En cada paso hay: el comando, el resultado esperado y **qué pegar de
vuelta**. Si un resultado no coincide, no seguir: pegar la salida y parar.

Convenciones: ruta de la app `/opt/www-madygraf`, usuario de servicio `madygraf-app`. Ningún
comando de esta sección escribe secretos. **SMTP queda fuera** mientras los formularios estén
apagados (`FORMULARIOS_HABILITADOS=false`).

### Paso 0 · En la PC (repo local). Verificar y empaquetar lo commiteado

```bash
cd /home/agustin/proyectos_software/mady/www-madygraf
scripts/ci.sh
SMOKE_SIN_SMTP=1 scripts/smoke.sh http://127.0.0.1:8010   # requiere uvicorn local en 8010
git archive --format=tar.gz -o madygraf-$(git rev-parse --short HEAD).tar.gz HEAD
sha256sum madygraf-*.tar.gz
```

- Esperado: `ci.sh` termina con `== CI local OK`; el smoke termina con `SMOKE OK`.
- `git archive` empaqueta sólo lo commiteado: no entran `legacy/`, `venv/` ni `.env`.
- **Pegar de vuelta:** la última línea de `ci.sh`, la salida del smoke y la línea de `sha256sum`.

> Método de transferencia: el dueño eligió la **opción A (22/10/2026)**: despliegue automático por SSH
> desde GitHub. Reemplaza a la opción (a) original ("sin SSH desde GitHub"), que queda descartada.
> El workflow `.github/workflows/ci.yml` arma el paquete del commit con `git archive`, `VERSION` y
> sha256 (job `paquete`, con `scripts/armar-paquete.sh`). El job `desplegar` por SSH fue **retirado**: el
> despliegue por botón (`desplegar-produccion.yml`) está pendiente de la decisión del dueño. Ver `deploy/LEEME.md`.
> El despliegue deja la app en `127.0.0.1:8010` y no toca el vhost de madygraf.com.

### Paso 1 · En el servidor. Crear el usuario de servicio

```bash
sudo useradd --system --no-create-home --shell /usr/sbin/nologin madygraf-app
id madygraf-app
```

- Esperado: `useradd` sin salida. `id` muestra `uid=` y `gid=` de `madygraf-app`.
- Si ya existe, `useradd` falla con "already exists": pegar el error y no seguir.
- **Pegar de vuelta:** la salida de `id madygraf-app`.

### Paso 2 · En el servidor. Verificar el paquete y desplegar el código

```bash
sudo install -d -o root -g root -m 0755 /opt/www-madygraf
cd /tmp
echo "HASH_ESPERADO  madygraf-<hash>.tar.gz" | sha256sum -c -
sudo tar -xzf /tmp/madygraf-<hash>.tar.gz -C /opt/www-madygraf
ls /opt/www-madygraf
```

- Esperado: `sha256sum -c` dice `OK`. `ls` muestra `src`, `data`, `templates`, `static`,
  `scripts`, `requirements.txt`, `pytest.ini`.
- Si el hash no da `OK`, **no** desplegar: borrar el tar y volver a empaquetar en la PC.
- **Pegar de vuelta:** la línea `OK` de `sha256sum` y la salida de `ls`.

### Paso 3 · En el servidor. Crear el entorno virtual con las dependencias

```bash
python3.12 --version
sudo python3.12 -m venv /opt/www-madygraf/venv
sudo /opt/www-madygraf/venv/bin/python -m pip install "pip @ https://files.pythonhosted.org/packages/3f/06/3e4420302363fbb71be3c7f35ce042f54bfca330e3e66b3a2e3c4cca579f/pip-26.2.2-py3-none-any.whl#sha256=fd7f4dfa8190e014013b9f08f3e973f4e4c26ffd179a204895533a7254813a70"
sudo /opt/www-madygraf/venv/bin/pip install --only-binary=:all: --require-hashes -r /opt/www-madygraf/requirements.txt
```

- El servidor es AlmaLinux 8.10. Su `python3` del sistema es 3.6.8; el Python de la app es
  `python3.12` (3.12.15, instalado con dnf el 22/10). Por eso el venv se crea con `python3.12`.
  Si `python3.12 --version` no da 3.12.x, no seguir y avisar.
- Nota de seguridad (incidente eMudhra/emSign, 22/10/2026). Hechos:
  - Según el aviso de python.org, `pip` anterior a 26.2.2 carga además su propio `certifi`, y no hay
    forma soportada de desactivarlo.
  - En este servidor (AlmaLinux 8.10), la raíz afectada, `emSign ECC Root CA - G3` (SHA256
    `86:A1:EC:BA:08:9C:4A:8D:3B:BE:27:34:C6:12:BA:34:1D:81:3E:04:3C:F9:E8:A8:62:CD:5C:57:A3:6B:BE:6B`),
    quedó bloqueada en el almacén del sistema (p11-kit, 22/10 ~14:26). Lo verificó DevOps en el
    servidor el 22/10.
  - Se instala `pip` 26.2.2 igual, con SHA256 verificado: es una defensa que no depende de ese bloqueo.
    El hash verifica el contenido aunque la descarga pase por el `pip` del paquete.
  - El pin `certifi==2026.10.19` (en `requirements.txt`) es el que el aviso recomienda. La 2026.10.18
    quitó también las raíces emSign G1, C1 y C3; la 2026.10.19 las restauró y no incluye G3.
- Esperado: `pip` termina con `Successfully installed ...`.
- **Pegar de vuelta:** la salida de `python3.12 --version` y las últimas 3 líneas de `pip`.

### Paso 4 · En el servidor. Permisos del código (sólo lectura para la app)

```bash
sudo chown -R root:root /opt/www-madygraf
sudo chmod -R a+rX /opt/www-madygraf
```

- Esperado: sin salida. La app no escribe en disco, así que no necesita permiso de escritura.
- **Pegar de vuelta:** "sin salida" o el error exacto.

### Paso 5 · En el servidor. Archivo de entorno (sin secretos, formularios apagados)

Crear `/etc/www-madygraf/madygraf.env` con exactamente estas dos líneas:

```
SITE_BASE_URL=https://madygraf.com
FORMULARIOS_HABILITADOS=false
```

```bash
sudo install -d -o root -g madygraf-app -m 0750 /etc/www-madygraf
sudo chown root:madygraf-app /etc/www-madygraf/madygraf.env
sudo chmod 0640 /etc/www-madygraf/madygraf.env
sudo ls -l /etc/www-madygraf/
```

- Esperado: `ls -l` muestra `-rw-r----- root madygraf-app madygraf.env`.
- Este archivo **no** tiene SMTP: con los formularios apagados no hace falta.
- **Pegar de vuelta:** la salida de `ls -l /etc/www-madygraf/`. No pegar el contenido del archivo.

### Paso 6 · En el servidor. Instalar la unidad systemd (sin activar)

Crear `/etc/systemd/system/madygraf-web.service` con este contenido:

```ini
[Unit]
Description=Madygraf web (FastAPI, uvicorn en loopback)
After=network.target

[Service]
User=madygraf-app
Group=madygraf-app
WorkingDirectory=/opt/www-madygraf
EnvironmentFile=/etc/www-madygraf/madygraf.env
ExecStart=/opt/www-madygraf/venv/bin/python -m uvicorn src.infrastructure.fastapi.main:app --host 127.0.0.1 --port 8010 --proxy-headers --forwarded-allow-ips=127.0.0.1 --limit-concurrency 200 --timeout-keep-alive 5 --timeout-graceful-shutdown 15
Restart=on-failure
# MemoryMax: systemd desde la versión por verificar en la unidad de prueba (servidor con systemd 239).
MemoryMax=256M
# MemoryHigh no se usa: en cgroup v1 (servidor actual) no tiene efecto. Agregarla solo si el servidor pasa a cgroup v2.
# TasksMax: systemd desde la versión por verificar en la unidad de prueba (servidor con systemd 239).
TasksMax=96
# LimitNOFILE: systemd desde la versión por verificar en la unidad de prueba (servidor con systemd 239).
LimitNOFILE=1024
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=true

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
systemctl cat madygraf-web --no-pager | head -3
```

- Esperado: `daemon-reload` sin salida. `systemctl cat` muestra la primera línea
  `# /etc/systemd/system/madygraf-web.service`.
- **No** ejecutar `enable` ni `start` todavía.
- **Pegar de vuelta:** la salida de `systemctl cat`.

### Paso 7 · En el servidor. Arrancar sólo en loopback y verificar

```bash
sudo systemctl start madygraf-web
sudo systemctl status madygraf-web --no-pager -n 5
curl -4 -sI http://127.0.0.1:8010/ | head -1
SMOKE_SIN_SMTP=1 /opt/www-madygraf/scripts/smoke.sh http://127.0.0.1:8010
```

- Esperado: `status` muestra `active (running)`. `curl` muestra `HTTP/1.1 200 OK`.
  El smoke termina con `SMOKE OK` (con formularios apagados, `/contacto/` debe dar 503).
- Si el smoke falla, parar. El sitio público no cambió: todavía no hay proxy.
- **Pegar de vuelta:** `status` (5 líneas), la línea de `curl` y la salida del smoke.

### Paso 8 · En el servidor. Proxy por vhost (opción B, con OK del dueño)

Pasos 1 a 5 de la sección 5, en ese orden: respaldo con fecha, edición del vhost,
`/opt/apache/bin/httpd -t`, y `/opt/apache/bin/apachectl graceful` **sólo** con `Syntax OK`.
La verificación con `curl` está en el paso 5 de la sección 5.

- **Pegar de vuelta:** la línea `ls` del respaldo, la salida de `httpd -t` y las tres líneas de `curl`.

### Paso 9 · Después de publicar. Arranque al reinicio (opcional, con OK)

```bash
sudo systemctl enable madygraf-web
```

- Esperado: `Created symlink ...`. Pegar esa línea.

### Rollback (en cualquier paso)

1. Quitar el proxy del vhost: rollback de la sección 5 (restaurar el `.bak-…`, `httpd -t`,
   `apachectl graceful`). Esto deja el vhost como estaba antes del cambio.
2. Parar la app:

   ```bash
   sudo systemctl stop madygraf-web
   sudo systemctl disable madygraf-web
   ```
3. Verificar: `curl -4 -sI https://madygraf.com/ | head -1`. Pegar la línea.
4. No borrar `/opt/www-madygraf` ni `/etc/www-madygraf/`: quedan para diagnóstico.

### Qué pegar de vuelta (resumen)

Por paso, lo indicado arriba. Nunca pegar `madygraf.env` ni `~/.htaccess` completos.
