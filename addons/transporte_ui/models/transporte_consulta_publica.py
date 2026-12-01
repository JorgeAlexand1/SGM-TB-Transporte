# -*- coding: utf-8 -*-
"""Datos de la consulta pública (sin cuenta de Odoo) para estudiantes y personas interesadas.

Seguridad: el visitante anónimo NO recibe permisos sobre ningún modelo. El controlador llama a `_datos_publicos`
(método privado: no se puede invocar por RPC) con `sudo()`, y este método construye a mano un diccionario con una
LISTA BLANCA de datos operativos: rutas, paradas, horarios, próximas salidas, estado de los buses, próxima parada,
llegada estimada y antigüedad de la información GPS. Nunca devuelve coordenadas de los buses, identificadores de
dispositivos o de posiciones, ids internos de registros, conductores, logs, tokens ni credenciales.
"""
from datetime import timedelta

import pytz

from odoo import api, fields, models

from .transporte_en_vivo import COLORES_LINEA, HORAS_PROXIMAS_SALIDAS

ZONA_OPERACION = 'America/Guayaquil'  # misma zona que el simulador (transporte_calidad.wizard.simulacion)

AVISOS = {
    'reciente': False,
    'ultima': 'Información GPS desactualizada: la ubicación y la llegada estimada pueden no ser actuales.',
    'sin_gps': 'Sin información GPS: se muestra solo el horario programado.',
}


class TransporteConsultaPublica(models.AbstractModel):
    _name = 'transporte.consulta.publica'
    _description = 'Consulta pública de buses y horarios (solo lectura)'

    @api.model
    def _zona(self):
        return pytz.timezone(ZONA_OPERACION)

    @api.model
    def _hora(self, valor, ahora_local=None):
        """Hora local legible ('HH:MM', o 'dd/mm HH:MM' si no es hoy). False si no hay valor."""
        if not valor:
            return False
        local = pytz.utc.localize(valor).astimezone(self._zona())
        if ahora_local and local.date() != ahora_local.date():
            return local.strftime('%d/%m %H:%M')
        return local.strftime('%H:%M')

    @api.model
    def _bus_publico(self, bus):
        return bus.license_plate or bus.name or ''

    @api.model
    def _datos_publicos(self):
        """Diccionario de solo lectura con los datos publicables. Llamar con sudo() desde el controlador."""
        ahora = fields.Datetime.now()
        ahora_local = pytz.utc.localize(ahora).astimezone(self._zona())
        Bus = self.env['fleet.vehicle']
        Viaje = self.env['transporte.viaje']
        EnVivo = self.env['transporte.en.vivo']
        minutos = Bus._minutos_sin_senal()
        tolerancia = Viaje._tolerancias()['retraso_min']

        en_ruta = Viaje.search([('state', '=', 'in_progress')], order='hora_salida_planificada')
        programados = Viaje.search([
            ('state', '=', 'scheduled'),
            ('hora_salida_planificada', '>=', ahora - timedelta(minutes=30)),
            ('hora_salida_planificada', '<=', ahora + timedelta(hours=HORAS_PROXIMAS_SALIDAS)),
        ], order='hora_salida_planificada')

        lineas = []
        rutas = self.env['transporte.ruta'].search([], order='codigo, id').filtered('parada_ids')
        for i, ruta in enumerate(rutas):
            lineas.append({
                'codigo': ruta.codigo or '', 'nombre': ruta.name, 'color': COLORES_LINEA[i % len(COLORES_LINEA)],
                'origen': ruta.origen_parada_id.name or '', 'destino': ruta.destino_parada_id.name or '',
                'duracion_min': ruta.tiempo_estimado_min,
                'paradas': [{'orden': n, 'nombre': l.parada_id.name, 'minutos': l.tiempo_desde_origen_min}
                            for n, l in enumerate(ruta.parada_ids.sorted('secuencia'), 1)],
                'proximas_salidas': [{'hora': self._hora(v.hora_salida_planificada, ahora_local),
                                      'bus': self._bus_publico(v.vehicle_id)}
                                     for v in programados if v.ruta_id == ruta][:5],
                'buses': [self._recorrido_publico(v, ahora, ahora_local, minutos, tolerancia)
                          for v in en_ruta if v.ruta_id == ruta],
            })

        activos = {v.vehicle_id.id: v for v in en_ruta}
        flota = []
        for bus in Bus.search([('es_bus_pasajeros', '=', True)], order='license_plate, id'):
            gps = EnVivo._estado_gps(bus, ahora, minutos)
            viaje = activos.get(bus.id)
            if viaje:
                estado = 'en_recorrido'
            elif bus.estado_operativo in ('mantenimiento', 'fuera_servicio'):
                estado = 'fuera_de_servicio'
            else:
                estado = 'sin_recorrido'
            flota.append({
                'bus': self._bus_publico(bus), 'estado': estado,
                'ruta': (viaje.ruta_id.codigo or viaje.ruta_id.name) if viaje else False,
                'informacion_gps': gps, 'aviso': AVISOS[gps],
                'ultima_actualizacion': self._hora(bus.ultima_posicion_fecha, ahora_local) if gps != 'sin_gps' else False,
            })
        return {
            'actualizado': ahora_local.strftime('%d/%m/%Y %H:%M'),
            'minutos_sin_senal': minutos,
            'lineas': lineas,
            'flota': flota,
        }

    @api.model
    def _recorrido_publico(self, viaje, ahora, ahora_local, minutos, tolerancia):
        bus = viaje.vehicle_id
        gps = self.env['transporte.en.vivo']._estado_gps(bus, ahora, minutos)
        retraso = max(viaje.retraso_acumulado_min or 0.0, 0.0)
        proxima = viaje.parada_line_ids.sorted('secuencia').filtered(lambda l: l.estado_parada == 'pendiente')[:1]
        # La llegada estimada solo se publica con GPS reciente; sin él se muestra la hora programada y un aviso.
        estimada = False
        if proxima and proxima.hora_planificada and gps == 'reciente':
            estimada = self._hora(proxima.hora_planificada + timedelta(minutes=retraso), ahora_local)
        if viaje.desviado:
            estado = 'fuera_de_ruta'
        elif gps == 'sin_gps':
            estado = 'sin_informacion'
        elif retraso > tolerancia:
            estado = 'con_retraso'
        else:
            estado = 'a_tiempo'
        return {
            'bus': self._bus_publico(bus), 'estado': estado,
            'retraso_min': round(retraso) if gps != 'sin_gps' else None,
            'salida': self._hora(viaje.hora_salida_real or viaje.hora_salida_planificada, ahora_local),
            'proxima_parada': proxima.parada_id.name if proxima else False,
            'hora_programada': self._hora(proxima.hora_planificada, ahora_local) if proxima else False,
            'llegada_estimada': estimada,
            'informacion_gps': gps, 'aviso': AVISOS[gps],
            'ultima_actualizacion': self._hora(bus.ultima_posicion_fecha, ahora_local) if gps != 'sin_gps' else False,
            'demostracion': bool(viaje.simulado),
        }
