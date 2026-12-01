# -*- coding: utf-8 -*-
from odoo import models, fields, api
from odoo.exceptions import ValidationError


class FleetVehicle(models.Model):
    _inherit = 'fleet.vehicle'

    # Fleet exige un modelo (marca/modelo) en todo vehículo. Para registrar un bus con un formulario corto,
    # desde el menú de buses se propone un modelo genérico declarado como «no especificado» (no inventa datos).
    model_id = fields.Many2one(default=lambda self: self._default_modelo_bus())

    es_bus_pasajeros = fields.Boolean(
        string='Es Bus de Transporte',
        default=False,
        help='Indica si este vehículo de la flota está destinado al servicio de transporte de pasajeros. '
             'Un vehículo creado desde Flota no se clasifica como bus; desde Operaciones ▸ Buses se marca '
             'automáticamente (contexto default_es_bus_pasajeros de la acción).'
    )
    capacidad_sentados = fields.Integer(
        string='Pasajeros Sentados',
        default=0,
        help='Número de asientos disponibles para pasajeros sentados (opcional).'
    )
    capacidad_pie = fields.Integer(
        string='Pasajeros de Pie',
        default=0,
        help='Capacidad de aforo reglamentario para pasajeros de pie.'
    )
    capacidad_total = fields.Integer(
        string='Capacidad Total de Pasajeros',
        compute='_compute_capacidad_total',
        store=True,
        help='Aforo máximo del bus (suma de pasajeros sentados y de pie).'
    )
    tipo_bus = fields.Selection(
        selection=[
            ('microbus', 'Microbús (< 30 pasajeros)'),
            ('padron', 'Padrón Estándar (30 - 60 pasajeros)'),
            ('articulado', 'Articulado (60 - 120 pasajeros)'),
            ('biarticulado', 'Biarticulado (> 120 pasajeros)'),
        ],
        string='Tipo de Bus',
        default='padron',
        help='Clasificación técnica de la unidad según su capacidad y configuración de chasis.'
    )
    estado_operativo = fields.Selection(
        selection=[
            ('disponible', 'Disponible / Operativo'),
            ('en_servicio', 'En Servicio / En Ruta'),
            ('mantenimiento', 'En Mantenimiento / Taller'),
            ('fuera_servicio', 'Fuera de Servicio'),
        ],
        string='Estado Operativo de Transporte',
        default='disponible',
        required=True,
        tracking=True,
        help='Disponibilidad inmediata del bus para asignación de viajes y despachos.'
    )

    @api.model
    def _default_modelo_bus(self):
        if self.env.context.get('default_es_bus_pasajeros'):
            return self.env.ref('transporte_core.modelo_bus_no_especificado', raise_if_not_found=False)
        return False

    @api.depends('capacidad_sentados', 'capacidad_pie')
    def _compute_capacidad_total(self):
        for record in self:
            record.capacidad_total = record.capacidad_sentados + record.capacidad_pie

    @api.constrains('capacidad_sentados', 'capacidad_pie')
    def _check_capacidades(self):
        """La capacidad es un dato opcional: no interviene en las métricas de cumplimiento de rutas.
        Solo se impide registrar valores negativos."""
        for record in self:
            if record.capacidad_sentados < 0:
                raise ValidationError(
                    f"La capacidad de pasajeros sentados ({record.capacidad_sentados}) no puede ser negativa."
                )
            if record.capacidad_pie < 0:
                raise ValidationError(
                    f"La capacidad de pasajeros de pie ({record.capacidad_pie}) no puede ser negativa."
                )
