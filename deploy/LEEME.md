# Despliegue automático de www-madygraf: para DevOps

Estado: **el sitio está en vivo.** `madygraf.com` responde 200 (comprobado con `scripts/verificar-sitio.sh`
el 17/12/2026). El job `desplegar` por SSH **fue retirado** de `.github/workflows/ci.yml`. El despliegue por
botón, `desplegar-produccion.yml`, está **pendiente** de la decisión del dueño sobre el environment y los secretos.

> **Lo que hace un despliegue:** deja la app respondiendo en `127.0.0.1:8010`. Ni el despliegue ni este
> documento tocan el vhost de Apache ni recargan Apache.

Procedimiento de referencia en `docs/DEPLOY.md` (sección 10, pasos manuales). Este LEEME es el
camino automatizado; no se mezclan los dos (ver la nota al inicio de la sección 10 de DEPLOY.md).

Antecedente: el diseño sale de `deploy/` de `www-madypack`. Este LEEME no describe el estado de ese repo;
para su estado vigente hay que mirar su propia rama `develop`. Aquí se probó con pruebas automatizadas,
no con el servidor.

> **Unidad vieja en el servidor (DevOps):** existe un placeholder `www-madygraf.service` (uvicorn
> `src.main:app`, puerto 8000, 2 workers). No coincide con esta app (`src.infrastructure.fastapi.main:app`)
> ni con el puerto 8010. DevOps la respalda y la deshabilita o reemplaza por `madygraf-web.service`.
> Requiere OK del dueño antes de tocarla. El vhost de madygraf.com se apunta a `8010` en el paso manual
> de la última sección, no antes.

## Datos del servidor

| Concepto | Valor | Estado |
|---|---|---|
| Sistema | AlmaLinux 8.10 | confirmado por DevOps (22/10) |
| Python de la app | `/usr/bin/python3.12` (3.12.15, dnf) | confirmado por DevOps (22/10) |
| `python3` del sistema | 3.6.8 (no se usa) | confirmado por DevOps (22/10) |
| Código | `/opt/www-madygraf/` (`releases/<commit>`, `current`, `venv`) | **propuesto aquí, no verificado** |
| Servicio | `madygraf-web.service` | **propuesto, coincide con DEPLOY.md** |
| Puerto | `127.0.0.1:8010` | **propuesto, coincide con DEPLOY.md** |
| Cuenta de la app | `madygraf-app` (sin shell, `nologin`) | **propuesta, coincide con DEPLOY.md** |
| Cuenta de despliegue | `deploy-madygraf` (shell `/bin/sh`, home `/var/lib/deploy-madygraf`) | **propuesta** |
| Incoming | `/var/lib/deploy-madygraf/incoming` | **propuesto** |
| Wrapper SSH | `/usr/local/sbin/deploy-madygraf-ssh-wrapper` | **propuesto** |
| Instalador | `/usr/local/sbin/madygraf-install` | **propuesto** |
| Config del instalador | `/etc/www-madygraf/instalar.env` (root:root 0644) | **propuesta** |
| Config de la app | `/etc/www-madygraf/madygraf.env` (root:madygraf-app 0640) | **propuesta** |

## Flujo

1. Push a `main`. `ci.yml` corre `./scripts/ci.sh` con dependencias por hash (pip fijado primero).
2. Si el CI pasa, el job `paquete` arma `madygraf-<commit>.tar.gz` con `git archive` del commit exacto,
   agrega `VERSION` y calcula `.sha256`. Lo sube como artefacto.
3. El job `desplegar` (solo si la variable está en `true`) hace `tar -cf -` de los dos archivos por SSH
   y ejecuta, como cuenta `deploy-madygraf`, el comando `<commit>`. No hay scp ni sftp.
4. **Wrapper** (`deploy/wrapper-ssh.sh`, forced command): limpia el entorno, valida que el comando sean
   exactamente 40 hexadecimales, lee el stream con límite de 100 MB y 120 s, exige **exactamente dos
   archivos regulares** con los nombres esperados, extrae solo esos dos a `incoming/` y llama al
   instalador por `sudo -n`.
