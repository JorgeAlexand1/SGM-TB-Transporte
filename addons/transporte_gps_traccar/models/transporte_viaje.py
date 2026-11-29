# -*- coding: utf-8 -*-
import logging
from datetime import timedelta

from odoo import _, api, fields, models

from ..lib import finalizacion, geo_utils

_logger = logging.getLogger(__name__)


class TransporteViaje(models.Model):
    _inherit = 'transporte.viaje'

    posicion_ids = fields.One2many('transporte.gps.posicion', 'viaje_id', string='Posiciones GPS')
    cantidad_posiciones = fields.Integer(compute='_compute_telemetria', store=True, string='Nº de posiciones')
    distancia_recorrida_km = fields.Float(
        compute='_compute_telemetria', store=True, string='Distancia recorrida (km)', digits=(10, 3),
        help='Suma de tramos Haversine entre posiciones válidas ordenadas por fecha GPS.')
    velocidad_maxima_kmh = fields.Float(compute='_compute_telemetria', store=True, string='Velocidad máxima (km/h)')
    velocidad_media_kmh = fields.Float(compute='_compute_telemetria', store=True, string='Velocidad media (km/h)')

    @api.depends('posicion_ids', 'posicion_ids.latitud', 'posicion_ids.longitud',
                 'posicion_ids.valida', 'posicion_ids.velocidad_kmh', 'posicion_ids.fecha_gps')
    def _compute_telemetria(self):
        for rec in self:
            validas = rec.posicion_ids.filtered('valida').sorted(lambda p: (p.fecha_gps, p.id))
            rec.cantidad_posiciones = len(rec.posicion_ids)
            rec.distancia_recorrida_km = geo_utils.distancia_total_km(
                [(p.latitud, p.longitud) for p in validas])
            velocidades = validas.mapped('velocidad_kmh')
            rec.velocidad_maxima_kmh = max(velocidades) if velocidades else 0.0
            rec.velocidad_media_kmh = round(sum(velocidades) / len(velocidades), 2) if velocidades else 0.0

    @api.model
    def _parametros_geocerca(self):
        """Modo de detección ('segmento' por defecto, 'punto' = comportamiento original) y tramo máximo (s)."""
        param = self.env['ir.config_parameter'].sudo()
        modo = param.get_param('transporte_gps.geocerca_modo', 'segmento')
        try:
            max_s = int(param.get_param('transporte_gps.geocerca_segmento_max_s', 360))
        except (TypeError, ValueError):
            max_s = 360
        return (modo if modo in ('punto', 'segmento') else 'segmento'), max_s

    def _procesar_geocercas(self, posiciones):
        """Marca como atendidas las paradas pendientes por las que pasó el bus.

        - Modo 'punto': una muestra GPS debe caer dentro del radio de la parada.
        - Modo 'segmento' (mejora PDCA): además se evalúa el tramo entre la muestra anterior y la
          actual; si el tramo cruza el radio se interpola la hora de paso. Evita falsas "paradas
          omitidas" cuando Traccar Client reporta con intervalos largos. No se interpola a través
          de huecos mayores que `geocerca_segmento_max_s` (pérdida de señal).

        La hora de llegada es la del GPS (no la del procesamiento) para que el retraso sea fiel.
        """
        self.ensure_one()
        if not posiciones:
            return
        modo, max_s = self._parametros_geocerca()
        previa = self.env['transporte.gps.posicion'].sudo().search([
            ('viaje_id', '=', self.id), ('valida', '=', True),
            ('fecha_gps', '<', posiciones[0].fecha_gps)], order='fecha_gps desc, id desc', limit=1)
        for pos in posiciones:
            usar_previa = bool(previa) and (pos.fecha_gps - previa.fecha_gps).total_seconds() <= max_s
            for linea in self.parada_line_ids.filtered(lambda l: l.estado_parada == 'pendiente'):
                parada = linea.parada_id
                detectada, dist, t = geo_utils.paso_por_radio(
                    parada.latitude, parada.longitude, parada.radio_deteccion,
                    (previa.latitud, previa.longitud) if usar_previa else None,
                    (pos.latitud, pos.longitud), modo)
                if not detectada:
                    continue
                if t < 1.0:
                    hora = previa.fecha_gps + (pos.fecha_gps - previa.fecha_gps) * t
                    obs = _("Detectada por GPS (tramo interpolado) a %.1f m del punto (radio %.0f m).")
                else:
                    hora = pos.fecha_gps
                    obs = _("Detectada por GPS a %.1f m del punto (radio %.0f m).")
                linea.write({
                    'estado_parada': 'atendida',
                    'hora_llegada_real': hora.replace(microsecond=0),
                    'metodo_registro': 'gps',
                    'observaciones': obs % (dist, parada.radio_deteccion),
                })
            previa = pos

    # ------------------------------------------------------------------ finalización automática por GPS
    @api.model
    def _parametros_finalizacion(self):
        """(activa, progreso mínimo %, antigüedad máxima en min). Activa por defecto; se desactiva en Ajustes."""
        param = self.env['ir.config_parameter'].sudo()
        activa = (param.get_param('transporte_gps.finalizacion_automatica', 'True') or '').lower() in ('true', '1')
        try:
            pct = min(max(float(param.get_param('transporte_gps.finalizacion_progreso_pct', 50)), 0.0), 100.0)
        except (TypeError, ValueError):
            pct = 50.0
        try:
            antiguedad = max(int(param.get_param('transporte_gps.finalizacion_antiguedad_min', 30)), 1)
        except (TypeError, ValueError):
            antiguedad = 30
        return activa, pct, antiguedad

    def _intentar_finalizacion_automatica(self, nuevas, fecha_previa=None):
        """Finaliza el recorrido si una posición NUEVA confirma la llegada a la última parada.

        Condiciones (todas): finalización activa; recorrido en curso con salida real; bus con dispositivo Traccar;
        posición válida, real (no simulada), con id definitivo de Traccar, posterior a la salida, más reciente que
        todas las ya asociadas (no fuera de orden) y no más antigua que el límite configurado; paso por la
        geocerca de la última parada (punto o tramo, como las demás paradas) y progreso coherente
        (`lib/finalizacion.progreso_suficiente`). La llegada real es la hora GPS. Idempotente: un recorrido que
        ya no está en curso no se toca. Devuelve True si finalizó.
        """
        self.ensure_one()
        activa, pct, antiguedad = self._parametros_finalizacion()
        if (not activa or self.state != 'in_progress' or not self.hora_salida_real
                or not self.vehicle_id.traccar_device_id or not self.parada_line_ids):
            return False
        limite = fields.Datetime.now() - timedelta(minutes=antiguedad)
        candidatas = nuevas.filtered(
            lambda p: p.viaje_id == self and p.valida and not p.simulado and p.traccar_position_id > 0
            and p.fecha_gps >= self.hora_salida_real and p.fecha_gps >= limite
            and (not fecha_previa or p.fecha_gps > fecha_previa)
        ).sorted(lambda p: (p.fecha_gps, p.id))
        if not candidatas:
            return False

        final = self.parada_line_ids.sorted('secuencia')[-1]
        destino = (final.parada_id.latitude, final.parada_id.longitude)
        radio = final.parada_id.radio_deteccion
        modo, max_s = self._parametros_geocerca()
        minutos = final.tiempo_desde_origen_min or self.ruta_id.tiempo_estimado_min
        referencia = finalizacion.referencia_alejamiento_m(
            [(l.parada_id.latitude, l.parada_id.longitude) for l in self.parada_line_ids.sorted('secuencia')], radio)
        recorrido = self.env['transporte.gps.posicion'].sudo().search(
            [('viaje_id', '=', self.id), ('valida', '=', True), ('simulado', '=', False),
             ('fecha_gps', '<=', candidatas[-1].fecha_gps)]).sorted(lambda p: (p.fecha_gps, p.id))
        for pos in candidatas:
            hasta = recorrido.filtered(lambda p, c=pos: (p.fecha_gps, p.id) <= (c.fecha_gps, c.id))
            previa = hasta[-2] if len(hasta) > 1 else None
            llegada = finalizacion.llegada_en(
                destino, radio, (pos.fecha_gps, pos.latitud, pos.longitud),
                (previa.fecha_gps, previa.latitud, previa.longitud) if previa else None, modo, max_s)
            if not llegada:
                continue
            hora = max(llegada[0].replace(microsecond=0), self.hora_salida_real)
            ok, motivos = finalizacion.progreso_suficiente(
                self.hora_salida_real, hora, minutos, [(p.latitud, p.longitud) for p in hasta[:-1]],
                referencia, destino, radio, pct)
            if not ok:
                _logger.info("Recorrido %s: llegada a %s descartada para finalizar (%s)",
                             self.name, final.parada_id.name, '; '.join(motivos))
                continue
            self._completar_recorrido(hora, 'gps')
            self.message_post(body=_(
                "Recorrido finalizado automáticamente: el GPS del bus llegó a la última parada (%(parada)s) a las "
                "%(hora)s (hora GPS, posición Traccar %(pid)s, %(dist).0f m del punto).") % {
                    'parada': final.parada_id.name, 'hora': fields.Datetime.to_string(hora),
                    'pid': pos.traccar_position_id, 'dist': llegada[1]})
            return True
        return False

    def action_ver_mapa_gps(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.client', 'tag': 'transporte_gps_map',
            'name': _('Mapa GPS - %s') % self.name,
            'context': {'viaje_id': self.id},
        }

    def action_ver_posiciones(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window', 'name': _('Posiciones GPS'),
            'res_model': 'transporte.gps.posicion', 'view_mode': 'tree,form',
            'domain': [('viaje_id', '=', self.id)],
        }
