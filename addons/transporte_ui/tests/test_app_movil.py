# -*- coding: utf-8 -*-
"""App móvil pública (PWA): se sirve sin cuenta, es instalable y no abre el backend."""
import json

from odoo.tests.common import HttpCase, tagged

BASE = '/transporte_ui/static/app/'


@tagged('post_install', '-at_install')
class TestAppMovil(HttpCase):

    def test_enlace_corto_redirige_a_la_app(self):
        for ruta in ('/app', '/transporte/app'):
            r = self.url_open(ruta, allow_redirects=False)
            self.assertIn(r.status_code, (301, 302, 303), ruta)
            self.assertTrue(r.headers['Location'].endswith(BASE + 'index.html'), ruta)

    def test_archivos_de_la_app_sin_sesion(self):
        for archivo in ('index.html', 'app.js', 'app.css', 'sw.js', 'manifest.json',
                        'icono-192.png', 'icono-512.png', 'icono-maskable-512.png', 'icono.svg'):
            r = self.url_open(BASE + archivo)
            self.assertEqual(r.status_code, 200, archivo)
        html = self.url_open(BASE + 'index.html').text
        self.assertIn('rel="manifest" href="manifest.json"', html)
        self.assertNotIn('/web/dataset', self.url_open(BASE + 'app.js').text)

    def test_manifiesto_instalable(self):
        m = json.loads(self.url_open(BASE + 'manifest.json').text)
        self.assertEqual(m['display'], 'standalone')
        self.assertTrue(m['start_url'] and m['name'] and m['short_name'])
        tamanos = {i['sizes'] for i in m['icons'] if i['type'] == 'image/png'}
        self.assertTrue({'192x192', '512x512'} <= tamanos)
        self.assertTrue(any(i.get('purpose') == 'maskable' for i in m['icons']))

    def test_datos_publicos_que_usa_la_app(self):
        r = self.url_open('/transporte/consulta/datos')
        self.assertEqual(r.status_code, 200)
        datos = r.json()
        self.assertTrue({'actualizado', 'lineas', 'flota', 'minutos_sin_senal'} <= set(datos))
