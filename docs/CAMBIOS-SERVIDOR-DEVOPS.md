# Cambios de servidor que dependen de DevOps

Lista corta de lo que el código de `www-madygraf` no puede resolver solo. Cada punto lo ejecuta DevOps en el VPS
**con OK previo del dueño** (comprobar `curl -4` a `madypack.com.ar` antes y después; hacer respaldo y tener rollback).
Nada de esto se aplica desde este repo.

> **Contexto (inventario corregido de DevOps):** madygraf.com **pasa por Cloudflare**. Lo que el público ve (cabeceras, bloqueos) lo decide
> Cloudflare primero; el origen (el VPS) solo lo ven Cloudflare y quien entre directo por su IP. Cada punto abajo aclara a quién alcanza.

## 1. `--no-server-header` en uvicorn (unidad `madygraf-web.service`)
- **Qué:** agregar `--no-server-header` a la línea `ExecStart` de la unidad instalada. La plantilla `deploy/madygraf-web.service`
  del repo ya lo lleva (en `main`, commit `0d79794`); en el servidor lo aplica DevOps.
- **Por qué:** uvicorn responde `server: uvicorn`. Es defensa en profundidad: para el público la cabecera `server` la reemplaza Cloudflare;
  este cambio solo importa para quien accede directo al origen.
- **Después:** `systemctl daemon-reload && systemctl restart madygraf-web`; verificar `curl -sI http://127.0.0.1:8010/health`
  (sin cabecera `server`) y `/salud` por loopback.
- **Rollback:** restaurar la unidad respaldada y reiniciar.
- **Orden:** el cambio de la plantilla en el repo puede ir en un PR aparte; no se despliega solo.

## 2. Apache: `X-Forwarded-For` con la IP del visitante (ya verificado, sin cambio pendiente)
- **Estado:** DevOps lo verificó: uvicorn corre con `--proxy-headers --forwarded-allow-ips=127.0.0.1` y toma la IP más a la derecha que no es
  de confianza, la que agrega Apache; un XFF falso del cliente no la reemplaza. De eso dependen el límite de envíos por IP y que `/salud`
  no exponga el commit por el proxy público (el commit solo se muestra a loopback). Solo se vuelve a comprobar si cambia la unidad o el vhost.
- **Verificar:** `curl -4 https://<dominio>/salud` no debe traer `commit`; la consulta local sí.
- **Reverificación (28/11/2026, DevOps, prueba real):** un GET con `X-Forwarded-For: 203.0.113.77` (IP de documentación) a través de
  Cloudflare dio 200, sin formularios y sin cambios. El log de uvicorn registró como cliente la IP real de origen de la petición y no la falsa;
  el access_log de Apache registró la IP del cliente resuelta por `mod_remoteip`. La unidad instalada lleva `--proxy-headers
  --forwarded-allow-ips=127.0.0.1`; el vhost solo hace `ProxyPass` a `127.0.0.1:8010` (`mod_proxy_http` agrega la IP al `X-Forwarded-For`);
  `mod_remoteip` usa `RemoteIPHeader CF-Connecting-IP` con los rangos de Cloudflare como proxies de confianza; el puerto 443 solo acepta Cloudflare.
  **Límites:** no se imprimió el `X-Forwarded-For` crudo que recibe uvicorn; la prueba no cubre un acceso directo al origen por IP
  (el firewall solo deja pasar Cloudflare en 80/443, pero iptables no se pudo leer: a confirmar con root). Datos informados por DevOps
  a la orquestadora; esta nota los registra como evidencia.

## 3. Apache: ocultar la versión del servidor
- **Qué:** `ServerTokens Prod` y `ServerSignature Off` en la configuración de Apache/Ferozo, si el panel lo permite.
- **Por qué:** misma razón que el punto 1: solo se ve en el acceso directo al origen (Cloudflare lo reemplaza para el público).

## 4. Cabeceras de caché de los 410/404 (opcional, a evaluar)
- **Qué:** que Apache no cachee las respuestas 410 de `/prize*`; hoy la app manda `X-Robots-Tag: noindex, nofollow`.
- **Estado:** solo si DevOps ve carga de spam en los logs; no hay urgencia.

