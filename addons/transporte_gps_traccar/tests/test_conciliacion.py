# -*- coding: utf-8 -*-
"""D-11: posiciones que Traccar recibe con retraso (buffer del teléfono) y reenvío con id provisional.

`TraccarFalso` se comporta como `GET /api/positions?deviceId&from&to`: filtra por hora GPS (fixTime), igual que
Traccar. Por eso reproduce el defecto: una posición atrasada queda fuera de la ventana de la sincronización normal.
"""
from datetime import timedelta
from unittest import mock

from odoo import fields
from odoo.tests.common import tagged

from ..lib import traccar_parser
from .test_gps_integracion import ID_BASE, LAT0, LAT1, LON0, LON1, GpsCommon, raw_pos


class TraccarFalso(object):
    """Traccar en memoria: solo «guarda» las posiciones que se le entregan con `recibir`."""

    def __init__(self):
        self.guardadas = []

    def recibir(self, *crudas):
        self.guardadas.extend(crudas)

    def get_positions(self, device_id, desde, hasta):
        d, h = traccar_parser.parse_fecha_traccar(desde), traccar_parser.parse_fecha_traccar(hasta)
        return [r for r in self.guardadas if r['deviceId'] == device_id
                and d <= traccar_parser.parse_fecha_traccar(r['fixTime']) <= h]


