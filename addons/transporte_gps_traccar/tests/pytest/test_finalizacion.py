# -*- coding: utf-8 -*-
"""Finalización automática por GPS: detección de la llegada a la última parada y progreso coherente."""
from datetime import datetime, timedelta

import pytest

import finalizacion
import geo_utils

T0 = datetime(2026, 11, 30, 12, 0, 0)
ORIGEN = (-1.240000, -78.620000)
MEDIO = (-1.242500, -78.622500)
DESTINO = (-1.245000, -78.625000)   # ~780 m del origen
RADIO = 50


class TestReferenciaAlejamiento:
    def test_ruta_lineal_usa_origen_destino(self):
        ref = finalizacion.referencia_alejamiento_m([ORIGEN, MEDIO, DESTINO], RADIO)
        assert ref == pytest.approx(geo_utils.haversine_m(*ORIGEN, *DESTINO))

    def test_parada_intermedia_alejada_no_cambia_la_referencia_lineal(self):
        """Omitir un desvío intermedio no debe impedir finalizar: la referencia es origen → destino."""
        desvio = (ORIGEN[0] - 0.01, ORIGEN[1] + 0.01)
        assert finalizacion.referencia_alejamiento_m([ORIGEN, desvio, DESTINO], RADIO) ==             pytest.approx(geo_utils.haversine_m(*ORIGEN, *DESTINO))

    def test_ruta_circular_usa_la_parada_mas_lejana(self):
        ref = finalizacion.referencia_alejamiento_m([DESTINO, MEDIO, ORIGEN, DESTINO], RADIO)
        assert ref == pytest.approx(geo_utils.haversine_m(*ORIGEN, *DESTINO))

    @pytest.mark.parametrize('paradas', [[], [ORIGEN]])
    def test_sin_tramos_es_cero(self, paradas):
        assert finalizacion.referencia_alejamiento_m(paradas, RADIO) == 0


class TestLlegadaEn:
    def test_por_punto_usa_la_hora_gps_de_la_muestra(self):
        hora, dist = finalizacion.llegada_en(DESTINO, RADIO, (T0, *DESTINO), None, 'punto')
        assert hora == T0 and dist < 1

    def test_fuera_del_radio_no_es_llegada(self):
        assert finalizacion.llegada_en(DESTINO, RADIO, (T0, *MEDIO), None, 'segmento') is None

    def test_por_segmento_interpola_la_hora_de_paso(self):
        """El bus cruzó el destino entre dos reportes: la hora se interpola en el tramo (no la del reporte)."""
        antes = (T0, DESTINO[0] + 0.002, DESTINO[1] + 0.002)
        despues = (T0 + timedelta(seconds=120), DESTINO[0] - 0.002, DESTINO[1] - 0.002)
        hora, dist = finalizacion.llegada_en(DESTINO, RADIO, despues, antes, 'segmento', 360)
        assert T0 < hora < despues[0]
        assert hora == pytest.approx(T0 + timedelta(seconds=60), abs=timedelta(seconds=2))
        assert dist <= RADIO

    def test_por_punto_no_interpola(self):
        antes = (T0, DESTINO[0] + 0.002, DESTINO[1] + 0.002)
        despues = (T0 + timedelta(seconds=120), DESTINO[0] - 0.002, DESTINO[1] - 0.002)
        assert finalizacion.llegada_en(DESTINO, RADIO, despues, antes, 'punto', 360) is None

    def test_no_interpola_a_traves_de_un_hueco_de_senal(self):
        antes = (T0, DESTINO[0] + 0.002, DESTINO[1] + 0.002)
        despues = (T0 + timedelta(seconds=900), DESTINO[0] - 0.002, DESTINO[1] - 0.002)
        assert finalizacion.llegada_en(DESTINO, RADIO, despues, antes, 'segmento', 360) is None


class TestProgreso:
    def _ok(self, minutos_transcurridos=12, puntos=None, minutos_estimados=20, pct=50, referencia=None):
        puntos = puntos if puntos is not None else [ORIGEN, MEDIO]
        referencia = finalizacion.referencia_alejamiento_m([ORIGEN, DESTINO], RADIO) if referencia is None else referencia
        return finalizacion.progreso_suficiente(T0, T0 + timedelta(minutes=minutos_transcurridos), minutos_estimados,
                                                puntos, referencia, DESTINO, RADIO, pct)

    def test_recorrido_normal(self):
        assert self._ok() == (True, [])

    def test_tiempo_insuficiente(self):
        ok, motivos = self._ok(minutos_transcurridos=3)
        assert not ok and 'tiempo insuficiente' in motivos[0]

    def test_bus_que_no_se_alejo_del_destino(self):
        """Ruta circular / destino junto al origen: al inicio ya está «en» la última parada."""
        ok, motivos = self._ok(puntos=[DESTINO, DESTINO])
        assert not ok and any('no se alejó' in m for m in motivos)

    def test_alejamiento_insuficiente(self):
        cerca = (DESTINO[0] + 0.0006, DESTINO[1])  # ~67 m: fuera del radio pero sin hacer el trayecto
        ok, motivos = self._ok(puntos=[cerca])
        assert not ok and any('no se alejó' in m for m in motivos)

    def test_sin_posiciones_previas_no_finaliza(self):
        assert not self._ok(puntos=[])[0]

    def test_referencia_cero_basta_salir_de_la_geocerca(self):
        assert self._ok(puntos=[(DESTINO[0] + 0.001, DESTINO[1])], referencia=0)[0]

    def test_llegada_anterior_a_la_salida(self):
        ok, motivos = self._ok(minutos_transcurridos=-1)
        assert not ok and 'anterior a la salida' in motivos[0]

    def test_sin_tiempo_estimado_no_bloquea_por_tiempo(self):
        assert self._ok(minutos_transcurridos=1, minutos_estimados=0)[0]

    @pytest.mark.parametrize('pct, esperado', [(0, True), (100, False), (250, False), (-5, True)])
    def test_porcentaje_acotado(self, pct, esperado):
        assert self._ok(minutos_transcurridos=12, minutos_estimados=20, pct=pct)[0] is esperado
