# Secretos y configuración sensible de madygraf

Inventario de lo que es secreto o sensible, con **nombres y ubicación, sin valores**. Ningún valor va al repo,
a un PR, a un chat ni a un `SendMessage`. Cierra la brecha "sin procedimiento de rotación" del inventario ISO
(`docs/INCIDENTES.md`, pendientes).

## Inventario

| Elemento | Tipo | Dónde vive | Quién lo carga | Permisos esperados |
|---|---|---|---|---|
| `SMTP_PASSWORD` | **Secreto** | `/etc/www-madygraf/madygraf.env` (servidor) | Dueño o DevOps | `root:madygraf-app 0640` |
| `SMTP_USER` | Sensible (identifica la casilla) | igual que arriba | Dueño o DevOps | igual |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_FROM`, `SMTP_TO` | Configuración (no secreta) | igual | Dueño o DevOps | igual |
| `FORMULARIOS_HABILITADOS` | Configuración | igual | Dueño o DevOps | igual |
| `SITE_BASE_URL` | Configuración pública (origen) | igual | DevOps (el dueño decide apex o www) | igual |
| `ALLOWED_HOSTS` | Configuración | igual | DevOps | igual |
| `FORMULARIOS_CONTADOR` | Ruta (no secreta) | igual | DevOps, con OK del dueño | igual |
| `FORMULARIOS_TOPE_DIARIO`, `FORMULARIOS_TOPE_POR_CORREO` | Configuración | igual | Dueño o DevOps | igual |
| Clave CSRF | **Secreto en memoria**. No existe en configuración: se genera al azar al arrancar (`src/infrastructure/fastapi/csrf.py`). | Solo memoria del proceso | El propio proceso | No aplica |
| `MADYGRAF_SSH_KEY` | **Secreto** (llave privada del despliegue) | GitHub Actions, secreto del repo | Dueño | No aplica |
| `MADYGRAF_HOST_KEY` | Sensible (huella del servidor) | GitHub Actions, secreto del repo | Dueño | No aplica |
| `MADYGRAF_HOST`, `MADYGRAF_PORT` | Configuración de conexión | GitHub Actions, secretos del repo | Dueño | No aplica |
| Llave pública del despliegue | Pública, pero controla el acceso | `authorized_keys` de la cuenta `deploy-madygraf` (servidor) | DevOps | Solo la cuenta de despliegue |
| `MADYGRAF_DEPLOY_HABILITADO` | Variable de GitHub (no secreta) | GitHub Actions | Dueño | No aplica |
| Contraseñas de la cuenta de hosting y del panel | **Secreto** | Fuera del repo (gestor del dueño) | Dueño | No aplica |

Verificado en el repo: no hay valores de secretos versionados (búsqueda de patrones `PASSWORD`, `SECRET`, `TOKEN`
y bloques de llaves privadas: 0 coincidencias). `deploy/madygraf.env.ejemplo` y `deploy/instalar.env.ejemplo` solo
traen nombres, sin valores.

## Rotación

### SMTP (`SMTP_PASSWORD`)

1. **Generar** una contraseña nueva en el proveedor de correo, sin mostrarla en ningún chat ni log.
2. **Cargar** en el servidor editando solo esa línea de `/etc/www-madygraf/madygraf.env`, con un editor, sin `echo`
   ni historial de shell. Verificar después que los permisos siguen en `root:madygraf-app 0640`.
3. **Reiniciar** `madygraf-web.service` (requiere OK del dueño). El proceso lee el entorno solo al arrancar.
4. **Verificar:** `systemctl is-active madygraf-web` → `active`; `curl -s http://127.0.0.1:8010/salud` → `{"estado":"ok",...}`.
   Probar el envío con un formulario de prueba solo si el dueño lo pide (manda un correo real).
5. **Revocar** la contraseña anterior en el proveedor, una vez confirmado que la nueva funciona.
6. **Registrar** la fecha de rotación en el registro de `docs/INCIDENTES.md` (sin el valor).

### Llave de despliegue (`MADYGRAF_SSH_KEY` y `authorized_keys`)

1. **Generar** un par nuevo en una máquina del dueño. La privada no sale de ahí.
2. **Agregar** la pública nueva a `authorized_keys` de `deploy-madygraf` en el servidor, **junto a** la anterior,
   con su `command=` y sus restricciones (DevOps, con OK del dueño).
3. **Actualizar** el secreto `MADYGRAF_SSH_KEY` en GitHub (dueño).
4. **Verificar** con un despliegue del último commit de `main` con CI en verde (o con `instalar.sh` del commit vigente).
5. **Quitar** la pública anterior de `authorized_keys` y revocar la privada anterior.

### Huella del servidor (`MADYGRAF_HOST_KEY`)

Se cambia solo si cambia la llave del servidor. Confirmar la huella por un canal distinto del que trajo el cambio.

### Clave CSRF

No hay nada que rotar en configuración. Reiniciar el servicio la regenera; los formularios abiertos en ese momento
pierden su token y hay que volver a cargarlos.

## Sospecha de filtración

1. **No copiar el valor** en ningún chat, PR, issue ni log. Describir solo el hecho.
2. **Revocar primero**, antes de investigar: contraseña SMTP en el proveedor, llave de despliegue en `authorized_keys`
   y en GitHub.
3. **Rotar** según los pasos de arriba. Con llave comprometida, cortar el acceso de la anterior antes de desplegar.
4. **Revisar** los registros de acceso y de despliegue del período sospechoso (solo conteos y fechas).
5. **Avisar** al dueño desde la sesión orquestadora y abrir el registro en `docs/INCIDENTES.md`, siguiendo su
   procedimiento (detectar, contener, evidencia, comunicar, cerrar).
6. **Evidencia:** conservar la lista de quién y cuándo tuvo acceso. No borrar `/root/evidencia-*` ni `/root/bajas/`.

## Qué no es secreto

- `SITE_BASE_URL`, `ALLOWED_HOSTS`, `FORMULARIOS_HABILITADOS` y `FORMULARIOS_CONTADOR` son configuración: se pueden
  mostrar en la documentación. Pero siguen siendo cambios de servidor y requieren OK del dueño.
- La política de privacidad y los datos de contacto publicados en el sitio no son secretos.
