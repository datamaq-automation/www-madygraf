# Unidad systemd de www-madygraf

Fuente: `deploy/madygraf-web.service` (plantilla, no instalada). Este documento explica el endurecimiento.

## Resultado medido

`systemd-analyze security --offline=yes deploy/madygraf-web.service` (systemd 262):

| Versión | Exposición |
|---|---|
| Unidad anterior (sin sandbox adicional) | 6.7, MEDIUM |
| Unidad actual | 1.1, OK |

Restos que quedan a propósito:

| Directiva que falta | Por qué no se aplica |
|---|---|
| `PrivateNetwork=yes` | La app necesita loopback para uvicorn y salida SMTP. |
| `IPAddressDeny=any` + allow | Requiere conocer la IP del servidor SMTP y del proxy; si cambia, se corta el envío. Candidato a una lista fija cuando el dueño dé el host SMTP. |
| `RootDirectory=` / `RootImage=` | Requiere un árbol de root propio; no lo justifica el riesgo de la app. |
| `DeviceAllow=` | Solo queda `char-rtc:r` por `PrivateDevices`; sin impacto práctico. |

## Directivas agregadas

- Sin capacidades: `CapabilityBoundingSet=` vacío y `AmbientCapabilities=` vacío. El puerto 8010 no es privilegiado.
- `PrivateUsers=yes`, `ProtectProc=invisible`, `ProcSubset=pid`, `ProtectKernelLogs=yes`, `ProtectClock=yes`, `ProtectHostname=yes`, `PrivateDevices=yes`, `RestrictRealtime=yes`, `UMask=0077`.
- `MemoryDenyWriteExecute=yes`: CPython no genera código en tiempo de ejecución; el arranque lo confirma.
- `RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6`: solo sockets que la app usa (journal, loopback, SMTP).
- `SystemCallArchitectures=native`, `SystemCallFilter=@system-service`, `SystemCallFilter=~@privileged @resources`, `SystemCallErrorNumber=EPERM`.

## Prueba funcional

Se copió la unidad a una unidad de usuario temporal (`systemctl --user`) apuntando al checkout, en el puerto 18010, con `ProtectHome=read-only` (el checkout está en `/home`), sin `User=` ni `EnvironmentFile=`. Resultado: `/salud` responde 200 con el sandbox activo y los formularios responden 503 con `FORMULARIOS_HABILITADOS=false`. La unidad temporal se detuvo y se borró.

Limitaciones de la prueba: no se ejecutó con `User=madygraf-app` ni con `/opt/...` (no existen en esta máquina). Antes de activar en el servidor, DevOps debe repetir `systemd-analyze verify` y el arranque con el usuario real.

## Antes de instalar en el VPS (DevOps, con OK del dueño)

1. `systemd-analyze verify /etc/systemd/system/madygraf-web.service` con las rutas reales.
2. `systemd-analyze security madygraf-web.service` y comparar con la tabla.
3. Arrancar, comprobar `curl -4 http://127.0.0.1:8010/salud` y revisar `journalctl -u madygraf-web`.
4. Si falla algo del sandbox, quitar solo la directiva que lo causa y dejar constancia aquí.