5. **Instalador** (`deploy/instalar.sh`, root). Vuelve a validar todo:
   - lee `/etc/www-madygraf/instalar.env` solo si es archivo regular, de root y sin escritura para grupo
     ni otros;
   - toma un lock; verifica SHA256 y nombre; rechaza rutas inseguras, enlaces y un `VERSION` distinto;
   - extrae en `releases/<commit>/`, de root y sin escritura para grupo ni otros;
   - instala `pip` desde `requirements-pip.txt` (hash) y luego `requirements.txt` (`--only-binary=:all:
     --require-hashes`), solo si cambió el lock;
   - cambia `current` con `ln` + `mv -T` (atómico);
   - reinicia **solo** `madygraf-web.service`;
   - espera a que `http://127.0.0.1:8010/salud` responda `"commit": "<commit>"`;
   - si falla, vuelve a `current` al release anterior, reinicia y verifica;
   - si todo va bien, borra el paquete de incoming, escribe `.anterior` y poda (conserva `MADY_CONSERVAR`
     releases, el activo y el de `.anterior`).

## Pasos para DevOps (en este orden)

Ejecutar cada paso con OK del dueño. Nada de esto está hecho todavía.

1. **Cuentas.** Crear `madygraf-app` como en DEPLOY.md, paso 1 (sin shell, sin home).
2. **Cuenta de despliegue:**
   ```bash
   useradd --system -M --home-dir /var/lib/deploy-madygraf --shell /bin/sh deploy-madygraf
   install -d -o root -g root -m 0755 /var/lib/deploy-madygraf
   install -d -o root -g root -m 0755 /var/lib/deploy-madygraf/.ssh
   install -d -o deploy-madygraf -g deploy-madygraf -m 0750 /var/lib/deploy-madygraf/incoming
   ```
   `-M` evita que `useradd` cree la carpeta personal con dueño de la cuenta: el home es de root, y las
   carpetas se crean a mano con los dueños indicados (home y `.ssh` de root; `incoming` de la cuenta).
   El login shell **tiene que ser `/bin/sh` o `/bin/bash`**: sshd ejecuta el `command=` a través de la shell
   de la cuenta. Con `nologin` el comando nunca corre. La cuenta no tiene acceso interactivo porque
   `command=` y `no-pty` lo impiden. **Es la única excepción a "sin shell"** (pregunta abierta 1).
3. **sshd** (`/etc/ssh/sshd_config`), y luego `sshd -t` antes de recargar:
   ```
   Match User deploy-madygraf
       PasswordAuthentication no
       KbdInteractiveAuthentication no
       AuthenticationMethods publickey
       AllowAgentForwarding no
       AllowTcpForwarding no
       X11Forwarding no
       PermitTTY no
       PermitTunnel no
       GatewayPorts no
       PermitUserRC no
   ```
   `PermitUserEnvironment` **no va en el bloque `Match`**: es directiva global y `sshd -t` la rechaza ahí
   ("not allowed within a Match block"). Confirmado por DevOps con OpenSSH 8.0p1. Por eso no se pone.
   La protección contra variables inyectadas es otra: `~/.ssh` y `authorized_keys` de la cuenta son de
   root y no escribibles por ella, y `env -i` en el `command=` limpia el entorno del comando.
4. **Scripts** (root:root 0755), copiados del commit desplegado:
   ```bash
   install -o root -g root -m 0755 deploy/instalar.sh /usr/local/sbin/madygraf-install
   install -o root -g root -m 0755 deploy/wrapper-ssh.sh /usr/local/sbin/deploy-madygraf-ssh-wrapper
   ```
   Si cambian en el repo, hay que volver a copiarlos.
5. **Configuración** (sin secretos):
   ```bash
   install -d -o root -g root -m 0755 /etc/www-madygraf
   install -o root -g root -m 0644 deploy/instalar.env.ejemplo /etc/www-madygraf/instalar.env
   install -o root -g madygraf-app -m 0640 deploy/madygraf.env.ejemplo /etc/www-madygraf/madygraf.env
   ```
   Con los formularios apagados (`FORMULARIOS_HABILITADOS=false`) no hace falta SMTP. Si luego se habilitan,
   las variables `SMTP_*` van en `madygraf.env` del servidor, **nunca** en el repo ni en el chat.
6. **sudoers.** Validar **antes** de instalar, y después dejarlo 0440 root:root:
   ```bash
   visudo -cf deploy/sudoers.ejemplo
   install -o root -g root -m 0440 deploy/sudoers.ejemplo /etc/sudoers.d/deploy-madygraf
   ```
   La regla solo admite el instalador con 40 hexadecimales. `--revertir` no está permitido a esta cuenta.
7. **authorized_keys** (root, no escribible por la cuenta). Generar el par de claves en un lugar seguro:
   la **pública** va en `authorized_keys` con el `command=` de `deploy/authorized_keys.ejemplo`; la
   **privada** va al secreto `MADYGRAF_SSH_KEY` de GitHub. Nunca en el repo.
   ```bash
   install -d -o root -g root -m 0755 /var/lib/deploy-madygraf/.ssh
   install -o root -g root -m 0644 /dev/null /var/lib/deploy-madygraf/.ssh/authorized_keys
   # editar: una línea, copiada del ejemplo con la clave pública real
   ```
