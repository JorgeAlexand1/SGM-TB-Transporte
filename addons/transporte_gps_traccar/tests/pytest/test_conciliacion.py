# -*- coding: utf-8 -*-
"""D-11: lógica pura de la conciliación Traccar → Odoo y del id definitivo de posición."""
from datetime import datetime, timedelta

import pytest

import conciliacion
import traccar_parser

T0 = datetime(2026, 11, 27, 21, 0, 0)
RAW = {'id': 1356, 'deviceId': 2, 'latitude': -1.2491, 'longitude': -78.6167, 'speed': 0.0,
       'fixTime': '2026-11-25T19:00:54.000+00:00'}


class TestIdDefinitivo:
    @pytest.mark.parametrize('valor', [1, 1356, '42'])
    def test_ids_guardados(self, valor):
        assert conciliacion.id_definitivo(valor)

    @pytest.mark.parametrize('valor', [0, '0', -5, None, '', 'abc'])
    def test_ids_provisionales_o_invalidos(self, valor):
        """El forward de Traccar envía id 0: la posición aún no se guardó."""
        assert not conciliacion.id_definitivo(valor)


class TestParserIdDefinitivo:
    def test_api_rechaza_id_cero(self):
        with pytest.raises(ValueError, match='no definitivo'):
            traccar_parser.parse_posicion(dict(RAW, id=0))

    def test_forward_acepta_id_cero_sin_inventar_id(self):
        p = traccar_parser.parse_payload_forward({'position': dict(RAW, id=0)})
        assert p['traccar_position_id'] == 0
        assert not conciliacion.id_definitivo(p['traccar_position_id'])

    def test_forward_sin_id(self):
        raw = {k: v for k, v in RAW.items() if k != 'id'}
        assert traccar_parser.parse_payload_forward(raw)['traccar_position_id'] == 0

    def test_forward_conserva_hora_gps_original(self):
        p = traccar_parser.parse_payload_forward(RAW)
        assert p['fecha_gps'] == datetime(2026, 11, 25, 19, 0, 54)


class TestVentanas:
    def test_tramos_contiguos_que_cubren_todo(self):
        tramos = conciliacion.ventanas(T0, T0 + timedelta(days=3), 24)
        assert len(tramos) == 3
        assert tramos[0][0] == T0 and tramos[-1][1] == T0 + timedelta(days=3)
        assert all(a[1] == b[0] for a, b in zip(tramos, tramos[1:]))

    def test_ultimo_tramo_parcial(self):
        tramos = conciliacion.ventanas(T0, T0 + timedelta(hours=30), 24)
        assert tramos == [(T0, T0 + timedelta(hours=24)), (T0 + timedelta(hours=24), T0 + timedelta(hours=30))]

    @pytest.mark.parametrize('horas, hasta', [(0, T0 + timedelta(hours=1)), (24, T0), (24, T0 - timedelta(hours=1))])
    def test_parametros_invalidos(self, horas, hasta):
        with pytest.raises(ValueError):
            conciliacion.ventanas(T0, hasta, horas)


class TestCompletitud:
    def test_caso_real_dispositivo_1(self):
        """Valores medidos el 28/11/2026: 506 en Traccar, 71 en Odoo -> 14,03 %."""
        c = conciliacion.completitud(range(1, 507), range(1, 72))
        assert (c['total'], c['presentes'], len(c['faltantes']), c['valor']) == (506, 71, 435, 14.03)

    def test_completa(self):
        assert conciliacion.completitud([3, 1, 2], [1, 2, 3, 99])['valor'] == 100.0

    def test_sin_posiciones_en_traccar(self):
        assert conciliacion.completitud([], [1])['valor'] is None

    def test_ignora_ids_provisionales(self):
        c = conciliacion.completitud([0, 5, 6], [0, 5])
        assert (c['total'], c['presentes'], c['faltantes']) == (2, 1, [6])


class TestFueraDeOrden:
    def test_posicion_atrasada(self):
        assert conciliacion.fuera_de_orden([T0 - timedelta(days=2)], T0)

    def test_en_orden(self):
        assert not conciliacion.fuera_de_orden([T0 + timedelta(seconds=30)], T0)

    def test_sin_previa_o_sin_nuevas(self):
        assert not conciliacion.fuera_de_orden([T0], None)
        assert not conciliacion.fuera_de_orden([], T0)
