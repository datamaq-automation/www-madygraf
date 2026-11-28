# Privacidad técnica: flujo de datos de los formularios

Documento técnico, para quien opera o audita el sitio. **No es texto público ni asesoramiento legal** y no
promete nada al visitante. Describe lo que hace el código a la fecha (28/11/2026); si el código cambia,
este documento se actualiza en el mismo PR. Insumo para `docs/seguridad/` del repo padre (registro 05).

## Qué datos pasan

| Formulario | Ruta | Campos | Límites (`src/domain/formularios.py`) |
|---|---|---|---|
| Contacto | `/contacto/` | nombre, correo, teléfono (opcional), mensaje | 100 / 254 / 30 / 2000 caracteres |
| Cotización | `/cotizacion/` | nombre, correo, teléfono (opcional), empresa (opcional), producto, cantidad (opcional), detalles (opcional) | 100 / 254 / 30 / 200 / 200 / 200 / 2000 |
| Emergencia | `/emergencia/` | nombre, teléfono, ubicación, descripción | 100 / 30 / 200 / 1000 |

Los campos de texto libre (mensaje, detalles, descripción) pueden contener datos de terceros que el visitante
escriba: el código no puede distinguirlos. Ningún campo acepta `<`, `>` ni caracteres de control.

Además del formulario, el servicio maneja **la IP del cliente** (`request.client.host`, que con
`--proxy-headers` viene de la cabecera del proxy en `127.0.0.1`) y una **cookie CSRF**.

## Camino del dato

1. Navegador → HTTPS al borde (Cloudflare, proxy) → Apache de la cuenta → uvicorn en `127.0.0.1:8010`.
2. La app valida (Pydantic), aplica CSRF, comprobación de origen, honeypot, límite por IP y topes diarios.
3. Si todo pasa, arma un correo de texto plano y lo envía por **SMTP con TLS obligatorio**
   (STARTTLS en el 587, TLS implícito en el 465; sin TLS no envía). Es el único medio de salida.
4. Responde 303 a la misma página con `?enviado=1`. No hay confirmación por correo al visitante.

## Dónde vive cada dato

| Dato | Dónde | Cuánto | Se guarda en disco o base |
|---|---|---|---|
| Campos del formulario | Memoria del request; luego, el correo enviado | El request dura milisegundos. El correo vive en el buzón de destino hasta que alguien lo borre (fuera del código) | No: sin base ni archivos |
| IP del cliente | Memoria: límite por IP (`limite.py`). IPv6 agrupada por /64 | Ventana de 1 hora, purga periódica, máximo 10 000 entradas; se pierde al reiniciar | No |
| Correo del visitante (en minúsculas) | Memoria: tope por correo (`topes.py`) | Hasta el cambio de día (hora de Argentina) o el reinicio | No |
| Semilla CSRF | Cookie `madygraf_csrf` (HttpOnly, SameSite=Strict, Secure, 8 h). La clave del token se genera al arrancar y vive solo en memoria | 8 h | No |
| Conteos por día | `formularios.json` solo si `FORMULARIOS_CONTADOR` está definida (hoy no, issue #74) | Últimos 35 días | Sí, pero **solo conteos** (enviados, fallidos, tope, límite, por clave de formulario) |
| Credenciales SMTP | Variables de entorno `SMTP_*` (archivo del servidor `root:madygraf-app 0640`); la contraseña no aparece en `repr` | Mientras se usen | Fuera del repo |

## Qué no se guarda

- Ningún mensaje, nombre, correo, teléfono ni IP en base, archivo ni cola.
- Los logs de la app (`madygraf.formularios`, `madygraf.contador`) registran solo la clave del formulario,
  el resultado y el motivo del tope; nunca datos del visitante ni IP. uvicorn corre con `--no-access-log`
  (`deploy/madygraf-web.service`). El error de SMTP que sube no incluye el detalle del servidor ni el mensaje.
- El formulario apagado (`FORMULARIOS_HABILITADOS=false`) responde 503 a POST sin leer el cuerpo.

## Terceros

- **Cloudflare**: proxy delante del sitio; ve IP y tráfico (condiciones propias).
- **Proveedor del correo (Ferozo/Exim) y buzones de destino**: reciben el contenido del formulario.
- No hay analítica, CAPTCHA, fuentes ni scripts de terceros: la CSP es `default-src 'self'; script-src 'self'`.

## Fuera del código (lo gestiona el dueño o DevOps)

- Retención y borrado de los correos en los buzones (decisión de 12 meses, sin mecanismo aplicado todavía).
- Logs de acceso del servidor web y de Cloudflare.
- Texto de la política de privacidad (PR #48) y aviso en los formularios.

## Cómo verificar

- Búsqueda de persistencia: en `src/` no hay base de datos ni ORM, y la única escritura de archivos es la del
  contador (`src/adapters/contador_archivo.py`), que recibe solo conteos. El resto son lecturas de contenido.
- Tests: `tests/test_envio_y_cabeceras.py`, `tests/test_csrf.py`, `tests/test_contador_formularios.py`.