8. **Unidad systemd.** Copiar `deploy/madygraf-web.service` a `/etc/systemd/system/`, `systemctl daemon-reload`.
   **No** habilitar ni arrancar a mano: la primera vez la arranca el instalador. `systemd-analyze verify`
   solo se queja de que el venv todavía no existe.
   **Versión de systemd del servidor (EL8): 239.** La unidad está pensada para 239: sus directivas activas
   existen en esa versión. Las cinco de systemd >= 244 (`ProtectKernelLogs`, `ProtectClock`, `ProtectHostname`,
   `ProtectProc`, `ProcSubset`) están comentadas en un bloque marcado "Solo systemd >= 244". No activarlas sin
   actualizar systemd. Probado localmente solo con systemd 262; **no probado con 239**.
   **Al arrancar por primera vez:** `MemoryDenyWriteExecute` y `PrivateUsers` pueden fallar aunque `verify` pase.
   Tener el rollback listo: `systemctl stop madygraf-web`, restaurar la unidad anterior o quitar la directiva,
   `systemctl daemon-reload`, y comprobar `curl -4 http://127.0.0.1:8010/salud`.
9. **Carpeta de la app.** `install -d -o root -g root -m 0755 /opt/www-madygraf`. El instalador crea
   `releases/`, `venv/` y `current`.
10. **Permisos de lectura para la app: sin ACL.** Los releases son de root con `go+rX` (lectura para todos,
    escritura solo para root). La app no escribe en disco. Solo `madygraf.env` necesita que `madygraf-app`
    lo lea, y eso ya lo da el grupo (paso 5). Ver decisiones.
11. **Prueba antes de cualquier job de GitHub.** Desde una PC con la clave de despliegue, y con un paquete
    de un commit ya verificado:
    ```bash
    tar -cf - madygraf-<commit>.tar.gz madygraf-<commit>.tar.gz.sha256 \
      | ssh -i <clave> -p <puerto> -o StrictHostKeyChecking=yes deploy-madygraf@<host> <commit>
    ```
    Esperado: el instalador sale con `== despliegue de <commit> OK`. En el servidor:
    `curl -4 -s http://127.0.0.1:8010/salud` debe dar `{"estado":"ok","commit":"<commit>"}`.
    El público ya responde 200: `curl -4 -sI https://madygraf.com/`.
12. **Obsoleto (retirado).** El job `desplegar` de los pasos siguientes ya no existe en `ci.yml`. Lo que queda
    pendiente es la decisión del dueño sobre `desplegar-produccion.yml` (environment y secretos). Historia, sin uso:
    en GitHub, variable del repo
    `MADYGRAF_DEPLOY_HABILITADO=true` y secretos `MADYGRAF_SSH_KEY`, `MADYGRAF_HOST`, `MADYGRAF_PORT`,
    `MADYGRAF_HOST_KEY` (la línea de `known_hosts` del servidor, fijada; no `StrictHostKeyChecking=no`).

**Rollback.** Como root en el servidor: `sudo /usr/local/sbin/madygraf-install --revertir`. Vuelve al
release de `.anterior` y verifica `/salud`. Si no responde, deja el activo como estaba y avisa. Para
apagar la app: `systemctl stop madygraf-web`. No borrar `/opt/www-madygraf` ni `/etc/www-madygraf`.

## Cambio de vhost de madygraf.com (paso manual del dueño, al final)

Sección histórica: el vhost ya apunta a la app (verificado el 17/12/2026). Cualquier cambio de vhost sigue
siendo paso manual del dueño, con las comprobaciones de antes y después.

- Procedimiento y respaldo: `docs/DEPLOY.md`, sección 5 (opción B, `ProxyPass` en
  `/opt/apache/conf/vhosts/madygraf.com.conf`). Antes de editar, verificar que ese vhost sí se carga
  (`httpd -S`, TODO-VERIFICAR en DEPLOY.md).
- Líneas dentro del `<VirtualHost>` de madygraf.com:
  ```apache
  ProxyPreserveHost On
  ProxyPass / http://127.0.0.1:8010/
  ProxyPassReverse / http://127.0.0.1:8010/
  ```
