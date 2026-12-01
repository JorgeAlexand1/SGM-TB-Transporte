# -*- coding: utf-8 -*-
"""Datos de la pantalla de Inicio: dónde están los buses, próximas salidas y accesos según el perfil.

Los indicadores académicos (cumplimiento, puntualidad, métricas del software) viven en el dashboard de calidad;
Inicio solo responde «¿dónde están los buses y cuándo salen?».
"""
from datetime import timedelta

from odoo import api, fields, models

HORAS_PROXIMAS_SALIDAS = 24
MAX_PROXIMAS_SALIDAS = 6

# (clave, menú que controla la visibilidad, acción, título, descripción, icono FontAwesome, tono, sección)
# La visibilidad sale de los menús, que a su vez dependen de los grupos: la consulta solo ve «consulta».
ACCESOS = [
    ('en_vivo', 'transporte_ui.menu_en_vivo', 'transporte_ui.action_en_vivo',
     'Buses en vivo', 'Mapa con la ubicación de cada bus', 'fa-location-arrow', 'verde', 'consulta'),
    ('rutas', 'transporte_core.menu_transporte_ruta', 'transporte_core.action_transporte_ruta',
     'Rutas', 'Origen, destino y paradas en orden', 'fa-code-fork', 'violeta', 'consulta'),
    ('horarios', 'transporte_core.menu_transporte_horarios', 'transporte_core.action_transporte_horarios',
     'Horarios', 'Recorridos programados con su bus', 'fa-clock-o', 'azul', 'consulta'),
    ('viajes', 'transporte_core.menu_transporte_viaje', 'transporte_core.action_transporte_viaje',
     'Recorridos', 'Programar, iniciar y finalizar', 'fa-road', 'ambar', 'admin'),
    ('buses', 'transporte_core.menu_transporte_bus', 'transporte_core.action_transporte_bus',
     'Buses', 'Registro y dispositivo GPS', 'fa-bus', 'verde', 'admin'),
    ('incidencias', 'transporte_calidad.menu_calidad_incidencias', 'transporte_calidad.action_incidencia',
     'Incidencias', 'Retrasos, desvíos, paradas omitidas, señal', 'fa-exclamation-triangle', 'rojo', 'admin'),
    ('dashboard', 'transporte_calidad.menu_calidad_dashboard', 'transporte_calidad.action_dashboard_calidad',
     'Dashboard de calidad', 'Indicadores y comparaciones', 'fa-tachometer', 'turquesa', 'admin'),
]


class TransporteInicio(models.AbstractModel):
    _name = 'transporte.inicio'
    _description = 'Pantalla de inicio de SGM-TB'

    @api.model
    def _saludo(self):
        hora = fields.Datetime.context_timestamp(self, fields.Datetime.now()).hour
        if hora < 12:
            return 'Buenos días'
        return 'Buenas tardes' if hora < 19 else 'Buenas noches'

    @api.model
    def _menu_visible(self, menu, visibles):
        """_visible_menu_ids() marca visible un menú con acción aunque su carpeta esté restringida por grupo;
        el menú real lo oculta, así que se exige que toda la cadena de padres sea visible."""
        while menu:
            if menu.id not in visibles:
                return False
            menu = menu.parent_id
        return True

    @api.model
    def _accesos(self):
        visibles = self.env['ir.ui.menu']._visible_menu_ids()
        filas = []
        for clave, menu_xmlid, accion, titulo, descripcion, icono, tono, seccion in ACCESOS:
            menu = self.env.ref(menu_xmlid, raise_if_not_found=False)
            if menu and self._menu_visible(menu, visibles):
                filas.append({'clave': clave, 'accion': accion, 'menu_id': menu.id, 'titulo': titulo,
                              'descripcion': descripcion, 'icono': icono, 'tono': tono, 'seccion': seccion})
        return filas

    @api.model
    def _proximas_salidas(self):
        ahora = fields.Datetime.now()
        viajes = self.env['transporte.viaje'].search([
            ('state', '=', 'scheduled'),
            ('hora_salida_planificada', '>=', ahora - timedelta(minutes=30)),
            ('hora_salida_planificada', '<=', ahora + timedelta(hours=HORAS_PROXIMAS_SALIDAS)),
        ], order='hora_salida_planificada', limit=MAX_PROXIMAS_SALIDAS)
        return [{
            'viaje_id': v.id, 'hora': fields.Datetime.to_string(v.hora_salida_planificada),
            'llegada': fields.Datetime.to_string(v.hora_llegada_planificada),
            'ruta': v.ruta_id.name, 'codigo': v.ruta_id.codigo,
            'bus': v.vehicle_id.license_plate or v.vehicle_id.name,
        } for v in viajes]

    @api.model
    def get_inicio_data(self):
        flota = self.env['transporte.en.vivo'].get_flota()
        buses = flota['buses']
        return {
            'usuario': self.env.user.name,
            'saludo': self._saludo(),
            'hoy': fields.Date.to_string(fields.Date.context_today(self)),
            'ahora': flota['ahora'],
            'minutos_sin_senal': flota['minutos_sin_senal'],
            'es_gestor': self.env.user.has_group('transporte_core.group_transporte_manager'),
            'resumen': {
                'buses': len(buses),
                'en_recorrido': len([b for b in buses if b['recorrido']]),
                'reciente': len([b for b in buses if b['gps'] == 'reciente']),
                'ultima': len([b for b in buses if b['gps'] == 'ultima']),
                'sin_gps': len([b for b in buses if b['gps'] == 'sin_gps']),
            },
            'buses': buses,
            'proximas': self._proximas_salidas(),
            'accesos': self._accesos(),
        }
