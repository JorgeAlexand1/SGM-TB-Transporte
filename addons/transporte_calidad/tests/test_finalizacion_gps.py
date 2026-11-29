# -*- coding: utf-8 -*-
"""Finalización automática por GPS e integración con la evaluación de calidad.

La finalización automática y la manual deben dar el MISMO resultado (cumplimiento, retrasos, paradas omitidas,
incidencias, estado del bus); solo cambia la procedencia de la hora de llegada.
"""
from datetime import timedelta
from unittest import mock

from odoo import fields
from odoo.tests.common import tagged

from .test_calidad import P, CalidadCommon

ID_GPS = 1_600_000_000


@tagged('post_install', '-at_install')
class TestFinalizacionGpsCalidad(CalidadCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        modelo = cls.bus1.model_id
        cls.bus3 = cls.env['fleet.vehicle'].create({
            'model_id': modelo.id, 'license_plate': 'TCAL-003', 'traccar_device_id': 9903, 'es_bus_pasajeros': True})
        cls.env['ir.config_parameter'].sudo().set_param('transporte_gps.finalizacion_automatica', 'True')

    def _viaje_gps(self, bus, salida_real):
        salida = salida_real
        viaje = self.env['transporte.viaje'].create({
            'ruta_id': self.ruta1.id, 'vehicle_id': bus.id, 'hora_salida_planificada': salida})
        viaje.action_programar()
        viaje.action_iniciar()
        viaje.write({'hora_salida_real': salida_real})
        return viaje

    def _trayecto(self, bus, base, salida_real, omitir=(4,), retraso_min=0):
        """Posiciones sobre las paradas de TCAL-R1 (1..7) con `retraso_min`; las de `omitir` no se visitan."""
        crudas, n = [], 0
        for parada, minutos in ((1, 0), (2, 8), (3, 16), (4, 23), (5, 30), (6, 38), (7, 45)):
            if parada in omitir:
                continue
            n += 1
            t = salida_real + timedelta(minutes=minutos + (retraso_min if parada > 1 else 0), seconds=20)
            crudas.append({'id': ID_GPS + base + n, 'deviceId': bus.traccar_device_id, 'latitude': P[parada][0],
                           'longitude': P[parada][1], 'speed': 15.0, 'valid': True,
                           'fixTime': t.strftime('%Y-%m-%dT%H:%M:%S.000+00:00')})
        return crudas

    def _sync(self, bus, crudas):
        client = mock.Mock()
        client.get_positions.return_value = crudas
        return bus._sincronizar_traccar('manual', client=client)

    def _resumen(self, v):
        return {
            'state': v.state, 'resultado': v.resultado, 'completo': v.completo, 'puntual': v.puntual,
            'paradas_omitidas': v.paradas_omitidas, 'retraso_llegada_min': v.retraso_llegada_min,
            'duracion_real_min': v.duracion_real_min,
            'paradas': v.parada_line_ids.sorted('secuencia').mapped(lambda l: (l.estado_parada, l.puntualidad)),
            'incidencias': sorted(v.incidencia_ids.mapped('tipo')),
            'bus': v.vehicle_id.estado_operativo,
        }

    def test_automatica_y_manual_producen_la_misma_evaluacion(self):
        salida = fields.Datetime.now().replace(microsecond=0) - timedelta(minutes=52)
        auto = self._viaje_gps(self.bus1, salida)
        self._sync(self.bus1, self._trayecto(self.bus1, 0, salida, retraso_min=3))
        self.assertEqual((auto.state, auto.metodo_finalizacion), ('completed', 'gps'))

        param = self.env['ir.config_parameter'].sudo()
        param.set_param('transporte_gps.finalizacion_automatica', 'False')
        manual = self._viaje_gps(self.bus3, salida)
        self._sync(self.bus3, self._trayecto(self.bus3, 100, salida, retraso_min=3))
        self.assertEqual(manual.state, 'in_progress')
        with mock.patch.object(fields.Datetime, 'now', return_value=auto.hora_llegada_real):
            manual.action_completar()
        self.assertEqual(manual.metodo_finalizacion, 'manual')
        self.assertEqual(manual.hora_llegada_real, auto.hora_llegada_real)
        self.assertEqual(self._resumen(auto), self._resumen(manual))
        # La parada intermedia omitida se conserva y se refleja en la evaluación.
        self.assertEqual(auto.paradas_omitidas, 1)
        self.assertIn('parada_omitida', auto.incidencia_ids.mapped('tipo'))
        self.assertEqual(auto.resultado, 'incumple')

    def test_llegada_real_es_la_hora_gps_y_evalua_la_puntualidad(self):
        salida = fields.Datetime.now().replace(microsecond=0) - timedelta(minutes=50)
        viaje = self._viaje_gps(self.bus1, salida)
        crudas = self._trayecto(self.bus1, 200, salida, omitir=())
        self._sync(self.bus1, crudas)
        self.assertEqual(viaje.state, 'completed')
        self.assertEqual(viaje.hora_llegada_real, salida + timedelta(minutes=45, seconds=20))
        self.assertEqual(viaje.paradas_omitidas, 0)
        self.assertEqual(viaje.resultado, 'cumple')
        self.assertNotEqual(viaje.evaluado_en, False)

    def test_simulador_no_se_ve_afectado(self):
        """El simulador cierra sus recorridos con su propia hora; la finalización automática no interviene."""
        self._wizard(dias=1).action_generar()
        simulados = self.env['transporte.viaje'].search([('simulado', '=', True)])
        self.assertTrue(simulados)
        self.assertFalse(simulados.filtered(lambda v: v.metodo_finalizacion == 'gps'))
