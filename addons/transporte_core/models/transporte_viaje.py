# -*- coding: utf-8 -*-
from datetime import timedelta
from odoo import models, fields, api
from odoo.exceptions import UserError, ValidationError

# Estados del bus que lo retiran de la operación. Un bus «en servicio» sí puede programarse para otro
# horario: los choques de horario los controla _check_conflictos_horarios.
ESTADOS_BUS_NO_OPERATIVO = ('mantenimiento', 'fuera_servicio')


class TransporteViaje(models.Model):
    _name = 'transporte.viaje'
    _description = 'Recorrido de bus'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'hora_salida_planificada desc, id desc'

    name = fields.Char(
        string='Código del recorrido',
        required=True,
        readonly=True,
        copy=False,
        default=lambda self: self.env['ir.sequence'].next_by_code('transporte.viaje') or '/',
        index=True
    )
    ruta_id = fields.Many2one(
        comodel_name='transporte.ruta',
        string='Ruta',
        required=True,
        ondelete='restrict',
        tracking=True,
        help='Ruta que realizará el bus.'
    )
    vehicle_id = fields.Many2one(
        comodel_name='fleet.vehicle',
        string='Bus',
        required=True,
        ondelete='restrict',
        tracking=True,
        help='Bus que realizará el recorrido.'
    )
    driver_id = fields.Many2one(
        comodel_name='hr.employee',
        string='Conductor (opcional)',
        required=False,
        ondelete='restrict',
        tracking=True,
        help='Dato opcional: el seguimiento GPS y las métricas no dependen del conductor. '
             'Si se indica, debe estar registrado como conductor con licencia vigente.'
    )
    fecha_viaje = fields.Date(
        string='Fecha del recorrido',
        default=fields.Date.context_today,
        required=True,
        tracking=True,
        help='Se toma automáticamente de la salida programada (hora local).'
    )
    hora_salida_planificada = fields.Datetime(
        string='Salida programada',
        required=True,
        tracking=True,
        help='Fecha y hora programada para la partida desde la primera parada.'
    )
    hora_llegada_planificada = fields.Datetime(
        string='Llegada estimada',
        required=True,
        tracking=True,
        help='Se calcula con el tiempo estimado de la ruta; puede ajustarse antes de programar.'
    )
    hora_salida_real = fields.Datetime(
        string='Salida real',
        readonly=True,
        tracking=True,
        help='Fecha y hora exacta en la que se inició el recorrido.'
    )
    hora_llegada_real = fields.Datetime(
        string='Llegada real',
        readonly=True,
        tracking=True,
        help='Fecha y hora exacta en la que se finalizó el recorrido.'
    )
    metodo_finalizacion = fields.Selection(
        selection=[('manual', 'Manual (administrador)'), ('gps', 'Automática (GPS en la última parada)')],
        string='Finalización',
        readonly=True,
        copy=False,
        tracking=True,
        help='Procedencia de la llegada real: hora del servidor al pulsar «Finalizar recorrido» o hora GPS de '
             'llegada a la última parada.'
    )
    state = fields.Selection(
        selection=[
            ('draft', 'Borrador'),
            ('scheduled', 'Programado'),
            ('in_progress', 'En curso'),
            ('completed', 'Completado'),
            ('cancelled', 'Cancelado'),
        ],
        string='Estado',
        default='draft',
        required=True,
        tracking=True
    )
    parada_line_ids = fields.One2many(
        comodel_name='transporte.viaje.parada',
        inverse_name='viaje_id',
        string='Paradas del recorrido',
        copy=False
    )
    notas = fields.Text(
        string='Observaciones'
    )

    total_paradas_viaje = fields.Integer(
        string='Total Paradas',
        compute='_compute_estadisticas_paradas',
        store=True
    )
    paradas_atendidas = fields.Integer(
        string='Paradas Atendidas',
        compute='_compute_estadisticas_paradas',
        store=True
    )

    @api.depends('parada_line_ids', 'parada_line_ids.estado_parada')
    def _compute_estadisticas_paradas(self):
        for record in self:
            record.total_paradas_viaje = len(record.parada_line_ids)
            record.paradas_atendidas = len(record.parada_line_ids.filtered(lambda p: p.estado_parada == 'atendida'))

    # ------------------------------------------------------------------ valores automáticos
    @api.model
    def _fecha_local(self, salida):
        """Fecha, en la zona horaria del usuario, de una salida guardada en UTC."""
        return fields.Date.context_today(self, timestamp=salida)

    @api.model
    def _llegada_estimada(self, ruta, salida):
        if ruta and salida and ruta.tiempo_estimado_min > 0:
            return salida + timedelta(minutes=ruta.tiempo_estimado_min)
        return False

    @api.onchange('ruta_id', 'hora_salida_planificada')
    def _onchange_ruta_o_salida(self):
        """Calcula la fecha y la llegada estimada a partir de la salida y del tiempo estimado de la ruta."""
        if self.hora_salida_planificada:
            self.fecha_viaje = self._fecha_local(self.hora_salida_planificada)
        llegada = self._llegada_estimada(self.ruta_id, self.hora_salida_planificada)
        if llegada:
            self.hora_llegada_planificada = llegada

    @api.model_create_multi
    def create(self, vals_list):
        """Completa la fecha y la llegada estimada cuando no se indican (programación en un solo paso)."""
        for vals in vals_list:
            if not vals.get('hora_salida_planificada'):
                continue
            salida = fields.Datetime.to_datetime(vals['hora_salida_planificada'])
            if not vals.get('fecha_viaje'):
                vals['fecha_viaje'] = self._fecha_local(salida)
            if not vals.get('hora_llegada_planificada') and vals.get('ruta_id'):
                llegada = self._llegada_estimada(self.env['transporte.ruta'].browse(vals['ruta_id']), salida)
                if llegada:
                    vals['hora_llegada_planificada'] = llegada
        return super().create(vals_list)

    # ------------------------------------------------------------------ validaciones
    @api.constrains('hora_salida_planificada', 'hora_llegada_planificada')
    def _check_horarios(self):
        for record in self:
            if record.hora_salida_planificada and record.hora_llegada_planificada:
                if record.hora_llegada_planificada <= record.hora_salida_planificada:
                    raise ValidationError(
                        "La hora de llegada estimada debe ser posterior a la hora de salida."
                    )

    @api.constrains('driver_id')
    def _check_conductor_elegible(self):
        for viaje in self:
            if viaje.driver_id:
                if not viaje.driver_id.es_conductor:
                    raise ValidationError(
                        f"El empleado '{viaje.driver_id.name}' no está registrado con funciones de conductor de bus."
                    )
                if not viaje.driver_id.licencia_habilitada:
                    raise ValidationError(
                        f"El conductor '{viaje.driver_id.name}' no cuenta con una licencia vigente y habilitada para conducir."
                    )

    @api.constrains('vehicle_id')
    def _check_bus_elegible(self):
        """El bus debe estar marcado como bus de transporte. La capacidad no se exige: no interviene en
        ninguna métrica de cumplimiento de rutas."""
        for viaje in self:
            if viaje.vehicle_id and not viaje.vehicle_id.es_bus_pasajeros:
                raise ValidationError(
                    f"El vehículo '{viaje.vehicle_id.name}' no está identificado como bus de transporte de pasajeros."
                )

    def _check_conflictos_horarios(self):
        """Impide asignar el mismo bus (y, si se indicó, el mismo conductor) a recorridos superpuestos."""
        for record in self:
            if record.state == 'cancelled':
                continue

            # Condición de solapamiento: (Salida_A < Llegada_B) y (Llegada_A > Salida_B)
            solapados = [
                ('id', '!=', record.id),
                ('state', 'in', ['scheduled', 'in_progress']),
                ('hora_salida_planificada', '<', record.hora_llegada_planificada),
                ('hora_llegada_planificada', '>', record.hora_salida_planificada),
            ]
            conflictos_bus = self.search(solapados + [('vehicle_id', '=', record.vehicle_id.id)], limit=1)
            if conflictos_bus:
                raise ValidationError(
                    f"Conflicto de horario: el bus '{record.vehicle_id.name}' ({record.vehicle_id.license_plate}) "
                    f"ya está asignado al recorrido '{conflictos_bus.name}' programado entre "
                    f"{conflictos_bus.hora_salida_planificada} y {conflictos_bus.hora_llegada_planificada}."
                )

            # Sin conductor no hay nada que comparar (buscar driver_id = False marcaría choques falsos).
            if not record.driver_id:
                continue
            conflictos_conductor = self.search(solapados + [('driver_id', '=', record.driver_id.id)], limit=1)
            if conflictos_conductor:
                raise ValidationError(
                    f"Conflicto de horario: el conductor '{record.driver_id.name}' "
                    f"ya está asignado al recorrido '{conflictos_conductor.name}' programado entre "
                    f"{conflictos_conductor.hora_salida_planificada} y {conflictos_conductor.hora_llegada_planificada}."
                )

    def _check_bus_operativo(self):
        self.ensure_one()
        estado = self.vehicle_id.estado_operativo
        if estado in ESTADOS_BUS_NO_OPERATIVO:
            etiqueta = dict(self.vehicle_id._fields['estado_operativo'].selection).get(estado, estado)
            raise ValidationError(
                f"El bus '{self.vehicle_id.name}' no está disponible para recorridos (estado actual: {etiqueta})."
            )

    def _check_licencia_conductor(self, fecha):
        """Solo aplica cuando el recorrido tiene un conductor asignado (dato opcional)."""
        self.ensure_one()
        conductor = self.driver_id
        if not conductor:
            return
        if not conductor.es_conductor:
            raise ValidationError(
                f"El empleado '{conductor.name}' no está registrado con funciones de conductor de bus."
            )
        if not conductor.licencia_nro or not conductor.licencia_fecha_vencimiento:
            raise ValidationError(
                f"El conductor '{conductor.name}' no tiene completos los datos de su licencia. "
                "Complételos o deje el recorrido sin conductor."
            )
        if conductor.licencia_fecha_vencimiento < fecha:
            raise ValidationError(
                f"La licencia del conductor '{conductor.name}' vence el {conductor.licencia_fecha_vencimiento}, "
                f"antes del recorrido ({fecha})."
            )

    # ------------------------------------------------------------------ flujo del recorrido
    def action_programar(self):
        """Programa el recorrido: valida ruta, bus y horario y genera la lista de paradas a controlar."""
        for record in self:
            if record.state != 'draft':
                raise UserError("Solo se pueden programar recorridos en estado Borrador.")

            if not record.ruta_id.parada_ids:
                raise ValidationError(
                    f"La ruta '{record.ruta_id.name}' no tiene paradas configuradas. No se puede programar un recorrido vacío."
                )
            if not record.vehicle_id.es_bus_pasajeros:
                raise ValidationError(
                    f"El vehículo '{record.vehicle_id.name}' no está identificado como bus de transporte de pasajeros."
                )
            record._check_bus_operativo()
            record._check_licencia_conductor(record.fecha_viaje)
            record._check_conflictos_horarios()

            # Instantánea de las paradas de la ruta con su hora programada
            record.parada_line_ids.unlink()
            lineas = []
            for p in record.ruta_id.parada_ids.sorted('secuencia'):
                hora_parada = record.hora_salida_planificada + timedelta(minutes=p.tiempo_desde_origen_min)
                lineas.append((0, 0, {
                    'parada_id': p.parada_id.id,
                    'secuencia': p.secuencia,
                    'tiempo_desde_origen_min': p.tiempo_desde_origen_min,
                    'hora_planificada': hora_parada,
                    'estado_parada': 'pendiente',
                    'metodo_registro': 'manual',
                }))
            record.write({
                'parada_line_ids': lineas,
                'state': 'scheduled',
            })

    def action_iniciar(self):
        """Inicia el recorrido del bus, marcándolo como en servicio."""
        for record in self:
            if record.state != 'scheduled':
                raise UserError("Solo se pueden iniciar recorridos en estado 'Programado'.")

            # Re-verificar al momento del inicio (el conductor, si existe, y el estado del bus)
            record._check_licencia_conductor(fields.Date.today())
            record._check_bus_operativo()

            record.write({
                'hora_salida_real': fields.Datetime.now(),
                'state': 'in_progress',
            })
            record.vehicle_id.write({'estado_operativo': 'en_servicio'})

    def action_completar(self):
        """Finalización MANUAL por el administrador: la llegada real es la hora del servidor (como siempre)."""
        for record in self:
            if record.state != 'in_progress':
                raise UserError("Solo se pueden finalizar recorridos que estén 'En curso'.")
        self._completar_recorrido(fields.Datetime.now(), 'manual')

    def _completar_recorrido(self, hora_llegada, metodo='manual'):
        """Cierre común a la finalización manual y a la automática por GPS.

        Solo cambia la procedencia de la hora de llegada (`metodo`): las paradas pendientes pasan a omitidas, el
        recorrido queda completado y el bus vuelve a disponible si estaba en servicio. Los módulos que evalúan la
        calidad extienden este método, así ambos caminos producen el mismo resultado.
        """
        for record in self:
            # Marcar paradas que quedaron pendientes como omitidas
            pendientes = record.parada_line_ids.filtered(lambda p: p.estado_parada == 'pendiente')
            if pendientes:
                pendientes.write({'estado_parada': 'omitida'})

            record.write({
                'hora_llegada_real': hora_llegada,
                'metodo_finalizacion': metodo,
                'state': 'completed',
            })
            # Preservar el estado del bus si fue colocado en mantenimiento o fuera de servicio durante el viaje
            if record.vehicle_id.estado_operativo == 'en_servicio':
                record.vehicle_id.write({'estado_operativo': 'disponible'})
        return True

    def action_cancelar(self):
        """Cancela el recorrido y libera el bus si estaba en curso o programado."""
        for record in self:
            if record.state in ['completed']:
                raise UserError("No se puede cancelar un recorrido que ya ha sido completado.")

            # Si estaba en servicio, restaurar bus a disponible
            if record.vehicle_id.estado_operativo == 'en_servicio':
                record.vehicle_id.write({'estado_operativo': 'disponible'})

            # Marcar paradas no atendidas como omitidas
            pendientes = record.parada_line_ids.filtered(lambda p: p.estado_parada == 'pendiente')
            if pendientes:
                pendientes.write({'estado_parada': 'omitida'})

            record.write({'state': 'cancelled'})

    def action_borrador(self):
        """Permite restablecer a borrador un recorrido cancelado para reprogramarlo."""
        for record in self:
            if record.state != 'cancelled':
                raise UserError("Solo se pueden restablecer a borrador recorridos cancelados.")
            record.parada_line_ids.unlink()
            record.write({
                'state': 'draft',
                'hora_salida_real': False,
                'hora_llegada_real': False,
                'metodo_finalizacion': False,
            })

    def write(self, vals):
        """Protege la integridad operativa de recorridos completados."""
        for record in self:
            if record.state == 'completed':
                campos_bloqueados = [
                    'ruta_id', 'vehicle_id', 'driver_id',
                    'hora_salida_planificada', 'hora_llegada_planificada',
                    'hora_salida_real', 'hora_llegada_real'
                ]
                if any(campo in vals for campo in campos_bloqueados):
                    raise UserError(
                        "No se pueden modificar los datos operativos de un recorrido que ya ha sido completado."
                    )
        return super().write(vals)

    def unlink(self):
        """Impide eliminar recorridos programados, en curso o completados."""
        for record in self:
            if record.state not in ['draft', 'cancelled']:
                raise UserError(
                    f"No se puede eliminar el recorrido '{record.name}' porque se encuentra en estado '{record.state}'. "
                    "Solo se pueden eliminar recorridos en estado Borrador o Cancelado."
                )
        return super().unlink()
