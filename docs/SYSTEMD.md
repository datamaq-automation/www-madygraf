# Unidad systemd de www-madygraf

Fuente: `deploy/madygraf-web.service` (plantilla, no instalada). Este documento explica el endurecimiento.

## Resultado medido

`systemd-analyze security --offline=yes deploy/madygraf-web.service` (systemd 262, local):

| Versión | Exposición |
|---|---|
| Unidad anterior (sin sandbox adicional) | 6.7, MEDIUM |
| Unidad con las 5 directivas de systemd >= 244 activas | 1,1, OK |
| Unidad actual (portable a 239) | 1,5, OK |

La diferencia 1,1 → 1,5 es esperable: las cinco directivas de systemd >= 244 quedaron comentadas, porque el servidor corre systemd 239 y las ignora.

## Versión de systemd

- **Servidor (EL8): systemd 239.** La unidad por defecto debe ser portable a 239.
- **Probado localmente: systemd 262.** Ninguna prueba se hizo con 239 aquí.
- Directivas que requieren systemd >= 244, comentadas en la unidad (bloque "Solo systemd >= 244"):
  `ProtectKernelLogs`, `ProtectClock`, `ProtectHostname`, `ProtectProc`, `ProcSubset`. Desde 239, `systemd-analyze verify` las marca como "Unknown lvalue" y systemd las ignora sin aviso. Activarlas solo después de actualizar systemd, con `systemd-analyze verify` sin errores.
- Test del repo: `tests/deploy/test_unidad_systemd_239.py` valida que esas directivas no estén activas y que el bloque comentado esté presente.
- **Directivas que hay que probar al arrancar (no solo con verify):** `MemoryDenyWriteExecute=yes` y `PrivateUsers=yes`. Pueden fallar en el arranque real del servidor aunque `verify` pase. Tener el rollback listo antes de arrancar (ver "Antes de instalar").

Restos que quedan a propósito:

| Directiva que falta | Por qué no se aplica |
|---|---|
| `PrivateNetwork=yes` | La app necesita loopback para uvicorn y salida SMTP. |
| `IPAddressDeny=any` + allow | Requiere conocer la IP del servidor SMTP y del proxy; si cambia, se corta el envío. Candidato a una lista fija cuando el dueño dé el host SMTP. |
| `RootDirectory=` / `RootImage=` | Requiere un árbol de root propio; no lo justifica el riesgo de la app. |
| `DeviceAllow=` | Solo queda `char-rtc:r` por `PrivateDevices`; sin impacto práctico. |

## Directivas agregadas

- Sin capacidades: `CapabilityBoundingSet=` vacío y `AmbientCapabilities=` vacío. El puerto 8010 no es privilegiado.
- `PrivateUsers=yes`, `PrivateDevices=yes`, `RestrictRealtime=yes`, `UMask=0077` (activas en 239).
- Solo systemd >= 244, comentadas: `ProtectProc=invisible`, `ProcSubset=pid`, `ProtectKernelLogs=yes`, `ProtectClock=yes`, `ProtectHostname=yes`.
- `MemoryDenyWriteExecute=yes`: CPython no genera código en tiempo de ejecución; el arranque lo confirma.
- `RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6`: solo sockets que la app usa (journal, loopback, SMTP).
- `SystemCallArchitectures=native`, `SystemCallFilter=@system-service`, `SystemCallFilter=~@privileged @resources`, `SystemCallErrorNumber=EPERM`.

## Prueba funcional

Se copió la unidad a una unidad de usuario temporal (`systemctl --user`) apuntando al checkout, en el puerto 18010, con `ProtectHome=read-only` (el checkout está en `/home`), sin `User=` ni `EnvironmentFile=`. Resultado: `/salud` responde 200 con el sandbox activo y los formularios responden 503 con `FORMULARIOS_HABILITADOS=false`. La unidad temporal se detuvo y se borró.

Limitaciones de la prueba: no se ejecutó con `User=madygraf-app` ni con `/opt/...` (no existen en esta máquina). Antes de activar en el servidor, DevOps debe repetir `systemd-analyze verify` y el arranque con el usuario real.

## Antes de instalar en el VPS (DevOps, con OK del dueño)

0. Confirmar la versión: `systemctl --version` (debe ser 239 en EL8). Si el servidor tuviera otra, revisar la lista de directivas antes de instalar.
1. `systemd-analyze verify /etc/systemd/system/madygraf-web.service` con las rutas reales.
2. `systemd-analyze security madygraf-web.service` y comparar con la tabla.
3. Arrancar, comprobar `curl -4 http://127.0.0.1:8010/salud` y revisar `journalctl -u madygraf-web`.
4. Si falla algo del sandbox, quitar solo la directiva que lo causa y dejar constancia aquí.