@tagged('post_install', '-at_install')
class TestConciliacionD11(GpsCommon):

    def setUp(self):
        super().setUp()
        self.traccar = TraccarFalso()
        self.Pos = self.env['transporte.gps.posicion']
        self.ahora = fields.Datetime.now()

    def _ids(self, *pids):
        return [ID_BASE + p for p in pids]

    def _en_odoo(self, *pids):
        return self.Pos.search([('traccar_position_id', 'in', self._ids(*pids))])

    def _conciliar(self, dias=7):
        # Ventana hasta mañana: las posiciones del recorrido en curso se fechan desde t0 (hora de inicio).
        return self.bus._conciliar_traccar(self.ahora - timedelta(days=dias), self.ahora + timedelta(days=1),
                                           client=self.traccar)

    def _posiciones_atrasadas(self):
        """Posiciones del 24–26/11 que el teléfono envió el 27/11 (caso real), aquí 3 y 2 días antes."""
        viejas = [raw_pos(100 + i, 901, LAT1, LON1, self.ahora - timedelta(days=3, minutes=-i)) for i in range(3)]
        viejas += [raw_pos(110 + i, 901, LAT1, LON1, self.ahora - timedelta(days=2, minutes=-(10 + i))) for i in range(2)]
        return viejas

    def test_pb03_reproduce_d11_y_la_conciliacion_recupera(self):
        """PB-03 automatizada: corte, posiciones guardadas en el teléfono y reenvío tardío."""
        self.traccar.recibir(raw_pos(1, 901, LAT0, LON0, self.ahora - timedelta(seconds=30)))
        self.bus._sincronizar_traccar('cron', client=self.traccar)
        self.traccar.recibir(*self._posiciones_atrasadas())

        # Antes de la corrección: la sincronización de cada minuto no ve posiciones con hora GPS antigua.
        log = self.bus._sincronizar_traccar('cron', client=self.traccar)
        self.assertEqual(log.posiciones_nuevas, 0)
        self.assertFalse(self._en_odoo(100, 101, 102, 110, 111))

        log = self._conciliar()
        self.assertEqual((log.origen, log.posiciones_nuevas, log.posiciones_ya_presentes, log.ok),
                         ('conciliacion', 5, 1, True))
        recuperadas = self._en_odoo(100, 101, 102, 110, 111)
        self.assertEqual(len(recuperadas), 5)
        # Hora GPS original conservada.
        esperadas = {p['id']: traccar_parser.parse_fecha_traccar(p['fixTime'])
                     for p in self._posiciones_atrasadas()}
        for pos in recuperadas:
            self.assertEqual(pos.fecha_gps, esperadas[pos.traccar_position_id])

    def test_atrasadas_no_se_asocian_a_recorridos_ni_mueven_la_ultima_ubicacion(self):
        self.traccar.recibir(raw_pos(1, 901, LAT0, LON0, self.ahora - timedelta(seconds=30)))
        self.bus._sincronizar_traccar('cron', client=self.traccar)
        ultima = self.bus.ultima_posicion_id
        self.traccar.recibir(*self._posiciones_atrasadas())
        self._conciliar()
        self.assertFalse(self._en_odoo(100, 101, 102, 110, 111).mapped('viaje_id'),
                         'Anteriores a la salida real: no pertenecen al recorrido en curso')
        self.assertEqual(self.bus.ultima_posicion_id, ultima, 'La última ubicación no retrocede en el tiempo')
        self.assertEqual(self.bus.estado_senal, 'con_senal')

    def test_idempotente_y_sin_duplicados(self):
        self.traccar.recibir(*self._posiciones_atrasadas())
        primera = self._conciliar()
        segunda = self._conciliar()
        self.assertEqual((primera.posiciones_nuevas, segunda.posiciones_nuevas), (5, 0))
        self.assertEqual(segunda.posiciones_ya_presentes, 5)
        self.assertEqual(segunda.duplicados_descartados, 0, '«Ya presentes» no se cuentan como duplicados recibidos')
        self.assertEqual(len(self._en_odoo(100, 101, 102, 110, 111)), 5)

    def test_bordes_de_tramo_no_duplican(self):
        """Una posición justo en el límite entre dos tramos de 24 h aparece en ambos tramos."""
        hasta = self.ahora + timedelta(minutes=1)
        desde = hasta - timedelta(days=2)
        self.traccar.recibir(raw_pos(120, 901, LAT1, LON1, desde + timedelta(hours=24)))
        log = self.bus._conciliar_traccar(desde, hasta, client=self.traccar)
        self.assertEqual((log.posiciones_traidas, log.posiciones_nuevas), (2, 1))
        self.assertEqual(len(self._en_odoo(120)), 1)

    def test_fuera_de_orden_dentro_del_viaje_marca_la_parada_con_su_hora_gps(self):
        t0 = self.t0
        lejos = LAT0 + 0.01  # ~1,1 km al norte de P1
        self.traccar.recibir(raw_pos(130, 901, lejos, LON0, t0 + timedelta(seconds=60)),
                             raw_pos(132, 901, LAT1, LON1, t0 + timedelta(seconds=180)))
        self._conciliar(dias=1)
        p1, p2 = self.viaje.parada_line_ids.sorted('secuencia')
        self.assertEqual((p1.estado_parada, p2.estado_parada), ('pendiente', 'atendida'))
        hora_p2 = p2.hora_llegada_real

        # La posición sobre P1 (t0 + 120 s) llega tarde: la recupera la conciliación.
        self.traccar.recibir(raw_pos(131, 901, LAT0, LON0, t0 + timedelta(seconds=120)))
        self.assertEqual(self._conciliar(dias=1).posiciones_nuevas, 1)
        self.assertEqual(self._en_odoo(131).viaje_id, self.viaje)
        self.assertEqual(p1.estado_parada, 'atendida')
        self.assertTrue(t0 + timedelta(seconds=60) <= p1.hora_llegada_real <= t0 + timedelta(seconds=120),
                        'Hora GPS de la posición atrasada, no la hora de recepción')
        self.assertEqual(p2.hora_llegada_real, hora_p2, 'Una parada ya atendida no se modifica')

    def test_recorrido_cerrado_no_recibe_posiciones_tardias(self):
        self.traccar.recibir(raw_pos(140, 901, LAT0, LON0, self.t0 + timedelta(seconds=30)))
        self.viaje.action_completar()
        self._conciliar(dias=1)
        self.assertTrue(self._en_odoo(140))
        self.assertFalse(self._en_odoo(140).viaje_id)

    def test_cron_respeta_la_ventana_configurada(self):
        self.traccar.recibir(*self._posiciones_atrasadas())
        self.env['ir.config_parameter'].sudo().set_param('transporte_gps.dias_conciliacion', '2')
        with mock.patch.object(type(self.bus), '_traccar_client', return_value=self.traccar):
            self.env['fleet.vehicle']._cron_conciliar_traccar()
        # Solo las de hace 2 días entran en la ventana; las de hace 3 días no.
        self.assertEqual(len(self._en_odoo(110, 111)), 2)
        self.assertFalse(self._en_odoo(100, 101, 102))

    def test_error_de_traccar_queda_en_el_log(self):
        from ..lib.traccar_client import TraccarError
        cliente = mock.Mock()
        cliente.get_positions.side_effect = TraccarError('Traccar caído')
        hasta = self.ahora
        log = self.bus._conciliar_traccar(hasta - timedelta(days=1), hasta, client=cliente)
        self.assertFalse(log.ok)
        self.assertIn('Traccar caído', log.error)

    def test_recuperar_historial_solo_gestores(self):
        from odoo.exceptions import AccessError
        consulta = self.env['res.users'].create({
            'name': 'Consulta D11', 'login': 'consulta_d11',
            'groups_id': [(6, 0, [self.env.ref('transporte_core.group_transporte_user').id])]})
        with self.assertRaises(AccessError):
            self.bus.with_user(consulta).recuperar_historial_traccar(self.ahora - timedelta(days=1))


