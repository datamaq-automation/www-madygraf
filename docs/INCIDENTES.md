# Respuesta a incidentes

Procedimiento mínimo para www-madygraf y su despliegue. Es un documento de trabajo, no una certificación.
No se escriben aquí IPs, credenciales, hashes de llaves ni contenido de logs con datos de visitantes.

## Procedimiento

1. **Detectar.** Fuentes: el informe diario de parte-diario (ciberdefensa, errores 5xx, sospechosas, certificados),
   el chequeo de salud del despliegue (`/salud` por loopback) y el aviso de cualquier persona que use el sitio.
2. **Contener.** Según el caso, en este orden: dejar de enviar (formularios apagados con `FORMULARIOS_HABILITADOS=false`),
   volver al release anterior (`deploy/instalar.sh --revertir`, ver `deploy/LEEME.md`), o bloquear en el proxy.
   Cualquier cambio en el servidor lleva el OK previo del dueño.
3. **Evidencia.** Antes de borrar o reemplazar nada, guardar copia de: el release afectado (commit y hash), los logs
   relevantes y el estado de servicios. No borrar `/root/evidencia-*` ni `/root/bajas/`.
4. **Comunicar.** El incidente lo conoce el dueño desde la sesión orquestadora. El texto público (si hace falta) lo decide el dueño.
   No se publica detalle técnico del ataque en el sitio.
5. **Cerrar.** Registrar en la tabla de abajo: fecha, qué pasó, qué se hizo, estado. Si quedan pendientes, abrir un issue.
   Revisar si el hallazgo cambia algún procedimiento de este documento o de `docs/DEPLOY.md`.

## Roles

- **Dueño:** decide comunicación pública, producción, secretos y cambios en el servidor.
- **Orquestadora:** coordina, verifica el estado real y deja el registro actualizado.
- **DevOps (servidor):** ejecuta contención y evidencia en el VPS, con OK del dueño.
- **Repo (sesiones de desarrollo):** reproduce en tests, prepara el fix y el registro.

## Registro

| Fecha | Incidente | Qué se hizo | Estado |
|---|---|---|---|
| 2026-10-21 | El WordPress de madygraf.com fue comprometido (wp2shell). Se bloqueó PHP y el sitio quedó en 503. | El sitio se reemplazó por www-madygraf: solo contenido real, mismos slugs, 410 para spam `/prize*`, 404 para `wp-admin`, `wp-login.php` y `xmlrpc.php`. El detalle técnico y el informe no técnico están en la guía del repo padre (`CLAUDE.md` de `mady`, sección del incidente). | Contenido reemplazado. Pendientes en `docs/DEPLOY.md` §9 y en la guía. |
| 2026-10-22 | Aviso de seguridad de python.org sobre `pip` y `certifi`. Una raíz de la autoridad emSign quedó bloqueada en el almacén del sistema. | Se instala `pip` con el hash verificado y se fija `certifi==2026.10.19` (`requirements.txt`). Ver la nota en `docs/DEPLOY.md`. | Resuelto en el servidor. |
| 2026-11-10 | Un deploy (`7d374c6`) fue revertido por fallo del chequeo de salud. | El instalador manda `Host: madygraf.com` para el chequeo, sin depender de `ALLOWED_HOSTS`. Ver `docs/DEPLOY.md` §9. | Resuelto. |

## Pendientes conocidos

- Procedimiento de rotación de credenciales SMTP (no existe todavía; ver el inventario de evidencia).
- Alerta por fallo de envío de formulario: hoy solo queda en el journal (`envio_fallido`).
