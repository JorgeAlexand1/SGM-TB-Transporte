# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    traccar_url = fields.Char(
        string='URL de Traccar', config_parameter='transporte_gps.traccar_url',
        help='URL base de la API de Traccar, p. ej. https://traccar.midominio.com')
    traccar_token = fields.Char(
        string='Token de API', config_parameter='transporte_gps.traccar_token',
        help='Token Bearer de Traccar (Cuenta > Token). Tiene prioridad sobre usuario/contraseña.')
    traccar_user = fields.Char(string='Usuario Traccar', config_parameter='transporte_gps.traccar_user')
    traccar_password = fields.Char(string='Contraseña Traccar', config_parameter='transporte_gps.traccar_password')
    gps_minutos_sin_senal = fields.Integer(
        string='Minutos para marcar sin señal', config_parameter='transporte_gps.minutos_sin_senal', default=5)
    gps_dias_conciliacion = fields.Integer(
        string='Días de conciliación con Traccar', config_parameter='transporte_gps.dias_conciliacion', default=7,
        help='Cada hora se recuperan las posiciones que Traccar recibió con retraso (buffer del teléfono) dentro '
             'de esta ventana. Ver D-11 en docs/MEJORA_CONTINUA.md.')
    gps_webhook_secret = fields.Char(
        string='Secreto del webhook', config_parameter='transporte_gps.webhook_secret',
        help='Token Bearer que debe enviar Traccar al endpoint /api/v1/traccar/webhook.')
    gps_geocerca_modo = fields.Selection(
        [('segmento', 'Tramo entre muestras (recomendado)'), ('punto', 'Solo muestra dentro del radio')],
        string='Detección de paradas', config_parameter='transporte_gps.geocerca_modo', default='segmento',
        help="'Tramo' también detecta la parada si el bus pasó por ella entre dos reportes GPS "
             "(intervalos largos de Traccar Client).")
    gps_geocerca_segmento_max_s = fields.Integer(
        string='Tramo máximo interpolable (s)', config_parameter='transporte_gps.geocerca_segmento_max_s',
        default=360, help='No se interpola a través de huecos mayores (pérdida de señal).')
    # Se guarda como texto 'True'/'False' (no con config_parameter booleano, que BORRA el parámetro al desactivar y
    # haría volver al valor por defecto «activa»).
    gps_finalizacion_automatica = fields.Boolean(
        string='Finalizar recorridos al llegar a la última parada',
        help='El recorrido en curso se cierra solo cuando el GPS del bus llega a la última parada con un progreso '
             'coherente. La llegada real es la hora GPS. El administrador puede seguir finalizando a mano.')
    gps_finalizacion_progreso_pct = fields.Integer(
        string='Progreso mínimo para finalizar (%)', config_parameter='transporte_gps.finalizacion_progreso_pct',
        default=50, help='Porcentaje del tiempo estimado y de la distancia entre paradas que debe haberse cumplido; '
                         'evita cerrar si el bus pasa cerca del destino al inicio.')
    gps_finalizacion_antiguedad_min = fields.Integer(
        string='Antigüedad máxima de la posición (min)', config_parameter='transporte_gps.finalizacion_antiguedad_min',
        default=30, help='Una posición GPS más antigua (p. ej. recuperada tarde) no finaliza el recorrido.')

    @api.model
    def get_values(self):
        res = super().get_values()
        valor = self.env['ir.config_parameter'].sudo().get_param('transporte_gps.finalizacion_automatica', 'True')
        res['gps_finalizacion_automatica'] = (valor or '').lower() in ('true', '1')
        return res

    def set_values(self):
        super().set_values()
        self.env['ir.config_parameter'].sudo().set_param(
            'transporte_gps.finalizacion_automatica', 'True' if self.gps_finalizacion_automatica else 'False')

    @api.constrains('gps_finalizacion_progreso_pct', 'gps_finalizacion_antiguedad_min')
    def _check_finalizacion(self):
        for rec in self:
            if not 0 <= rec.gps_finalizacion_progreso_pct <= 100 or rec.gps_finalizacion_antiguedad_min < 1:
                raise ValidationError(_('El progreso debe estar entre 0 y 100 % y la antigüedad ser de al menos 1 min.'))