@tagged('post_install', '-at_install')
class TestWebhookIdProvisional(GpsCommon):
    """Traccar reenvía (forward.type=json) antes de guardar: position.id = 0."""

    def setUp(self):
        super().setUp()
        self.traccar = TraccarFalso()
        self.parche = mock.patch.object(type(self.bus), '_traccar_client', return_value=self.traccar)
        self.parche.start()
        self.addCleanup(self.parche.stop)
        self.Pos = self.env['transporte.gps.posicion']

    def _forward(self, raw):
        """Payload tal como lo reenvía Traccar: misma posición, pero id 0."""
        return traccar_parser.parse_payload_forward({'position': dict(raw, id=0)})

    def test_id_cero_no_se_registra_con_ese_id_y_se_consulta_la_api(self):
        definitiva = raw_pos(200, 901, LAT0, LON0, fields.Datetime.now() - timedelta(seconds=30))
        self.traccar.recibir(definitiva)  # Traccar ya la guardó cuando Odoo consulta
        res = self.env['fleet.vehicle'].procesar_webhook(self._forward(definitiva))
        self.assertEqual(res, {'nuevas': 1, 'duplicadas': 0, 'id_provisional': True})
        self.assertFalse(self.Pos.search([('traccar_position_id', '<=', 0)]))
        self.assertEqual(len(self.Pos.search([('traccar_position_id', '=', ID_BASE + 200)])), 1)

    def test_reenvios_repetidos_son_idempotentes(self):
        definitiva = raw_pos(201, 901, LAT0, LON0, fields.Datetime.now() - timedelta(seconds=30))
        self.traccar.recibir(definitiva)
        for _i in range(3):
            self.env['fleet.vehicle'].procesar_webhook(self._forward(definitiva))
        self.assertEqual(len(self.Pos.search([('traccar_position_id', '=', ID_BASE + 201)])), 1)
        self.assertFalse(self.Pos.search([('traccar_position_id', '<=', 0)]))

    def test_aun_no_guardada_en_traccar_no_se_pierde_ni_se_inventa(self):
        """Si Traccar todavía no la guardó, Odoo no registra nada; la próxima sincronización la trae."""
        definitiva = raw_pos(202, 901, LAT0, LON0, fields.Datetime.now() - timedelta(seconds=30))
        res = self.env['fleet.vehicle'].procesar_webhook(self._forward(definitiva))
        self.assertEqual(res['nuevas'], 0)
        self.assertFalse(self.Pos.search(['|', ('traccar_position_id', '<=', 0),
                                          ('traccar_position_id', '=', ID_BASE + 202)]))
        self.traccar.recibir(definitiva)
        self.assertEqual(self.bus._sincronizar_traccar('cron').posiciones_nuevas, 1)

    def test_id_definitivo_se_sigue_registrando_directamente(self):
        raw = raw_pos(203, 901, LAT0, LON0, fields.Datetime.now() - timedelta(seconds=30))
        res = self.env['fleet.vehicle'].procesar_webhook(traccar_parser.parse_payload_forward({'position': raw}))
        self.assertEqual(res, {'nuevas': 1, 'duplicadas': 0})
