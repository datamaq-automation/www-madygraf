# Cambios de servidor que dependen de DevOps

Lista corta de lo que el código de `www-madygraf` no puede resolver solo. Cada punto lo ejecuta DevOps en el VPS
**con OK previo del dueño** (comprobar `curl -4` a `madypack.com.ar` antes y después; hacer respaldo y tener rollback).
Nada de esto se aplica desde este repo.

## 1. `--no-server-header` en uvicorn (unidad `madygraf-web.service`)
- **Qué:** agregar `--no-server-header` a la línea `ExecStart` (hoy: `... --proxy-headers --forwarded-allow-ips=127.0.0.1`).
  `deploy/madygraf-web.service` del repo es la plantilla; el cambio real es en la unidad instalada.
- **Por qué:** uvicorn responde `server: uvicorn`; no hace falta decirle a nadie qué servidor corre.
- **Después:** `systemctl daemon-reload && systemctl restart madygraf-web`; verificar `curl -sI http://127.0.0.1:8010/health`
  (sin cabecera `server`) y `/salud` por loopback.
- **Rollback:** restaurar la unidad respaldada y reiniciar.
- **Orden:** el cambio de la plantilla en el repo puede ir en un PR aparte; no se despliega solo.

## 2. Apache: `X-Forwarded-For` con la IP del visitante
- **Qué:** confirmar que el vhost manda `X-Forwarded-For` (ver `docs/DEPLOY.md`, TODO-VERIFICAR). De eso dependen el límite
  de envíos por IP y que `/salud` no exponga el commit por el proxy público (el commit solo se muestra a loopback).
- **Verificar:** `curl -4 https://<dominio>/salud` no debe traer `commit`; la consulta local sí.

## 3. Apache: ocultar la versión del servidor
- **Qué:** `ServerTokens Prod` y `ServerSignature Off` en la configuración de Apache/Ferozo, si el panel lo permite.
- **Por qué:** misma razón que el punto 1, del lado del proxy público.

## 4. Cabeceras de caché de los 410/404 (opcional, a evaluar)
- **Qué:** que Apache no cachee las respuestas 410 de `/prize*`; hoy la app manda `X-Robots-Tag: noindex, nofollow`.
- **Estado:** solo si DevOps ve carga de spam en los logs; no hay urgencia.

## No hay que hacer en el servidor
Las rutas del sitio viejo (410, 404, redirecciones, queries de WordPress) viven en la app: se resuelven con código y despliegue normal.
