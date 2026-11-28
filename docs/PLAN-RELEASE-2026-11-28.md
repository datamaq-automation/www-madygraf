# Plan de release para DevOps (28/11/2026)

Estado: **plan escrito, nada ejecutado.** Lo ejecuta DevOps con OK previo del dueño. Esta sesión no toca el servidor.
Complementa `docs/RELEASE-2026-11-23.md` (lista de cambios y riesgos) y `deploy/LEEME.md` (cómo funciona el instalador).

## 0. Qué se despliega

- **Hash:** el último commit de `main` con `./scripts/ci.sh` en verde, que la orquestadora indica (`git rev-parse main`).
  Al 28/11 es `641bc1f` (hash completo: `641bc1f68d60597f752ee5a1c09c959daa05e3d1`). Desde `151f0da` solo entró documentación.
- **Producción hoy:** release `4f9daff` (instalado el 23/11). Verificado el 28/11 desde afuera: `/index.php` responde 404 y la
  portada no trae canonical ni Open Graph, o sea que #41 y #42 no están desplegados.
- **Qué cambia para el público:** `/index.php` pasa a 410; canonical y Open Graph en el HTML. Nada más visible.
- **Qué NO incluye:** unidad systemd (`--no-access-log`, `--no-server-header`), contador de formularios, HSTS. Son planes aparte.

## 1. Antes (lectura, sin cambios)

```bash
# Desde afuera: línea base
for p in / /servicios/ /contactenos/ /index.php; do curl -4 -s -o /dev/null -w "%{http_code} $p\n" https://madygraf.com$p; done
# esperado hoy: 200, 200, 200, 404
curl -4 -sI https://madygraf.com/ | grep -iE '^HTTP|strict-transport'
# En el servidor (usuario con lectura):
ls -l /opt/www-madygraf/ /opt/www-madygraf/releases/ | head -20
readlink /opt/www-madygraf/current; cat /opt/www-madygraf/.anterior 2>/dev/null
curl -s -H 'Host: madygraf.com' http://127.0.0.1:8010/salud    # {"estado":"ok","commit":"4f9daff..."}
```

Verificaciones obligatorias antes de seguir:
1. **`SITE_BASE_URL`** del entorno de la app es `https://madygraf.com` (sin `www`). Se confirma con `grep -c '^SITE_BASE_URL=https://madygraf.com$' /etc/www-madygraf/madygraf.env` (debe dar 1). **No mostrar el archivo**: tiene secretos. Si no da 1, parar y avisar a la orquestadora.
2. El release `4f9daff` sigue en `releases/` (lo necesita el rollback): `ls /opt/www-madygraf/releases/ | grep 4f9daff`.
3. `./scripts/ci.sh` de ese hash en verde (lo informa la orquestadora).

## 2. Respaldo

```bash
# El release anterior ya es el respaldo del código. Además, copia del entorno de la app (sin imprimirlo):
install -m 0600 /etc/www-madygraf/madygraf.env /root/respaldos/madygraf.env.$(date +%Y%m%d)   # el directorio debe existir, 0700
readlink /opt/www-madygraf/current > /root/respaldos/current-antes.txt
```
No hay datos de usuarios que respaldar: el sitio no guarda nada.

## 3. Despliegue

Con el flujo documentado en `deploy/LEEME.md` (paquete `git archive` del hash exacto, SHA256, instalador):

```bash
/usr/local/sbin/madygraf-install <hash de 40 caracteres>
```
El instalador verifica el SHA256, extrae en `releases/<hash>/`, cambia `current` de forma atómica, reinicia **solo**
`madygraf-web.service`, espera a que `/salud` devuelva el commit y, si falla, vuelve solo al release anterior.
Si el paquete se prepara a mano: `git archive`, `VERSION` y `.sha256` como indica `deploy/LEEME.md`.

## 4. Verificación posterior

```bash
curl -s -H 'Host: madygraf.com' http://127.0.0.1:8010/salud          # commit = el hash desplegado
curl -4 -sI https://madygraf.com/index.php | grep -iE '^HTTP|^location|^x-robots-tag'   # 410, sin location, noindex
curl -4 -s https://madygraf.com/ | grep -oE '<link rel="canonical"[^>]*>'                  # href="https://madygraf.com/"
curl -4 -s https://madygraf.com/catalogo-20172018/ | grep -oE '<meta property="og:type"[^>]*>'   # article
curl -4 -s -o /dev/null -w '%{http_code}\n' https://madygraf.com/prize/x                    # 410
curl -4 -s -o /dev/null -w '%{http_code}\n' https://madygraf.com/wp-login.php               # 404
curl -4 -sI https://madygraf.com/ | grep -ciE 'content-security-policy|x-content-type-options|referrer-policy|x-frame-options|cross-origin-opener-policy|x-permitted-cross-domain-policies|permissions-policy'   # 7
```
Más el checklist completo de los 18 slugs de `docs/RELEASE-2026-11-23.md` (todos 200) y
`SMOKE_SIN_SMTP=1 scripts/smoke.sh http://127.0.0.1:8010` (sale con 0).
Revisar `journalctl -u madygraf-web -n 50` sin errores (el log no lleva datos personales).

## 5. Rollback

Disparador: cualquier verificación falla, o `/` no responde 200.

```bash
# a) Si el instalador no revirtió solo y 4f9daff fue el release inmediato anterior:
/usr/local/sbin/madygraf-install --revertir        # solo root
# b) En otro caso:
/usr/local/sbin/madygraf-install <hash completo de 4f9daff>   # requiere que el release siga en releases/
# c) Verificar:
curl -s -H 'Host: madygraf.com' http://127.0.0.1:8010/salud    # commit 4f9daff...
curl -4 -s -o /dev/null -w '%{http_code}\n' https://madygraf.com/   # 200
```
Si el release `4f9daff` ya no está: reconstruir con `docs/RECONSTRUIR.md` (paquete y SHA256).
El rollback no toca datos ni el entorno; el respaldo de `madygraf.env` solo se usa si alguien lo modificó.

## 6. Qué no hace este plan

No cambia Apache, Cloudflare, el vhost, la unidad systemd, sudoers ni llaves. Si algo de eso hace falta, es otro plan
(`docs/CAMBIOS-SERVIDOR-DEVOPS.md`) con su propio OK del dueño.
