# -*- coding: utf-8 -*-
"""Finalización automática de recorridos al llegar a la última parada (el administrador inicia; el GPS finaliza).

Escenario de GpsCommon: ruta P1 → P2 (~780 m, P2 a 10 min del origen), recorrido iniciado en t0 con el bus GPS-001
(dispositivo 901). Con el progreso mínimo por defecto (50 %) la llegada a P2 solo cierra el recorrido si pasaron
≥ 5 min desde la salida, el bus se alejó del destino y recorrió ≥ 390 m.
"""
from datetime import timedelta
from unittest import mock

from odoo import fields
from odoo.tests.common import tagged
from odoo.tools import mute_logger

from ..lib.traccar_client import TraccarError
from .test_conciliacion import TraccarFalso
from .test_gps_integracion import ID_BASE, LAT0, LAT1, LON0, LON1, GpsCommon, raw_pos

LAT_MED, LON_MED = (LAT0 + LAT1) / 2, (LON0 + LON1) / 2


@tagged('post_install', '-at_install')
class TestFinalizacionAutomatica(GpsCommon):

    def setUp(self):
        super().setUp()
        self.param = self.env['ir.config_parameter'].sudo()
        self.param.set_param('transporte_gps.finalizacion_automatica', 'True')
        self.Pos = self.env['transporte.gps.posicion']

    def _trayecto(self, llegada_min=8, base=1):
        """P1 al salir, punto medio y llegada a P2 a los `llegada_min` minutos (hora GPS)."""
        t0 = self.viaje.hora_salida_real
        return [raw_pos(base, 901, LAT0, LON0, t0 + timedelta(seconds=30)),
                raw_pos(base + 1, 901, LAT_MED, LON_MED, t0 + timedelta(minutes=llegada_min - 4)),
                raw_pos(base + 2, 901, LAT1, LON1, t0 + timedelta(minutes=llegada_min))]

    def _salida_hace(self, minutos):
        """Fija la salida real en el pasado: TraccarFalso, como la API real, no devuelve posiciones futuras."""
        self.viaje.write({'hora_salida_real': (fields.Datetime.now() - timedelta(minutes=minutos)).replace(microsecond=0)})
        return self.viaje.hora_salida_real

    def _hora(self, raw):
        return fields.Datetime.to_datetime(raw['fixTime'][:19].replace('T', ' '))

    # ------------------------------------------------------------------ caso nominal
    def test_llega_a_la_ultima_parada_y_finaliza_con_la_hora_gps(self):
        crudas = self._trayecto()
        self._sync(crudas)
        v = self.viaje
        self.assertEqual(v.state, 'completed')
        self.assertEqual(v.metodo_finalizacion, 'gps')
        # Hora GPS de la llegada, no la hora de sincronización de Odoo.
        self.assertEqual(v.hora_llegada_real, self._hora(crudas[-1]))
        self.assertNotEqual(v.hora_llegada_real.replace(second=0), fields.Datetime.now().replace(second=0))
        final = v.parada_line_ids.sorted('secuencia')[-1]
        self.assertEqual((final.estado_parada, final.metodo_registro), ('atendida', 'gps'))
        self.assertEqual(final.hora_llegada_real, v.hora_llegada_real)
        self.assertEqual(self.bus.estado_operativo, 'disponible')
        self.assertTrue(v.message_ids.filtered(lambda m: 'finalizado automáticamente' in (m.body or '')))

    def test_segmento_interpola_la_hora_de_paso_por_la_ultima_parada(self):
        """Ningún reporte cae dentro del radio: se cruza P2 entre dos reportes de 120 s."""
        t0 = self.t0
        self._sync([raw_pos(1, 901, LAT0, LON0, t0 + timedelta(seconds=30)),
                    raw_pos(2, 901, LAT1 + 0.002, LON1 + 0.002, t0 + timedelta(minutes=7)),
                    raw_pos(3, 901, LAT1 - 0.002, LON1 - 0.002, t0 + timedelta(minutes=9))])
        self.assertEqual((self.viaje.state, self.viaje.metodo_finalizacion), ('completed', 'gps'))
        self.assertTrue(t0 + timedelta(minutes=7) < self.viaje.hora_llegada_real < t0 + timedelta(minutes=9))

    def test_por_punto_no_detecta_el_cruce_entre_reportes(self):
        self.param.set_param('transporte_gps.geocerca_modo', 'punto')
        t0 = self.t0
        self._sync([raw_pos(1, 901, LAT0, LON0, t0 + timedelta(seconds=30)),
                    raw_pos(2, 901, LAT1 + 0.002, LON1 + 0.002, t0 + timedelta(minutes=7)),
                    raw_pos(3, 901, LAT1 - 0.002, LON1 - 0.002, t0 + timedelta(minutes=9))])
        self.assertEqual(self.viaje.state, 'in_progress')
        # Con una muestra dentro del radio, el modo punto sí finaliza.
        self._sync([raw_pos(4, 901, LAT1, LON1, t0 + timedelta(minutes=10))])
        self.assertEqual((self.viaje.state, self.viaje.hora_llegada_real), ('completed', t0 + timedelta(minutes=10)))

    # ------------------------------------------------------------------ protección contra cierres accidentales
    def test_pasar_cerca_del_destino_al_inicio_no_finaliza(self):
        t0 = self.t0
        self._sync([raw_pos(1, 901, LAT1, LON1, t0 + timedelta(seconds=30))])   # junto a P2 al salir
        self.assertEqual(self.viaje.state, 'in_progress')
        self._sync([raw_pos(2, 901, LAT0, LON0, t0 + timedelta(minutes=2)),
                    raw_pos(3, 901, LAT_MED, LON_MED, t0 + timedelta(minutes=5)),
                    raw_pos(4, 901, LAT1, LON1, t0 + timedelta(minutes=9))])
        self.assertEqual(self.viaje.state, 'completed')
        self.assertEqual(self.viaje.hora_llegada_real, t0 + timedelta(minutes=9))

    def test_llegada_demasiado_pronto_no_finaliza(self):
        """El bus llega a P2 a los 2 min (< 50 % de los 10 min estimados): queda en curso."""
        self._sync(self._trayecto(llegada_min=2))
        self.assertEqual(self.viaje.state, 'in_progress')

    def test_posicion_fuera_de_orden_no_finaliza(self):
        """Una posición atrasada en P2 (más antigua que la última ya recibida) no cierra el recorrido."""
        t0 = self.t0
        self._sync([raw_pos(1, 901, LAT0, LON0, t0 + timedelta(seconds=30)),
                    raw_pos(2, 901, LAT_MED, LON_MED, t0 + timedelta(minutes=9))])
        self._sync([raw_pos(3, 901, LAT1, LON1, t0 + timedelta(minutes=8))])
        self.assertTrue(self.Pos.search([('traccar_position_id', '=', ID_BASE + 3)]).viaje_id)
        self.assertEqual(self.viaje.state, 'in_progress')

    def test_posicion_antigua_no_finaliza_y_una_reciente_si(self):
        ahora = fields.Datetime.now()
        self.viaje.write({'hora_salida_real': ahora - timedelta(hours=2)})
        self._sync([raw_pos(1, 901, LAT0, LON0, ahora - timedelta(minutes=100)),
                    raw_pos(2, 901, LAT_MED, LON_MED, ahora - timedelta(minutes=80)),
                    raw_pos(3, 901, LAT1, LON1, ahora - timedelta(minutes=60))])  # > 30 min de antigüedad
        self.assertEqual(self.viaje.state, 'in_progress')
        self._sync([raw_pos(4, 901, LAT1, LON1, ahora - timedelta(minutes=1))])
        self.assertEqual(self.viaje.state, 'completed')
        self.assertEqual(self.viaje.hora_llegada_real, (ahora - timedelta(minutes=1)).replace(microsecond=0))

    def test_posicion_invalida_o_simulada_no_finaliza(self):
        t0 = self.t0
        self._sync(self._trayecto()[:2] + [raw_pos(3, 901, LAT1, LON1, t0 + timedelta(minutes=8), valid=False)])
        self.assertEqual(self.viaje.state, 'in_progress')
        parsed = [{'traccar_position_id': -900, 'traccar_device_id': 901, 'latitud': LAT1, 'longitud': LON1,
                   'fecha_gps': t0 + timedelta(minutes=9), 'velocidad_kmh': 0.0, 'valida': True}]
        res = self.Pos.registrar_posiciones(self.bus, parsed, simulado=True)
        self.bus._procesar_posiciones_nuevas(res['nuevas'])
        self.assertEqual(self.viaje.state, 'in_progress')

    # ------------------------------------------------------------------ paradas intermedias omitidas
    def test_paradas_intermedias_omitidas_se_conservan(self):
        env = self.env
        px = env['transporte.parada'].create({'name': 'GPS PX', 'codigo': 'GPS-PX', 'latitude': LAT0 - 0.01,
                                              'longitude': LON0 + 0.01, 'radio_deteccion': 50})
        ruta = env['transporte.ruta'].create({'name': 'GPS Ruta 3', 'codigo': 'GPS-R3', 'tipo_ruta': 'urbana',
                                              'tiempo_estimado_min': 20})
        for sec, parada, minutos in ((1, self.p1, 0), (2, px, 5), (3, self.p2, 10)):
            env['transporte.ruta.parada'].create({'ruta_id': ruta.id, 'parada_id': parada.id, 'secuencia': sec,
                                                  'tiempo_desde_origen_min': minutos})
        self.viaje.action_cancelar()  # libera el bus para el recorrido de 3 paradas
        salida = fields.Datetime.now() + timedelta(hours=3)
        v = env['transporte.viaje'].create({'ruta_id': ruta.id, 'vehicle_id': self.bus.id,
                                            'hora_salida_planificada': salida})
        v.action_programar()
        v.action_iniciar()
        t0 = v.hora_salida_real
        self._sync([raw_pos(11, 901, LAT0, LON0, t0 + timedelta(seconds=30)),
                    raw_pos(12, 901, LAT_MED, LON_MED, t0 + timedelta(minutes=4)),
                    raw_pos(13, 901, LAT1, LON1, t0 + timedelta(minutes=8))])
        self.assertEqual((v.state, v.metodo_finalizacion), ('completed', 'gps'))
        self.assertEqual(v.parada_line_ids.sorted('secuencia').mapped('estado_parada'),
                         ['atendida', 'omitida', 'atendida'])

    # ------------------------------------------------------------------ idempotencia y estados
    def test_duplicados_no_alteran_el_recorrido_finalizado(self):
        crudas = self._trayecto()
        self._sync(crudas)
        hora = self.viaje.hora_llegada_real
        mensajes = len(self.viaje.message_ids)
        log = self._sync(crudas + [dict(crudas[-1])])
        self.assertEqual((log.posiciones_nuevas, log.duplicados_descartados), (0, 4))
        self.assertEqual((self.viaje.state, self.viaje.hora_llegada_real), ('completed', hora))
        self.assertEqual(len(self.viaje.message_ids), mensajes)
        self.assertFalse(self.viaje._intentar_finalizacion_automatica(self.Pos.search([('viaje_id', '=', self.viaje.id)])))

    def test_finalizacion_manual_antes_que_la_automatica(self):
        self._sync(self._trayecto()[:2])
        self.viaje.action_completar()
        hora_manual = self.viaje.hora_llegada_real
        self._sync(self._trayecto()[2:])
        self.assertEqual((self.viaje.state, self.viaje.metodo_finalizacion), ('completed', 'manual'))
        self.assertEqual(self.viaje.hora_llegada_real, hora_manual)
        self.assertFalse(self.Pos.search([('traccar_position_id', '=', ID_BASE + 3)]).viaje_id)

    def test_recorrido_cancelado_no_se_finaliza(self):
        self.viaje.action_cancelar()
        self._sync(self._trayecto())
        self.assertEqual(self.viaje.state, 'cancelled')
        self.assertFalse(self.viaje.hora_llegada_real)

    def test_desactivada_no_finaliza(self):
        self.param.set_param('transporte_gps.finalizacion_automatica', 'False')
        self._sync(self._trayecto())
        self.assertEqual(self.viaje.state, 'in_progress')
        self.param.set_param('transporte_gps.finalizacion_automatica', 'True')
        self._sync([raw_pos(9, 901, LAT1, LON1, self.t0 + timedelta(minutes=10))])
        self.assertEqual(self.viaje.state, 'completed')

    def test_ajuste_desactivado_se_conserva(self):
        """El interruptor guarda 'False' explícito: desactivar no vuelve al valor por defecto (activa)."""
        ajustes = self.env['res.config.settings'].create({'gps_finalizacion_automatica': False})
        ajustes.execute()
        self.assertEqual(self.param.get_param('transporte_gps.finalizacion_automatica'), 'False')
        self.assertFalse(self.env['res.config.settings'].create({}).gps_finalizacion_automatica)
        self.assertFalse(self.env['transporte.viaje']._parametros_finalizacion()[0])

    # ------------------------------------------------------------------ fallos y regresiones D-11 / D-15
    def test_fallo_temporal_de_traccar_y_luego_finaliza(self):
        caido = mock.Mock()
        caido.get_positions.side_effect = TraccarError('Traccar inaccesible')
        log = self.bus._sincronizar_traccar('cron', client=caido)
        self.assertTrue(log.error)
        self.assertEqual(self.viaje.state, 'in_progress')
        self._sync(self._trayecto())
        self.assertEqual(self.viaje.state, 'completed')

    def test_d11_llegada_recuperada_tarde_por_la_conciliacion_no_finaliza(self):
        """La conciliación trae una llegada atrasada (más antigua que lo ya recibido): no cierra el recorrido."""
        traccar = TraccarFalso()
        t0 = self._salida_hace(20)
        traccar.recibir(raw_pos(1, 901, LAT0, LON0, t0 + timedelta(seconds=30)),
                        raw_pos(2, 901, LAT_MED, LON_MED, t0 + timedelta(minutes=14)))
        self.bus._sincronizar_traccar('cron', client=traccar)
        traccar.recibir(raw_pos(3, 901, LAT1, LON1, t0 + timedelta(minutes=12)))
        log = self.bus._conciliar_traccar(t0 - timedelta(days=1), t0 + timedelta(days=1), client=traccar)
        self.assertEqual(log.posiciones_nuevas, 1)
        self.assertEqual(self.viaje.state, 'in_progress')

    def test_d15_webhook_id_cero_no_finaliza_con_id_provisional(self):
        """El reenvío con id 0 no se registra; la llegada se toma de la API con su id definitivo."""
        traccar = TraccarFalso()
        t0 = self._salida_hace(10)
        traccar.recibir(*self._trayecto())
        parsed = {'traccar_position_id': 0, 'traccar_device_id': 901, 'latitud': LAT1, 'longitud': LON1,
                  'fecha_gps': t0 + timedelta(minutes=8), 'velocidad_kmh': 0.0, 'valida': True}
        with mock.patch.object(type(self.bus), '_traccar_client', return_value=traccar), \
                mock.patch.object(type(self.bus), '_fecha_desde_sync', return_value=t0 - timedelta(minutes=1)):
            res = self.env['fleet.vehicle'].procesar_webhook(parsed)
        self.assertTrue(res['id_provisional'])
        self.assertFalse(self.Pos.search([('traccar_position_id', '<=', 0), ('simulado', '=', False)]))
        self.assertEqual((self.viaje.state, self.viaje.metodo_finalizacion), ('completed', 'gps'))
        self.assertEqual(self.viaje.hora_llegada_real, t0 + timedelta(minutes=8))

    def test_error_al_finalizar_no_impide_guardar_posiciones(self):
        with mock.patch.object(type(self.viaje), '_completar_recorrido', side_effect=ValueError('falla')),                 mute_logger('odoo.addons.transporte_gps_traccar.models.fleet_vehicle'):
            log = self._sync(self._trayecto())
        self.assertEqual(log.posiciones_nuevas, 3)
        self.assertEqual(self.viaje.state, 'in_progress')
