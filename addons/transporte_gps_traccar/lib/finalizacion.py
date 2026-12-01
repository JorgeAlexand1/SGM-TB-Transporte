# -*- coding: utf-8 -*-
"""Finalización automática de un recorrido al llegar a la última parada (funciones puras, sin Odoo).

Una llegada al destino solo cierra el recorrido si hay **progreso coherente**: así no se finaliza cuando el bus
pasa cerca de la última parada al inicio (rutas circulares o destino próximo al origen) ni antes de completar el
desplazamiento esperado. Las paradas intermedias NO se exigen: las omitidas se conservan para la evaluación.
"""
try:  # ejecución dentro de Odoo (paquete) o aislada con pytest
    from . import geo_utils
except ImportError:  # pragma: no cover
    import geo_utils


def referencia_alejamiento_m(paradas, radio_m):
    """Distancia (m) que el bus debe poder alejarse del destino en un recorrido completo.

    Ruta lineal: distancia en línea recta de la primera a la última parada. Ruta circular (la primera parada está
    a menos de dos radios del destino): distancia de la parada más lejana al destino. Las paradas intermedias solo
    definen la referencia en rutas circulares; NO se exige pasar por ellas.
    :param paradas: [(lat, lon), ...] en orden de secuencia; la última es el destino
    """
    if len(paradas) < 2:
        return 0.0
    destino = paradas[-1]
    lineal = geo_utils.haversine_m(paradas[0][0], paradas[0][1], destino[0], destino[1])
    if lineal > 2 * radio_m:
        return lineal
    return max(geo_utils.haversine_m(p[0], p[1], destino[0], destino[1]) for p in paradas)


def llegada_en(destino, radio_m, actual, previa=None, modo='segmento', max_s=360):
    """Hora de llegada al destino entre la muestra previa y la actual, o None si no hay paso por la geocerca.

    :param destino: (lat, lon) de la última parada
    :param actual: (fecha, lat, lon) de la muestra GPS candidata
    :param previa: (fecha, lat, lon) de la muestra anterior del recorrido, o None
    :return: (hora, distancia_m). Con modo 'segmento' la hora se interpola en el tramo; nunca se interpola a
             través de un hueco mayor que `max_s` segundos (pérdida de señal), igual que las geocercas de paradas.
    """
    usar_previa = previa is not None and (actual[0] - previa[0]).total_seconds() <= max_s
    detectada, dist, t = geo_utils.paso_por_radio(
        destino[0], destino[1], radio_m, (previa[1], previa[2]) if usar_previa else None,
        (actual[1], actual[2]), modo)
    if not detectada:
        return None
    hora = actual[0] if t >= 1.0 else previa[0] + (actual[0] - previa[0]) * t
    return hora, dist


def progreso_suficiente(salida_real, hora_llegada, minutos_estimados, puntos, referencia_m, destino, radio_m, pct):
    """Comprueba que la llegada al destino es coherente con el recorrido. Devuelve (ok, motivos_de_rechazo).

    :param puntos: posiciones válidas del recorrido ANTES de la llegada, ordenadas [(lat, lon), ...]
    :param referencia_m: `referencia_alejamiento_m` de la ruta
    :param pct: porcentaje mínimo (0–100) del tiempo estimado y de la referencia que debe haberse cumplido
    Reglas:
      1. Tiempo: desde la salida real ha pasado al menos `pct` % del tiempo estimado hasta la última parada.
      2. Alejamiento: alguna posición previa estuvo fuera de la geocerca del destino y a una distancia del destino
         de al menos `pct` % de la referencia (el bus hizo el trayecto, no solo pasó cerca del destino al salir).
    Un tiempo estimado 0 no bloquea; con referencia 0 basta con haber salido de la geocerca del destino.
    """
    motivos = []
    factor = max(0.0, min(float(pct), 100.0)) / 100.0
    transcurrido = (hora_llegada - salida_real).total_seconds() / 60.0
    if transcurrido < 0:
        motivos.append('llegada anterior a la salida real')
    elif minutos_estimados and transcurrido < factor * minutos_estimados:
        motivos.append('tiempo insuficiente (%.1f de %.1f min)' % (transcurrido, factor * minutos_estimados))
    alejamiento = max((geo_utils.haversine_m(p[0], p[1], destino[0], destino[1]) for p in puntos), default=0.0)
    minimo = max(factor * (referencia_m or 0.0), radio_m)
    if alejamiento <= minimo:
        motivos.append('el bus no se alejó lo suficiente del destino (%.0f de %.0f m)' % (alejamiento, minimo))
    return not motivos, motivos