## 5. Apache: cortar los sondeos antes del ProxyPass
- **Qué:** pegar este bloque en el `<VirtualHost>` de madygraf, **antes** de `ProxyPass`. Cada regla responde 403 sin llegar a uvicorn.
  Las reglas de este bloque están fijadas por `tests/test_reglas_apache.py`: el test lee las líneas `RewriteRule` de abajo y comprueba
  que no tocan ninguna página, nota, adjunto, redirección, `/salud` ni `/prize*` reales, y que sí cortan los sondeos conocidos.
  Si cambian, se cambian acá y el test sigue valiendo.

  ```apache
  RewriteEngine On
  RewriteRule "^/wp-(admin|includes|json)(/|$)" - [F,NC,L]
  RewriteRule "^/wp-(login|signup|cron|config|trackback|comments-post|mail)" - [F,NC,L]
  RewriteRule "^/wp-content/(plugins|themes|mu-plugins|upgrade)/" - [F,NC,L]
  RewriteRule "^/xmlrpc" - [F,NC,L]
  RewriteRule "^/(phpmyadmin|pma|cgi-bin|vendor)(/|$)" - [F,NC,L]
  RewriteRule "(^|/)\.(?!well-known(/|$))" - [F,L]
  RewriteRule "\.php[0-9]?(/|$)" - [F,NC,L]
  ```
- **No cortan:** `/wp-content/uploads/` (adjuntos), `/prize*` (lo responde la app con 410), `/salud`, `/health`, `/static/`, `.well-known`.
- **Orden:** `RewriteRule` de contexto vhost se evalúa antes que `ProxyPass`; igual hay que probarlo (abajo). Si `ProxyPass` ganara,
  se agrega `ProxyPass /wp-admin !` y equivalentes.
- **Antes:** respaldo del vhost (`cp -p ... .bak-AAAAMMDD-HHMMSS`) y `curl -4 -sI https://madypack.com.ar/` (producción).
- **Probar:** `/opt/apache/bin/httpd -t`; recargar con `graceful`; luego `curl -4 -s -o /dev/null -w '%{http_code}\n'` a:
  `/` , `/contacto/`, `/salud`, `/wp-content/uploads/2015/11/bg01.jpg` → 200; `/prize/x` → 410; `/wp-login.php`, `/xmlrpc.php`,
  `/.env`, `/.git/config`, `/wp-admin/`, `/phpmyadmin/`, `/x.php` → 403.
- **Rollback:** restaurar el `.bak`, `httpd -t`, `graceful`, repetir `curl -4` a `/`.

## 6. fail2ban: de `dummy` a bloqueo, solo para el log de madygraf
- **Aclaración importante (Cloudflare):** fail2ban lee la IP real (mod_remoteip con `CF-Connecting-IP`), pero banea con `iptables`, y eso solo corta a
  quien entra **directo al origen**. Quien llega por Cloudflare entra desde IP de Cloudflare: para cortarlo hay que bloquear **en Cloudflare**
  (acción de fail2ban que use la API de Cloudflare, o reglas WAF / Rate Limiting en el panel; ver sección 8). El token de API sería un
  **secreto** (nunca por chat ni en el repo) y el cambio es **decisión del dueño**. Con iptables solo, el beneficio se limita al tráfico directo
  (ver 9 para medir cuánto es).
- **Qué:** en `jail.local`, para `apache-botsearch` y `apache-noscript`: `action = iptables-multiport` (o la acción de bloqueo que use el
  servidor; hoy es `dummy`), `logpath` apuntando **solo** al log de acceso/errores del vhost de madygraf, `maxretry = 5`, `findtime = 10m`,
  `bantime = 1h`, `ignoreip = 127.0.0.1/8 ::1 <IP del dueño y de DevOps>`.
