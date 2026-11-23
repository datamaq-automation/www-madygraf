# www-madygraf

Réplica en FastAPI de madygraf.com. Reemplaza el WordPress comprometido el 2026-10-21 (wp2shell).

Alcance: solo el contenido real del sitio (18 páginas, 4 notas, ~159 imágenes), con los mismos
slugs; 410 para las URL de spam (`/prize*`); formularios de contacto y "Hacete socio" por
correo, sin guardar datos.

## Instalación

- Desde cero (clonar, venv con `requirements.txt` por hash, variables, verificación): [`docs/RECONSTRUIR.md`](docs/RECONSTRUIR.md).
- Despliegue en el servidor (release atómico, rollback, pasos de DevOps): [`deploy/LEEME.md`](deploy/LEEME.md). Requiere OK del dueño.
- Respuesta a incidentes y registro: [`docs/INCIDENTES.md`](docs/INCIDENTES.md).
