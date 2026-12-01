# App móvil pública SGM-TB (PWA)

App para **pasajeros y público en general**, separada del panel administrativo de Odoo. No necesita cuenta ni
tienda de aplicaciones: se abre con un enlace y se **instala** en el teléfono (Android e iPhone) como cualquier app,
con su ícono, pantalla completa y funcionamiento sin conexión con los últimos datos.

## Qué muestra

| Pestaña | Contenido |
| :-- | :-- |
| **Líneas** | Rutas con su color, buses en ruta, próxima salida y duración. Al tocar una: buses en recorrido con llegada estimada («en 4 min»), estado (a tiempo / con retraso / fuera de ruta), aviso si el GPS está desactualizado, próximas salidas y recorrido tipo metro con la hora prevista del próximo bus en cada parada. Líneas favoritas (★). |
| **Paradas** | Buscador de paradas: qué líneas pasan y cuándo llega el próximo bus. |
| **Buses** | Estado de la flota y antigüedad de la información GPS. |
| **Info** | Botón **Instalar**, cómo leer la llegada estimada, privacidad y enlace de acceso del personal. |

Se actualiza sola cada 30 s (y al volver a la app). No pide ni registra la ubicación del usuario.

## Cómo funciona

```
Teléfono (PWA)  ──GET──►  /transporte/consulta/datos  (Odoo, auth='public', solo lectura, lista blanca de campos)
   │                                    ▲
   └─ archivos estáticos: transporte_ui/static/app/ (index.html, app.js, app.css, sw.js, manifest.json, íconos)
```

- Reutiliza el mismo endpoint de la consulta pública: **no expone ningún dato nuevo** ni da permisos al usuario
  anónimo sobre modelos. El backend (`/web`) sigue exigiendo inicio de sesión.
- `sw.js` (service worker) guarda la app y los últimos datos para abrirla sin conexión.
- El servidor tiene varias bases de datos: la app fija la de SGM-TB en la sesión anónima
  (`/web/login?db=transporte_universitario_gc`) antes de pedir los datos. Otra BD: abrir la app con `?db=<nombre>`.

## Cómo abrirla e instalarla

1. **Enlace para el público:** `https://<servidor>/transporte_ui/static/app/index.html` (funciona siempre: son
   archivos estáticos y la app elige sola la base de datos). Los enlaces cortos `/app` y `/transporte/app` solo
   funcionan si el navegador ya tiene la BD fijada (p. ej. tras abrir `/transporte/consulta`); en un teléfono nuevo
   dan 404 porque el servidor tiene varias bases de datos. También hay un enlace al pie de `/transporte/consulta`.
2. Para usarla desde fuera de la red local hay que publicar Odoo con el túnel de Cloudflare, que además da el
   **HTTPS** que exige la instalación:
   ```bash
   docker compose --profile tunel up -d cloudflared-odoo
   docker logs cloudflared_odoo 2>&1 | grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' | tail -1
   ```
   El enlace para el público queda `https://<url-del-túnel>/transporte_ui/static/app/index.html`. Se puede convertir en un **código QR** para
   pegarlo en las paradas.
3. **Android (Chrome):** abrir el enlace ▸ pestaña *Info* ▸ **Instalar la app** (o menú ⋮ ▸ *Instalar app*).
   **iPhone (Safari):** *Compartir* ▸ *Agregar a pantalla de inicio*.

En `http://localhost` también se puede instalar (para la demostración en la PC); por una IP de la red local sin
HTTPS se abre, pero el navegador no ofrece instalarla.

## Pruebas

`addons/transporte_ui/tests/test_app_movil.py`: enlace corto, archivos servidos sin sesión, manifiesto instalable
(íconos 192/512 y *maskable*) y datos públicos que consume la app.
