# Reconstruir www-madygraf desde cero

Runbook para levantar la app en una máquina nueva a partir del repo. Todo el contenido publicado está versionado
(`data/content/` y `static/`); no hay base de datos. Los detalles del instalador y del servidor están en
`deploy/LEEME.md`: este documento no los repite, solo dice el orden.

Qué NO tiene el repo: `legacy/` (material crudo del sitio viejo, no versionado), secretos (`.env`, credenciales SMTP),
ni la configuración real de `/etc/www-madygraf/`. Eso se reconstruye aparte (ver "Qué falta").

## 1. Requisitos

- Python 3.12 (`python3.12 --version` debe dar 3.12.x). En el servidor de referencia (AlmaLinux 8.10) el Python
  del sistema es 3.6 y no sirve.
- `git`, y acceso de lectura al repo `datamaq-automation/www-madygraf`.

## 2. Clonar en un checkout limpio

```bash
git clone https://github.com/datamaq-automation/www-madygraf.git
cd www-madygraf
git checkout main          # o el commit que se quiera reconstruir
git rev-parse HEAD         # anotar el commit: /salud lo devuelve después
```

## 3. Entorno de Python

Las dependencias se instalan por hash (pip primero, después el lock). Es el mismo orden que usa el CI.

```bash
python3.12 -m venv venv
./venv/bin/python -m pip install --only-binary=:all: --require-hashes -r requirements-pip.txt
./venv/bin/python -m pip install --only-binary=:all: --require-hashes -r requirements.txt
```

## 4. Verificar antes de arrancar

```bash
./scripts/ci.sh            # pytest (y ruff si está configurado); sale con 0 solo si todo pasa
```

Si algún test falla, no seguir: el contenido o la configuración no son válidos.

## 5. Variables de entorno de la app

Sin estas variables, `create_app` no arranca (`SITE_BASE_URL` es obligatoria). El archivo de referencia es
`deploy/madygraf.env.ejemplo`. En el servidor va en `/etc/www-madygraf/madygraf.env` (root:madygraf-app 0640).

| Variable | Obligatoria | Nota |
|---|---|---|
| `SITE_BASE_URL` | sí | Origen público exacto, por ejemplo `https://madygraf.com`. |
| `FORMULARIOS_HABILITADOS` | no | Por defecto `false`. Con `false` los formularios no envían nada. |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_TO` | solo si se habilitan formularios | Secretos: nunca en el repo ni en el release. |
| `ALLOWED_HOSTS` | no | Hosts aceptados. Vacía: sin filtro de host. Ver `docs/DEPLOY.md` §3. |
| `FORMULARIOS_TOPE_DIARIO`, `FORMULARIOS_TOPE_POR_CORREO` | no | Topes de envío. |

## 6. Arrancar (prueba local, sin servicio)

```bash
SITE_BASE_URL=https://madygraf.com ./venv/bin/python -m uvicorn src.infrastructure.fastapi.main:app \
  --host 127.0.0.1 --port 8010 --proxy-headers --forwarded-allow-ips=127.0.0.1 --no-server-header
```

En producción no se arranca a mano: lo hace la unidad `madygraf-web.service` con el instalador (ver abajo).

## 7. Despliegue en el servidor

El despliegue automático (paquete por commit, verificación SHA256, release atómico, `current`, reinicio y
rollback al release anterior) está en `deploy/LEEME.md`, sección "Flujo" y "Pasos para DevOps". Requiere
OK del dueño. Ninguno de esos pasos se hace desde este runbook.

## 8. Verificación después de levantar

Desde la máquina donde corre la app (loopback):

```bash
curl -s http://127.0.0.1:8010/salud          # {"estado":"ok","commit":"<commit>"} solo por loopback
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8010/
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8010/index.php   # 410
SMOKE_SIN_SMTP=1 scripts/smoke.sh http://127.0.0.1:8010                    # sale con 0
```

El `commit` de `/salud` tiene que coincidir con el que se anotó en el paso 2.
Desde afuera, `madygraf.com` responde 200 (comprobado el 17/12/2026 con `scripts/verificar-sitio.sh`). Cualquier
cambio de vhost de Apache sigue siendo paso manual del dueño (`docs/DEPLOY.md` §5).

## 9. Qué falta para una reconstrucción completa

- **`legacy/`**: material crudo del sitio viejo, no versionado. Si se pierde, se pierde el inventario de adjuntos
  y los hallazgos. Dónde se respalda lo decide el dueño.
- **Secretos y configuración real**: `/etc/www-madygraf/*.env`, credenciales SMTP y `instalar.env`. Se recrean
  desde los ejemplos; los valores reales los carga el dueño o DevOps, nunca el repo.
- **Respaldo del servidor**: no hay procedimiento escrito todavía (ver `docs/INCIDENTES.md`, pendientes).
- **Política de privacidad**: el texto publicado está en `data/content/paginas/politica-de-privacidad.yml`
  y pasa por revisión legal antes de ser definitivo.
