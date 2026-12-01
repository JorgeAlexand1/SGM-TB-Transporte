# -*- coding: utf-8 -*-
"""Consulta pública /transporte/consulta: acceso sin cuenta, solo lectura y lista blanca de datos.

Comprueba también que el acceso anónimo NO abre el backend ni permite escribir, y que las funciones
administrativas siguen protegidas por autenticación y grupos.
"""
import json
from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests.common import HttpCase, new_test_user, tagged

SECRETOS = ('Conductor Reservado', '987654', 'tok-secreto-publico', '-1.2401', '-78.6201', 'traccar', 'Traccar')
CLAVES_PERMITIDAS = {
    'actualizado', 'minutos_sin_senal', 'lineas', 'flota',
    'codigo', 'nombre', 'color', 'origen', 'destino', 'duracion_min', 'paradas', 'proximas_salidas', 'buses',
    'orden', 'minutos', 'hora', 'bus',
    'estado', 'retraso_min', 'salida', 'proxima_parada', 'hora_programada', 'llegada_estimada', 'informacion_gps',
    'aviso', 'ultima_actualizacion', 'demostracion', 'ruta',
}


def _claves(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from _claves(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _claves(v)


@tagged('post_install', '-at_install')
class TestConsultaPublica(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        env['ir.config_parameter'].sudo().set_param('transporte_gps.traccar_token', 'tok-secreto-publico')
        marca = env['fleet.vehicle.model.brand'].create({'name': 'PUB'})
        modelo = env['fleet.vehicle.model'].create({'name': 'PUB Bus', 'brand_id': marca.id})
        cls.bus = env['fleet.vehicle'].create({'model_id': modelo.id, 'license_plate': 'PUB-001',
                                               'es_bus_pasajeros': True, 'traccar_device_id': 987654})
        p1 = env['transporte.parada'].create({'name': 'Parada Pública Uno', 'codigo': 'PUB-P1',
                                              'latitude': -1.2401, 'longitude': -78.6201, 'radio_deteccion': 40})
        p2 = env['transporte.parada'].create({'name': 'Parada Pública Dos', 'codigo': 'PUB-P2',
                                              'latitude': -1.2501, 'longitude': -78.6301, 'radio_deteccion': 40})
        cls.ruta = env['transporte.ruta'].create({
            'name': 'Línea Pública Centro', 'codigo': 'PUB-L1', 'tiempo_estimado_min': 20,
            'parada_ids': [(0, 0, {'parada_id': p1.id, 'secuencia': 1, 'tiempo_desde_origen_min': 0}),
                           (0, 0, {'parada_id': p2.id, 'secuencia': 2, 'tiempo_desde_origen_min': 20})]})
        conductor = env['hr.employee'].create({
            'name': 'Conductor Reservado', 'es_conductor': True, 'licencia_nro': 'PUB-LIC',
            'licencia_fecha_vencimiento': fields.Date.today() + timedelta(days=365)})
        salida = fields.Datetime.now() - timedelta(minutes=2)
        cls.viaje = env['transporte.viaje'].create({
            'ruta_id': cls.ruta.id, 'vehicle_id': cls.bus.id, 'driver_id': conductor.id,
            'hora_salida_planificada': salida})
        cls.viaje.action_programar()
        cls.viaje.action_iniciar()
        pos = env['transporte.gps.posicion'].sudo().create({
            'traccar_position_id': 1_700_000_001, 'vehicle_id': cls.bus.id, 'latitud': -1.2401,
            'longitud': -78.6201, 'fecha_gps': fields.Datetime.now() - timedelta(seconds=30), 'valida': True})
        cls.bus.sudo().write({'ultima_posicion_id': pos.id})

    def setUp(self):
        super().setUp()
        self.authenticate(None, None)  # visitante sin cuenta: sesión anónima, sin usuario

    # ------------------------------------------------------------------ acceso público
    def test_pagina_publica_sin_cuenta(self):
        r = self.url_open('/transporte/consulta')
        self.assertEqual(r.status_code, 200)
        self.assertNotIn('/web/login?redirect', r.url)
        html = r.text
        for visible in ('Línea Pública Centro', 'PUB-L1', 'PUB-001', 'Parada Pública Dos', 'Próxima parada',
                        'llegada estimada', 'GPS al día'):
            self.assertIn(visible, html)
        self.assertEqual(r.headers.get('Cache-Control'), 'no-store')
        for secreto in SECRETOS:
            self.assertNotIn(secreto, html, secreto)

    def test_datos_json_solo_campos_autorizados(self):
        r = self.url_open('/transporte/consulta/datos')
        self.assertEqual(r.status_code, 200)
        datos = r.json()
        self.assertLessEqual(set(_claves(datos)), CLAVES_PERMITIDAS)
        texto = json.dumps(datos, ensure_ascii=False)
        for secreto in SECRETOS + ('1700000001', '"id"', 'lat', 'lon', 'driver', 'device'):
            self.assertNotIn(secreto, texto, secreto)
        linea = next(l for l in datos['lineas'] if l['codigo'] == 'PUB-L1')
        bus = linea['buses'][0]
        self.assertEqual((bus['bus'], bus['informacion_gps'], bus['proxima_parada']),
                         ('PUB-001', 'reciente', 'Parada Pública Uno'))
        self.assertTrue(bus['llegada_estimada'])

    def test_informacion_desactualizada_muestra_aviso_y_no_estima(self):
        self.bus.ultima_posicion_id.sudo().write({'fecha_gps': fields.Datetime.now() - timedelta(hours=2)})
        datos = self.url_open('/transporte/consulta/datos').json()
        bus = next(l for l in datos['lineas'] if l['codigo'] == 'PUB-L1')['buses'][0]
        self.assertEqual(bus['informacion_gps'], 'ultima')
        self.assertFalse(bus['llegada_estimada'])
        self.assertTrue(bus['hora_programada'])
        self.assertIn('desactualizada', bus['aviso'])
        self.assertIn('GPS desactualizado', self.url_open('/transporte/consulta').text)

    # ------------------------------------------------------------------ solo lectura
    def test_escritura_publica_rechazada(self):
        for url in ('/transporte/consulta', '/transporte/consulta/datos'):
            r = self.opener.post(self.base_url() + url, data={'state': 'cancelled'}, timeout=12)
            self.assertIn(r.status_code, (403, 404, 405), url)
        self.assertEqual(self.viaje.state, 'in_progress')

    def test_rpc_anonimo_rechazado(self):
        payload = {'jsonrpc': '2.0', 'method': 'call', 'id': 1, 'params': {
            'model': 'transporte.viaje', 'method': 'write',
            'args': [[self.viaje.id], {'state': 'cancelled'}], 'kwargs': {}}}
        r = self.url_open('/web/dataset/call_kw/transporte.viaje/write', data=json.dumps(payload),
                          headers={'Content-Type': 'application/json'})
        self.assertIn('error', r.json())
        lectura = dict(payload, params=dict(payload['params'], method='read', args=[[self.viaje.id], ['driver_id']]))
        self.assertIn('error', self.url_open('/web/dataset/call_kw/transporte.viaje/read', data=json.dumps(lectura),
                                             headers={'Content-Type': 'application/json'}).json())
        self.assertEqual(self.viaje.state, 'in_progress')

    def test_backend_exige_autenticacion(self):
        r = self.url_open('/web')
        self.assertIn('/web/login', r.url)

    def test_usuario_publico_sin_permisos_sobre_modelos(self):
        publico = self.env.ref('base.public_user')
        for modelo in ('transporte.viaje', 'transporte.ruta', 'transporte.parada', 'fleet.vehicle',
                       'transporte.gps.posicion', 'transporte.gps.sync.log', 'hr.employee',
                       'transporte.incidencia', 'ir.config_parameter'):
            self.assertFalse(self.env[modelo].with_user(publico).check_access_rights('read', raise_exception=False),
                             modelo)

    def test_metodo_de_datos_no_es_invocable_por_rpc(self):
        """`_datos_publicos` es privado: ni un usuario interno puede llamarlo por RPC para saltarse la lista blanca."""
        new_test_user(self.env, login='consulta_pub', groups='transporte_core.group_transporte_user')
        self.authenticate('consulta_pub', 'consulta_pub')
        payload = {'jsonrpc': '2.0', 'method': 'call', 'id': 1, 'params': {
            'model': 'transporte.consulta.publica', 'method': '_datos_publicos', 'args': [], 'kwargs': {}}}
        r = self.url_open('/web/dataset/call_kw/transporte.consulta.publica/_datos_publicos',
                          data=json.dumps(payload), headers={'Content-Type': 'application/json'})
        self.assertIn('error', r.json())

    # ------------------------------------------------------------------ funciones administrativas protegidas
    def test_operaciones_administrativas_solo_para_el_administrador(self):
        consulta = new_test_user(self.env, login='consulta_ops', groups='transporte_core.group_transporte_user')
        with self.assertRaises(AccessError):
            self.viaje.with_user(consulta).action_completar()
        gestor = new_test_user(self.env, login='gestor_ops', groups='transporte_core.group_transporte_manager')
        self.viaje.with_user(gestor).action_completar()
        self.assertEqual((self.viaje.state, self.viaje.metodo_finalizacion), ('completed', 'manual'))