- **TODO-VERIFICAR (DevOps):** ruta real del log del vhost y acción de bloqueo disponible; con firewall propio, que la acción no pise reglas.
- **Probar:** `fail2ban-regex <log> /etc/fail2ban/filter.d/apache-botsearch.conf` (debe contar los 404 de sondeo y ningún acierto legítimo),
  `fail2ban-client -d`, recargar solo el jail (`fail2ban-client reload apache-botsearch`) y `fail2ban-client status apache-botsearch`.
  Probar con una IP propia de prueba y desbloquearla: `fail2ban-client set apache-botsearch unbanip <IP>`.
- **Rollback:** restaurar `jail.local` respaldado, `fail2ban-client reload`, `fail2ban-client status` (sin bloqueos).

## 7. logrotate: `graceful` en lugar de `restart`
- **Qué:** en el postrotate de Apache, cambiar `restart` por `graceful` (no corta las conexiones en curso).
- **Probar:** `logrotate -d /etc/logrotate.d/<archivo>` (simulación) y, tras la rotación, `curl -4` a `/` y que el log nuevo reciba líneas.
- **Rollback:** restaurar el archivo respaldado.

## 8. Opciones en Cloudflare (DECISIÓN DEL DUEÑO; no se aplican sin su OK)
Mismas rutas que fijan `tests/test_reglas_apache.py` y `tests/test_sondeos.py`; ninguna toca páginas, notas, adjuntos, `/salud` ni `/prize*`.
- **WAF, regla personalizada (acción Block)**, expresión equivalente a las reglas de Apache del punto 5:
  `(http.request.uri.path matches "^/wp-(admin|includes|json)(/|$)") or (http.request.uri.path matches "^/wp-(login|signup|cron|config|trackback|comments-post|mail)") or (http.request.uri.path matches "^/wp-content/(plugins|themes|mu-plugins|upgrade)/") or (starts_with(lower(http.request.uri.path), "/xmlrpc")) or (http.request.uri.path contains "/." and not starts_with(http.request.uri.path, "/.well-known/")) or (lower(http.request.uri.path) matches "\\.php[0-9]?(/|$)") or (lower(http.request.uri.path) matches "^/(phpmyadmin|pma|cgi-bin|vendor)(/|$)")`
  (Cloudflare usa RE2, sin lookahead: los segmentos ocultos `.env`, `.git`, etc. se cortan con `contains "/."` salvo `/.well-known/`.)
- **Rate Limiting por IP:** p. ej. 30 peticiones a esas mismas rutas en 10 minutos por IP, acción Block o Managed Challenge por 1 hora.
  Verificar antes con el modo Log, si el plan lo permite.
- **Probar:** los mismos `curl -4` del punto 5 contra el dominio público (200 en legítimas, bloqueo en sondeos) y mirar Security > Events.
- **Rollback:** desactivar la regla en el panel (inmediato).

## 9. Medir cuánto llega directo al origen (propuesta previa)
- **Qué:** cambiar el formato del log de madygraf a `combined_cip` (incluye la IP del cliente real y la de la conexión), para ver qué parte del
  tráfico no pasa por Cloudflare. Cambio de Apache; respaldo, `httpd -t`, `graceful` y rollback como en el punto 5.
- **Para qué:** decide si vale la pena el punto 10 y cuánto aporta fail2ban con iptables.

## 10. Restringir 80/443 del origen a los rangos de Cloudflare (DECISIÓN DEL DUEÑO; propuesta)
- **Qué:** que el firewall del VPS acepte 80/443 solo desde los rangos publicados de Cloudflare, para que nadie pueda saltearlo.
- **Revisar antes:** validación ACME/Let's Encrypt (si usa HTTP-01 desde fuera), el panel Ferozo, y otros subdominios o servicios del mismo
  servidor que no pasen por Cloudflare (por ejemplo `vault.madygraf.com`), para no dejarlos inaccesibles. Mantener los rangos actualizados.
- **Riesgo:** toca firewall y accesos (decisión del dueño). Con respaldo de reglas y acceso de consola a mano para revertir.
- **Rollback:** restaurar las reglas de firewall respaldadas.

## No hay que hacer en el servidor
Las rutas del sitio viejo (410, 404, redirecciones, queries de WordPress) viven en la app: se resuelven con código y despliegue normal.
