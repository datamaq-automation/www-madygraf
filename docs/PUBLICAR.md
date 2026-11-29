# Publicar madygraf.com: checklist de salida de la contención

Orden de pasos. Cada paso dice quién lo hace:
- **[DUEÑO]** decide o da un dato, o aprueba un cambio en el servidor.
- **[DEVOPS]** ejecuta en el VPS, con OK previo del dueño.
- **[PC]** se hace en el repo local, sin servidor.

Detalle técnico: `docs/DEPLOY.md` (opción B del proxy, verificación, rollback) y `docs/SYSTEMD.md`
(unidad endurecida). Este documento no los repite; los referencia.

Regla general: no tocar el servidor sin OK previo del dueño. Si un paso falla, ir al rollback
(sección 9) antes de seguir.

## 0. Datos que da el dueño (antes de empezar)

| Dato | Para qué | Quién |
|---|---|---|
| Origen público exacto: `https://madygraf.com` o `https://www.madygraf.com` | `SITE_BASE_URL`; el chequeo de `Origin` depende de que coincida | DUEÑO |
| Hosts reales que atiende el proxy (ej. `madygraf.com,www.madygraf.com`) | `ALLOWED_HOSTS` | DUEÑO + DEVOPS |
| Servidor SMTP: `SMTP_HOST`, `SMTP_PORT` (587 o 465), `SMTP_USER`, `SMTP_PASSWORD` | Envío de formularios | DUEÑO (la contraseña nunca en el repo ni en el chat) |
| `SMTP_FROM` y `SMTP_TO` (casilla que recibe los formularios) | Remitente y destinatario | DUEÑO |
| Teléfono y horario para las páginas que los muestran | Contenido público | DUEÑO |
| Catálogo PDF (archivo o enlace) | Página de productos | DUEÑO |
| Revisión legal de la política de privacidad (borrador) y sus campos | Publicación de la política | DUEÑO |
| Usuario de servicio (propuesto `madygraf-app`) y ruta de instalación | Unidad systemd | DUEÑO + DEVOPS |
| Si Cloudflare va delante, y su modo SSL | DNS y proxy público | DUEÑO |
| Respuestas a las decisiones abiertas: control de tiempo, captcha, CSP con dominios | Ajustes de formularios | DUEÑO |

## 1. Repo: release listo [PC]

1. `main` en el commit a desplegar, con CI verde (pytest, paquete y SHA256).
2. Tests locales: `./scripts/ci.sh` sale con 0.
3. Anotar el hash del release: lo usa el paso 4 para comprobar el despliegue.

## 2. Servidor: usuario y directorios [DEVOPS, con OK del dueño]

1. Crear el usuario de servicio (sin shell, sin home) y los directorios de `docs/DEPLOY.md` §2.
2. Desplegar el paquete del release y verificar su SHA256 (`docs/DEPLOY.md` Paso 2).
3. Crear el entorno virtual con `requirements.txt` por hash (`docs/DEPLOY.md` Paso 3).

## 3. Entorno y unidad [DEVOPS, con OK del dueño]

1. Crear `/etc/www-madygraf/madygraf.env` (root:madygraf-app, 0640) con:
   - `SITE_BASE_URL` (obligatoria: la app no arranca sin ella).
   - `ALLOWED_HOSTS` con los hosts reales, si el proxy ya manda el `Host` público.
   - `FORMULARIOS_HABILITADOS=false` hasta el paso 8.
   - `COOKIE_SECURE` no hace falta: su default `true` es el correcto en HTTPS.
   - Bloque `SMTP_*` solo cuando el dueño lo haya dado (paso 0).
2. Instalar `deploy/madygraf-web.service` en `/etc/systemd/system/`, `daemon-reload`.
3. Arrancar **solo en loopback** (`127.0.0.1:8010`). Comprobar:
   - `curl -4 http://127.0.0.1:8010/salud` devuelve `"estado":"ok"` y el commit esperado.
   - `systemd-analyze verify` sin errores con las rutas reales.

## 4. Proxy: Apache hacia uvicorn [DEVOPS, con OK del dueño]