- Secuencia: respaldo con fecha → editar → `/opt/apache/bin/httpd -t` (solo si dice `Syntax OK`) →
  `/opt/apache/bin/apachectl graceful` → `curl -4 -sI https://madygraf.com/` (esperado 200),
  `curl -4 -sI https://madygraf.com/prize/x` (esperado 410) y los demás vhosts sin cambios.
- Rollback: restaurar el respaldo, `httpd -t`, `apachectl graceful`.

## Decisiones técnicas (tomadas aquí, con las opciones evaluadas)

| Tema | Elegido | Opciones evaluadas |
|---|---|---|
| Puerto y unidad | `8010`, `madygraf-web.service` | `8000` y `www-madygraf.service` (del pedido inicial): DEPLOY.md ya usa 8010 y `madygraf-web`, y el vhost apunta a 8010. Se siguió DEPLOY.md. |
| Config de la app | `/etc/www-madygraf/madygraf.env` | `/etc/madygraf/` (DEPLOY.md original). Se unificó con el instalador. DEPLOY.md quedó actualizado. |
| Lectura de releases | `go+rX` en el release, sin ACL | ACL para `madygraf-app`: innecesaria porque el release ya es legible por todos; las ACL agregan un paso que olvidar. |
| sudoers | 40 clases `[0-9a-f]` | `*` (el ejemplo de madypack en `develop` todavía dice `*`): el instalador valida igual, pero la regla acotada es más estricta. Validada con `visudo -cf`. |
| `--revertir` | Solo root, en el servidor | Por SSH: evaluado y descartado, porque la cuenta de despliegue no debe poder retroceder ni elegir release. |
| Reenvío de `SSH_ORIGINAL_COMMAND` | En el `command=`, con comillas escapadas | Sin reenvío: `env -i` lo borra y el wrapper rechazaría todo. Se verificó en `develop` de madypack que su `authorized_keys.ejemplo` ya lo reenvía. |
| Instalación de pip | Desde `requirements-pip.txt` del release, por hash | Sin paso de pip: el pip de `ensurepip` no está fijado. |
| Workers | 1 | 2 (como madypack): el límite de formularios vive en memoria por proceso, así que con 2 se duplicaría. |
| Retención | `MADY_CONSERVAR=3` | Más releases: el disco del servidor está al 83 %. |
| Entorno de GitHub | Secretos del repo (sin `environment`) | `environment` con revisores obligatorios: no existe en GitHub Free para repos privados (resuelto, ver preguntas). |

## Qué probé y qué no

**Probado en el repo** (`./scripts/ci.sh`, con `tests/deploy/`):
- `instalar.sh` real en carpeta temporal, con systemctl doble y `/salud` doble: release nuevo, poda con
  `.anterior`, rollback automático, `--revertir` (ida y vuelta, sin registro, que no responde), SHA256 y
  nombres inválidos, rutas `../`, enlaces, argumentos hostiles, configuración de otro dueño o escribible,
  permisos del release, `PATH` hostil.
- `wrapper-ssh.sh` con el stream por stdin: un archivo de más, sin `.sha256`, nombre distinto, enlace, ruta
  `../`, truncado, exceso de tamaño, stream que no termina (timeout), entorno hostil (`LD_PRELOAD`,
  `BASH_ENV`, `PATH`).
- El `command=` de `authorized_keys.ejemplo` ejecutado con `sh -c` y `SSH_ORIGINAL_COMMAND`, con pedidos
  hostiles (`; id`, `$(id)`, comillas, vacío, 39 y 41 caracteres, saltos de línea, `*`, `` `id` ``).
- `/salud`: responde el commit de `VERSION`; sin archivo o con basura, `desconocida`.
- Coherencia entre archivos (nombres, puerto, rutas, claves de `instalar.env`), y que `madygraf.env`
  arranca con formularios apagados y sin SMTP.
- El workflow: acciones fijadas por SHA, secretos solo en el job de despliegue, `StrictHostKeyChecking=yes`,
  clave borrada con `if: always()`.
- `shellcheck` sobre `instalar.sh` y `wrapper-ssh.sh`; `visudo -cf` sobre `sudoers.ejemplo`; YAML del workflow.

**NO probado:**
- **En ningún servidor.** Ni systemd arrancando la unidad, ni Apache, ni `sshd` con el `command=` real, ni
  `sudo -n` con la regla de sudoers real.
- **El patrón de sudoers con `[0-9a-f]`:** `sudo` debería aceptarlo, pero no se pudo probar con `sudo` real
  aquí (la prueba usa `fnmatch` como modelo). Confirmar con `sudo -l -U deploy-madygraf` en el servidor.
