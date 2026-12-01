# -*- coding: utf-8 -*-
"""Consulta pública de buses y horarios: página web de Odoo, de solo lectura y sin cuenta.

- Solo GET: no existe ninguna ruta pública que cree, modifique o elimine registros.
- El visitante anónimo no obtiene permisos sobre modelos: los datos salen de
  `transporte.consulta.publica._datos_publicos()` (lista blanca de campos; ver su docstring).
- El backend administrativo (/web, /web/dataset/call_kw...) sigue exigiendo autenticación.
- No se pide ni se registra la ubicación de quien consulta.
"""
from odoo import http
from odoo.http import request

CABECERAS = [('Cache-Control', 'no-store'), ('X-Robots-Tag', 'noindex, nofollow')]
URL_APP = '/transporte_ui/static/app/index.html'


class ConsultaPublica(http.Controller):

    def _datos(self):
        return request.env['transporte.consulta.publica'].sudo()._datos_publicos()

    @http.route('/transporte/consulta', type='http', auth='public', methods=['GET'])
    def consulta(self, **kwargs):
        respuesta = request.render('transporte_ui.consulta_publica', {'datos': self._datos()})
        respuesta.headers.update(dict(CABECERAS))
        return respuesta

    @http.route(['/app', '/transporte/app'], type='http', auth='public', methods=['GET'])
    def app_movil(self, **kwargs):
        """Enlace corto a la app pública instalable (PWA). Sus archivos son estáticos y usan los mismos datos
        de solo lectura de /transporte/consulta/datos: no expone nada nuevo."""
        return request.redirect(URL_APP, local=True)

    @http.route('/transporte/consulta/datos', type='http', auth='public', methods=['GET'])
    def consulta_datos(self, **kwargs):
        return request.make_json_response(self._datos(), headers=CABECERAS)