1. Aplicar la opción B de `docs/DEPLOY.md` §5 (vhost `madygraf.com.conf`), con su `.bak-…`.
2. `httpd -t` antes de recargar. Recargar con `apachectl graceful` solo cuando el dueño lo apruebe.
3. El proxy manda `X-Forwarded-For` con la IP del visitante (verificado por DevOps el 28/11/2026 con una prueba real; ver
   `docs/CAMBIOS-SERVIDOR-DEVOPS.md`). Volver a comprobarlo si cambia la unidad o el vhost: el límite de
   formularios (5 por hora, por /64 en IPv6) depende de eso (`docs/DEPLOY.md` §9).
4. Con Cloudflare delante: `mod_remoteip` con los rangos de Cloudflare como confiables (procedimiento y verificación en `docs/DEPLOY.md` §5, «Cloudflare delante»). La app no lee
   `CF-Connecting-IP`; Apache resuelve la IP y la pasa como `X-Forwarded-For`.
5. Límite de tasa general (escaneos, fuerza bruta): va en Apache, no en la app.

## 5. DNS y Cloudflare [DUEÑO decide; DEVOPS aplica si corresponde]

1. Elegir el origen público: apex o `www`. Debe coincidir con `SITE_BASE_URL`; si no, los
   formularios responden 403 por `Origin`.
2. Modo SSL: `Full (strict)`, con certificado válido en el origen.
3. Desactivar Email Obfuscation y Rocket Loader. Inyectan scripts inline que la CSP bloquea.
4. Si se usa captcha (decisión abierta), la CSP necesita los dominios del proveedor. No agregarlos sin decisión.

## 6. HSTS [DEVOPS, después de verificar HTTPS]

1. HSTS no lo pone la app. Hoy lo responde Cloudflare (`max-age=0`, verificado 28/11/2026) y el
   origen no lo manda. Decisión del dueño (28/11/2026, issue #38), en dos pasos y **en Cloudflare**, no en Apache:
   - **Paso 1:** `max-age=300`, sin `includeSubDomains` ni `preload`. Se aplica y se verifica primero.
   - **Paso 2:** `max-age=15552000` (6 meses), sin `includeSubDomains` ni `preload`. **Pendiente de autorización del dueño**,
     después de comprobar que el paso 1 no dio problemas. No se aplica antes.
   - Rollback de cualquiera de los dos: volver a `max-age=0` en Cloudflare.
   La propuesta de Apache de `docs/DEPLOY.md` §5 no se aplica mientras HSTS esté en Cloudflare: no activar HSTS en los dos lados.
2. Verificar con `curl -4 -sI https://madygraf.com/`: HSTS aparece una sola vez, con el `max-age` del paso aplicado
   y sin `includeSubDomains` ni `preload`.

## 7. Verificación previa a los formularios [DEVOPS]

1. Sin formularios: `SMOKE_SIN_SMTP=1 scripts/smoke.sh http://127.0.0.1:8010` sale con 0.
2. Desde afuera, `curl -4`: `/` 200; `/wp-login.php` 404; `/prize-x` 410; `/contacto/` 200 con
   `FORMULARIOS_HABILITADOS=false` responde 503.
3. Cabeceras: las siete de la app aparecen una vez (`curl -sI`).

## 8. Activar formularios [DUEÑO aprueba; DEVOPS aplica]

1. Con SMTP cargado en el entorno, probar un envío a `SMTP_TO` desde la PC del dueño.
   Usar una casilla de prueba y avisar antes: el envío es real.
2. Si el correo llega: `FORMULARIOS_HABILITADOS=true`, `systemctl restart madygraf-web`.
3. Probar: POST sin token → 403; POST con `Origin` ajeno → 403; POST válido → 303 y un correo.
4. Revisar `journalctl -u madygraf-web`: solo nombre de formulario y resultado, sin datos personales.

## 9. Rollback [DEVOPS, con OK del dueño]

1. Restaurar el vhost `.bak-…` de la contención, `httpd -t`, `apachectl graceful`.
2. `systemctl stop madygraf-web` y `systemctl disable madygraf-web` si se habilitó.
3. Verificar `curl -4 -sI https://madygraf.com/`. Si sigue caído, revisar con el dueño antes de tocar nada más.
4. No borrar `/etc/www-madygraf/` ni el código: quedan para diagnóstico.

## 10. Decisiones que siguen abiertas [DUEÑO]

- Control de tiempo mínimo en los formularios (hoy solo honeypot).
- Captcha (proveedor y dominios de CSP).
- Origen público: apex o `www`.
- Confirmación al visitante: hoy no se envía ninguna. Si se agrega, es decisión del dueño.
