# -*- coding: utf-8 -*-
"""D-11: medición complementaria de completitud Traccar → Odoo (no sustituye a los 12 indicadores)."""
from datetime import timedelta

from odoo import fields
from odoo.tests.common import TransactionCase, tagged

from odoo.addons.transporte_gps_traccar.tests.test_conciliacion import TraccarFalso
from odoo.addons.transporte_gps_traccar.tests.test_gps_integracion import ID_BASE, LAT0, LON0, raw_pos


@tagged('post_install', '-at_install')
class TestCompletitudSync(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.bus = cls.env['fleet.vehicle'].with_context(default_es_bus_pasajeros=True).create(
            {'license_plate': 'COMP-01', 'traccar_device_id': 902})
        cls.Dash = cls.env['transporte.calidad.dashboard']

    def setUp(self):
        super().setUp()
        self.traccar = TraccarFalso()
        ahora = fields.Datetime.now()
        self.viva = raw_pos(500, 902, LAT0, LON0, ahora - timedelta(minutes=1))
        self.atrasada = raw_pos(501, 902, LAT0, LON0, ahora - timedelta(days=2))
        self.traccar.recibir(self.viva, self.atrasada)
        self.bus._sincronizar_traccar('cron', client=self.traccar)  # solo trae la viva (D-11)

    def test_detecta_la_posicion_que_falta_y_sube_a_100_tras_conciliar(self):
        res = self.Dash.medir_completitud_sync(dias=7, client=self.traccar)
        self.assertEqual((res['total'], res['presentes'], res['faltantes'], res['valor']), (2, 1, 1, 50.0))
        med = self.env['transporte.calidad.medicion'].search([('tipo', '=', 'completitud_sync')], limit=1)
        self.assertEqual((med.valor, med.registros, med.ok), (50.0, 2, False))
        self.assertIn('COMP-01', med.detalle)

        ahora = fields.Datetime.now()
        self.bus._conciliar_traccar(ahora - timedelta(days=7), ahora + timedelta(minutes=1), client=self.traccar)
        res = self.Dash.medir_completitud_sync(dias=7, client=self.traccar)
        self.assertEqual((res['valor'], res['faltantes']), (100.0, 0))
        self.assertEqual(self.env['transporte.gps.posicion'].search_count(
            [('traccar_position_id', 'in', [ID_BASE + 500, ID_BASE + 501])]), 2)

    def test_dashboard_la_muestra_aparte_de_los_12_indicadores(self):
        self.Dash.medir_completitud_sync(dias=7, client=self.traccar)
        datos = self.Dash.get_dashboard_data({})
        self.assertEqual(set(datos['software']) - {'completitud_sync'},
                         {'integridad_gps', 'exactitud_sync', 'tiempo_respuesta', 'deteccion_correcta'})
        self.assertEqual(datos['software']['completitud_sync']['valor'], 50.0)

    def test_tiempo_de_respuesta_no_mezcla_la_medicion_de_completitud(self):
        self.Dash.medir_completitud_sync(dias=7, client=self.traccar)
        datos = self.Dash.get_dashboard_data({})
        tiempos = self.env['transporte.calidad.medicion'].search(
            [('tipo', 'in', ('dashboard', 'mapa', 'consulta_viajes', 'prueba_rendimiento'))])
        self.assertEqual(datos['software']['tiempo_respuesta']['mediciones'], len(tiempos))
