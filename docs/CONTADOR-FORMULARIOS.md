# Contador de formularios (escritor)

Implementa el contrato de `docs/contador-formularios.md` del repo **parte-diario**: la app escribe
`formularios.json` con conteos agregados por día, y parte-diario lo lee para avisar de envíos fallidos.
Este documento describe el lado de www-madygraf y lo que falta en el servidor.

## Qué hace la app

- **Activación:** variable `FORMULARIOS_CONTADOR` con la ruta del archivo. **Vacía por defecto:** no escribe nada.
- **Contenido:** solo conteos por día (hora de Argentina, UTC-3) y por clave de formulario. Ni correos, teléfonos,
  nombres, IPs, cookies ni texto libre. Una clave que no cumple `[a-z0-9][a-z0-9_-]{0,31}` se cuenta como `otro`.
- **Formato:** `{"version":1,"generado":"<ISO con zona>","dias":{"AAAA-MM-DD":{"enviados","fallidos",
  "por_formulario":{clave:{"enviados","fallidos"}},"bloqueados":{"tope","limite"}}}}`.
- **Retención:** últimos 35 días. Siempre están ayer y hoy, aunque estén en cero.
- **Cuándo escribe:** al arrancar, y cada 60 s si hubo eventos o cambió el día. La escritura corre en un hilo de
  fondo: el formulario nunca espera al disco.
- **Escritura atómica:** temporal en el mismo directorio, `fsync` y `rename`. Modo `0640`.
- **Errores:** cualquier fallo al escribir o al contar se registra en el log y se ignora. La respuesta del
  formulario no cambia.
- **Reinicio:** al arrancar carga el archivo existente, así que no se pierden los conteos del día.

Código: `src/application/contador_formularios.py` (lógica pura, reloj y escritor inyectables),
`src/adapters/contador_archivo.py` (escritura atómica), `src/application/formularios.py` (método `_cerrar`),
`src/infrastructure/fastapi/app.py` (`_contador_si_configurado`). Tests: `tests/test_contador_formularios.py`.

## Lo que falta en el servidor (plan de DevOps, con OK previo del dueño)

No se hace desde el repo ni desde esta sesión. Pasos, en orden:

1. Crear el directorio `/var/lib/madygraf-web/` con dueño `madygraf-app` y modo `0750`.
2. La unidad (`deploy/madygraf-web.service`) trae `ReadWritePaths=-/var/lib/madygraf-web`: con `ProtectSystem=strict` es lo
   que permite escribir ahí. DevOps instala la unidad del release (copia + `systemctl daemon-reload`) antes de reiniciar.
3. Definir `FORMULARIOS_CONTADOR=/var/lib/madygraf-web/formularios.json` en `/etc/www-madygraf/madygraf.env`
   (root:madygraf-app 0640). Reiniciar `madygraf-web.service` solo con OK del dueño.
4. Verificar que la app crea `formularios.json` con dueño `madygraf-app` y modo `0640` (el código lo fija).
5. Dar lectura a `mady-hub` con una **ACL sobre el directorio**, no sobre el archivo. La app escribe con temporal + `fsync` +
   `rename` atómico (`src/adapters/contador_archivo.py`): cada escritura crea un archivo nuevo, así que una ACL puesta sobre
   `formularios.json` se pierde en la primera escritura. Lo aplica DevOps con OK del dueño:
   - `setfacl -m u:mady-hub:--x /var/lib/madygraf-web` (poder atravesar el directorio, sin listarlo ni escribir).
   - `setfacl -d -m u:mady-hub:r-- /var/lib/madygraf-web` (ACL por defecto: cada archivo nuevo hereda la lectura).
   - Hacerlo antes del primer arranque con la variable. Si el archivo ya existe, reiniciar la app una vez (reescribe al
     arrancar) para que el archivo nuevo herede la ACL. El archivo sigue saliendo `0640`; que la máscara no anule la lectura
     queda **a confirmar en el servidor** (DevOps), con la verificación de abajo.
   - Verificar: `getfacl /var/lib/madygraf-web` muestra `user:mady-hub:--x` y `default:user:mady-hub:r--`; `ls -l` del archivo
     sigue en `-rw-r-----` y `getfacl` del archivo muestra `user:mady-hub:r--` con máscara que permite leer; y `mady-hub` lo lee.
6. El dueño pone `FORMULARIOS_CONTADOR` en `/etc/mady-hub/telegram.env` (parte-diario) cuando el archivo exista.

**Rollback:** quitar `FORMULARIOS_CONTADOR` del entorno y reiniciar. Sin la variable, la app no escribe nada.
El archivo se puede borrar sin afectar al sitio. Para quitar el acceso de lectura: `setfacl -x u:mady-hub /var/lib/madygraf-web`
y `setfacl -d -x u:mady-hub /var/lib/madygraf-web` (el archivo existente conserva su ACL heredada hasta que se reescriba o se borre).

## Verificación

- Tests: `./scripts/ci.sh`. Cubren cambio de día (23:59 frente a 00:01), retención de 35 días, claves inválidas,
  error al escribir (sigue pendiente y reintenta), concurrencia (8 hilos sin pérdida), escritura atómica con
  modo 0640 y sin temporales, y que el contador roto no cambia la respuesta del formulario.
- En el servidor (cuando esté aplicado): `ls -l /var/lib/madygraf-web/formularios.json` debe mostrar `-rw-r-----`
  y dueño `madygraf-app`. `python3 -m json.tool` debe leerlo sin errores.
