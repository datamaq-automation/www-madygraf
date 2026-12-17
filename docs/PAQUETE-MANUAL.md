# Paquete de release armado a mano

Con GitHub Actions apagado, el paquete se arma en una máquina de confianza con `scripts/armar-paquete.sh`.
El job `paquete` de `.github/workflows/ci.yml` usa el mismo script, así que el paquete de CI y el armado a mano del
mismo commit dan el mismo SHA256. Es `git archive` del commit + `VERSION`, **reproducible**: el mismo commit da siempre el mismo SHA256, así que dos personas pueden contrastarlo.
Sin llaves, hosts ni secretos en este documento: los datos de acceso van como marcadores `<...>`.

## 1. Armar

```bash
git fetch origin && git checkout main && git pull --ff-only origin main
mkdir -p ~/paquete && ./scripts/armar-paquete.sh ~/paquete <COMMIT de 40 hexadecimales>
```

El script se detiene si el árbol no está limpio o si `HEAD` no es el commit esperado. Deja
`madygraf-<COMMIT>.tar.gz` y `madygraf-<COMMIT>.tar.gz.sha256` en la carpeta de salida.

## 2. Obtener SHA_PAQ

```bash
read -r SHA_PAQ _ < ~/paquete/madygraf-<COMMIT>.tar.gz.sha256
echo "$SHA_PAQ"
```

Son 64 hexadecimales. Contrastarlos con los que obtenga otra persona armando el paquete aparte.

## 3. Verificar antes de enviar

```bash
cd ~/paquete
sha256sum -c madygraf-<COMMIT>.tar.gz.sha256                # dice OK
[[ "<COMMIT>" =~ ^[0-9a-f]{40}$ ]] && echo "commit de 40 hexadecimales"
tar -xzOf madygraf-<COMMIT>.tar.gz ./VERSION                # imprime exactamente <COMMIT>
tar -tzf madygraf-<COMMIT>.tar.gz | grep -E '(^|/)(\.env|legacy|venv|\.git)(/|$)' || echo "sin material excluido"
ls -l madygraf-<COMMIT>.tar.gz                              # tamaño muy por debajo de 100 MB
```

## 4. Enviar al servidor (quien tiene la llave, con OK del dueño)

Un solo stream a la cuenta de despliegue; el comando SSH es solo el commit (lo valida el wrapper):

```bash
cd ~/paquete
tar -cf - madygraf-<COMMIT>.tar.gz madygraf-<COMMIT>.tar.gz.sha256 \
  | ssh -i <RUTA_LLAVE_DESPLIEGUE> -p <PUERTO> -o IdentitiesOnly=yes -o BatchMode=yes \
        -o StrictHostKeyChecking=yes -o UserKnownHostsFile=<RUTA_KNOWN_HOSTS> \
        deploy-madygraf@<HOST> <COMMIT>
```

Detalle del servidor y rollback: `deploy/LEEME.md` y `docs/DEPLOY.md`. Tras el despliegue, el instalador espera que
`/salud` por loopback responda el commit pedido; si falla, vuelve solo al release anterior.
