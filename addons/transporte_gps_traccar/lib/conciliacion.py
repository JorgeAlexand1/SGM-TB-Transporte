# -*- coding: utf-8 -*-
"""Lógica pura de la conciliación Traccar → Odoo (D-11). Sin dependencias de Odoo: se prueba con pytest.

La API de Traccar (`GET /api/positions?deviceId&from&to`) filtra por hora GPS (fixTime). Una posición que el
teléfono guardó sin conexión y envió horas o días después tiene una hora GPS antigua: la sincronización de cada
minuto, que pide desde la última posición conocida, no la ve nunca. La conciliación recorre una ventana amplia en
tramos y compara por el identificador DEFINITIVO de Traccar (el `id` > 0 que asigna al guardar).
"""
from datetime import timedelta


def id_definitivo(valor):
    """True si `valor` es un id de posición asignado por Traccar al guardarla (entero > 0).

    El reenvío de posiciones de Traccar (forward.type=json) ocurre ANTES de guardar: llega con id 0
    (confirmado por el desarrollador de Traccar). Ese id no sirve para deduplicar.
    """
    try:
        return int(valor) > 0
    except (TypeError, ValueError):
        return False


def ventanas(desde, hasta, horas=24):
    """Divide [desde, hasta) en tramos consecutivos de `horas` (el último puede ser más corto).

    Tramos acotados = respuestas de la API acotadas. Lanza ValueError si el intervalo o el tamaño no son válidos.
    """
    if horas <= 0:
        raise ValueError("El tamaño de la ventana debe ser positivo")
    if hasta <= desde:
        raise ValueError("La ventana de conciliación está vacía o invertida")
    paso = timedelta(hours=horas)
    tramos, inicio = [], desde
    while inicio < hasta:
        fin = min(inicio + paso, hasta)
        tramos.append((inicio, fin))
        inicio = fin
    return tramos


def completitud(ids_traccar, ids_odoo):
    """Completitud de la sincronización: posiciones de Traccar presentes en Odoo / posiciones en Traccar × 100.

    :return: dict con total, presentes, faltantes (ids ordenados) y valor (None si Traccar no tiene posiciones
             en el periodo). Los ids no definitivos (≤ 0) se ignoran en ambos lados.
    """
    remotas = {int(i) for i in ids_traccar if id_definitivo(i)}
    locales = {int(i) for i in ids_odoo if id_definitivo(i)}
    presentes = remotas & locales
    total = len(remotas)
    return {
        'total': total,
        'presentes': len(presentes),
        'faltantes': sorted(remotas - locales),
        'valor': round(len(presentes) * 100.0 / total, 2) if total else None,
    }


def fuera_de_orden(fechas_nuevas, fecha_mas_reciente_previa):
    """True si alguna posición nueva es anterior a la más reciente ya guardada (llegó tarde)."""
    if not fechas_nuevas or fecha_mas_reciente_previa is None:
        return False
    return min(fechas_nuevas) < fecha_mas_reciente_previa