- **Que `sshd` ejecute el `command=` con `/bin/sh -c`** como se modela (las pruebas usan `sh -c` local).
- **`systemd-analyze verify`** completo: solo falla porque el venv no existe aquí.
- **El job `desplegar` de GitHub:** no corrió en GitHub. Está apagado.
- **Que el release, con `current` cambiando, se ve bien con `ProtectSystem=strict`.**
- **Rollback con un servicio que falle de verdad:** solo con dobles.
- **Dos procesos reales de uvicorn o carga:** no se probó.

## Preguntas abiertas

1. **Resuelta. Login shell de `deploy-madygraf`:** `/bin/sh`, igual que madypack (probado en el servidor real
   con madypack). Sigue siendo la única excepción a "sin shell".
2. **Abierta (decisión del dueño, más adelante):** cambio del vhost de madygraf.com. Es un paso manual aparte.
3. **Resuelta. Protección del job `desplegar`:** `environment` con revisores no existe en GitHub Free para
   repos privados. Se usan secretos del repo, como está.
4. **Resuelta. Opción (a) de DEPLOY.md** ("sin SSH desde GitHub"): el dueño eligió la opción A. Este despliegue
   por SSH la reemplaza, y DEPLOY.md está actualizado.
5. **Resuelta provisionalmente. Retención:** `MADY_CONSERVAR=3`, porque el disco está al 83 %.

## Primer despliegue por botón

Modelo: `www-madypack/deploy/LEEME.md`, «Despliegue a producción». Antes de este paso, `docs/configuracion-github.md`
tiene que estar completo (pasos 1 a 6). Sin el environment `produccion` con revisor, o sin los secretos `PROD_*`, el
job `desplegar` falla antes de conectarse.

**1. Etiqueta anotada en `main`.** El commit a desplegar tiene que tener una etiqueta anotada `vYYYY.MM.DD` (o `vYYYY.MM.DD-N`
si el día ya tiene una). Con la fecha de hoy:

```bash
git fetch origin main && git tag -a "v$(date +%Y.%m.%d)" -m "Release $(date +%Y-%m-%d)" origin/main && git push origin "v$(date +%Y.%m.%d)"
```

Si la etiqueta ya existe, usar `-N`: `git tag -a "v$(date +%Y.%m.%d)-2" -m "Release $(date +%Y-%m-%d)" origin/main` y
`git push origin "v$(date +%Y.%m.%d)-2"`. La etiqueta `v2026.12.17` ya está en el commit del release anterior.

**2. Disparar el botón.** Sobre `main`:

```bash
gh workflow run desplegar-produccion.yml --repo datamaq-automation/www-madygraf --ref main
```

Las compuertas fallan si la referencia no es `main` o si HEAD no tiene la etiqueta anotada.

**3. Aprobación del dueño.** La corrida queda esperando en el environment `produccion`:

```bash
RUN="$(gh run list --repo datamaq-automation/www-madygraf --workflow desplegar-produccion.yml --limit 1 --json databaseId -q '.[0].databaseId')"
gh api repos/datamaq-automation/www-madygraf/actions/runs/$RUN/pending_deployments --jq '.[].environment.name'
gh api --method POST repos/datamaq-automation/www-madygraf/actions/runs/$RUN/pending_deployments --input - <<JSON
{"environment_ids": [$(gh api repos/datamaq-automation/www-madygraf/environments/produccion --jq .id)], "state": "approved", "comment": "Aprobado por el dueño"}
JSON
```

Sin esta aprobación el job `desplegar` no recibe los secretos ni se conecta.

**4. Verificación posterior.** Cuando la corrida termina en verde, el commit de `/salud` tiene que ser el de la etiqueta:

```bash
curl -4 -s https://madygraf.com/salud
curl -4 -sI https://madygraf.com/ | head -1
scripts/verificar-sitio.sh https://madygraf.com
```

El primero tiene que dar `"estado":"ok"` y el `commit` del release. El segundo, `HTTP/2 200` o `HTTP/1.1 200`.
Si el job de despliegue falla después de instalar, su mensaje dice «decidir rollback (madygraf-install --revertir)».

**5. Rollback.** Lo hace DevOps como root, con OK previo del dueño. Vuelve al release de `.anterior` y verifica `/salud`:

```bash
sudo /usr/local/sbin/madygraf-install --revertir
curl -4 -s http://127.0.0.1:8010/salud
```

Después, desde afuera: `curl -4 -sI https://madygraf.com/` tiene que dar 200. Si no responde, el instalador deja el
release activo como estaba y avisa.
