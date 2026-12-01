# -*- coding: utf-8 -*-
"""Actividad 10 (mejora continua): flujo mínimo para registrar un bus y programar un recorrido.

Comprueba que se eliminaron los requisitos ajenos a las métricas (conductor, licencia, capacidad, marca/modelo)
sin perder las protecciones que sí importan (choques de horario del bus, buses fuera de operación, permisos).
"""
from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests.common import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestSimplificacion(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.gestor = new_test_user(cls.env, login='simpl_gestor', groups='transporte_core.group_transporte_manager')
        cls.consulta = new_test_user(cls.env, login='simpl_consulta', groups='transporte_core.group_transporte_user')
        paradas = cls.env['transporte.parada'].create([
            {'name': 'SIMPL Parada %d' % i, 'latitude': -1.24 - i * 0.001, 'longitude': -78.62}
            for i in range(4)])
        cls.ruta = cls.env['transporte.ruta'].create({
            'name': 'SIMPL Ruta', 'codigo': 'SIMPL-01', 'tiempo_estimado_min': 40,
            'parada_ids': [(0, 0, {'parada_id': p.id, 'secuencia': i + 1, 'tiempo_desde_origen_min': i * 10})
                           for i, p in enumerate(paradas)],
        })
        cls.salida = fields.Datetime.now().replace(microsecond=0) + timedelta(hours=2)

    def _bus(self, placa, **extra):
        """Registro como lo hace el formulario corto: identificación y, opcionalmente, el ID de Traccar."""
        Bus = self.env['fleet.vehicle'].with_user(self.gestor).with_context(default_es_bus_pasajeros=True)
        return Bus.create(dict({'license_plate': placa}, **extra))

    def _recorrido(self, bus, salida=None, **extra):
        return self.env['transporte.viaje'].with_user(self.gestor).create(dict({
            'ruta_id': self.ruta.id, 'vehicle_id': bus.id, 'hora_salida_planificada': salida or self.salida,
        }, **extra))

    # ------------------------------------------------------------------ registro de bus
    def test_registro_bus_solo_con_identificacion(self):
        """Un administrador de transporte (sin grupos de Fleet) registra un bus solo con su identificación."""
        bus = self._bus('SIMPL-BUS-01')
        self.assertTrue(bus.es_bus_pasajeros)
        self.assertEqual(bus.model_id, self.env.ref('transporte_core.modelo_bus_no_especificado'),
                         'Fleet exige un modelo: se usa el genérico declarado como «Sin marca»')
        self.assertEqual(bus.capacidad_total, 0)
        self.assertEqual(bus.estado_operativo, 'disponible')

    def test_vehiculo_de_flota_no_es_bus(self):
        """Un vehículo creado desde la app Flota (sin el contexto del menú de buses) no es bus universitario."""
        modelo = self.env.ref('transporte_core.modelo_bus_no_especificado')
        auto = self.env['fleet.vehicle'].create({'model_id': modelo.id, 'license_plate': 'SIMPL-AUTO'})
        self.assertFalse(auto.es_bus_pasajeros)
        self.assertTrue(self._bus('SIMPL-BUS-CTX').es_bus_pasajeros, 'desde Operaciones ▸ Buses sí se marca')

    def test_modelo_generico_solo_desde_transporte(self):
        """Fuera del menú de buses no se asigna el modelo genérico (no se altera el comportamiento de Fleet)."""
        self.assertFalse(self.env['fleet.vehicle']._default_modelo_bus())

    def test_consulta_no_registra_buses(self):
        with self.assertRaises(AccessError):
            self.env['fleet.vehicle'].with_user(self.consulta).with_context(
                default_es_bus_pasajeros=True).create({'license_plate': 'SIMPL-NO'})

    # ------------------------------------------------------------------ programación
    def test_recorrido_sin_conductor_flujo_completo(self):
        """Ruta + bus + salida → llegada y fecha automáticas → programar → iniciar → finalizar."""
        bus = self._bus('SIMPL-BUS-02')
        viaje = self._recorrido(bus)
        self.assertFalse(viaje.driver_id)
        self.assertEqual(viaje.hora_llegada_planificada, self.salida + timedelta(minutes=40))
        self.assertEqual(viaje.fecha_viaje, viaje._fecha_local(self.salida))
        viaje.action_programar()
        self.assertEqual(viaje.state, 'scheduled')
        self.assertEqual(len(viaje.parada_line_ids), 4)
        viaje.action_iniciar()
        self.assertEqual(viaje.state, 'in_progress')
        self.assertEqual(bus.estado_operativo, 'en_servicio')
        viaje.action_completar()
        self.assertEqual(viaje.state, 'completed')
        self.assertEqual(bus.estado_operativo, 'disponible')

    def test_sin_conductor_no_genera_choques_falsos(self):
        """Dos recorridos sin conductor, a la misma hora y con buses distintos, son compatibles."""
        a = self._recorrido(self._bus('SIMPL-BUS-03'))
        b = self._recorrido(self._bus('SIMPL-BUS-04'))
        (a | b).action_programar()
        self.assertEqual(set((a | b).mapped('state')), {'scheduled'})

    def test_mismo_bus_superpuesto_sigue_rechazado(self):
        bus = self._bus('SIMPL-BUS-05')
        self._recorrido(bus).action_programar()
        otro = self._recorrido(bus, salida=self.salida + timedelta(minutes=20))
        with self.assertRaises(ValidationError):
            otro.action_programar()

    def test_bus_en_servicio_puede_programarse_en_otro_horario(self):
        bus = self._bus('SIMPL-BUS-06')
        actual = self._recorrido(bus, salida=fields.Datetime.now() - timedelta(minutes=5))
        actual.action_programar()
        actual.action_iniciar()
        self.assertEqual(bus.estado_operativo, 'en_servicio')
        siguiente = self._recorrido(bus, salida=self.salida + timedelta(hours=1))
        siguiente.action_programar()
        self.assertEqual(siguiente.state, 'scheduled')

    def test_bus_en_mantenimiento_rechazado(self):
        bus = self._bus('SIMPL-BUS-07', estado_operativo='mantenimiento')
        with self.assertRaises(ValidationError):
            self._recorrido(bus).action_programar()

    def test_conductor_opcional_se_valida_si_se_indica(self):
        """Si se asigna un conductor, se mantiene la verificación de su licencia (funcionalidad secundaria)."""
        empleado = self.env['hr.employee'].create({'name': 'SIMPL No Conductor'})
        with self.assertRaises(ValidationError):
            self._recorrido(self._bus('SIMPL-BUS-08'), driver_id=empleado.id)

    def test_llegada_explicita_se_respeta(self):
        llegada = self.salida + timedelta(minutes=55)
        viaje = self._recorrido(self._bus('SIMPL-BUS-09'), hora_llegada_planificada=llegada)
        self.assertEqual(viaje.hora_llegada_planificada, llegada)

    def test_parada_sin_codigo(self):
        parada = self.env['transporte.parada'].create({'name': 'SIMPL Sin código', 'latitude': -1.2, 'longitude': -78.6})
        self.assertFalse(parada.codigo)
        self.assertEqual(parada.radio_deteccion, 35.0, 'el radio de detección conserva su valor por defecto')

    def test_horarios_de_la_ruta(self):
        viaje = self._recorrido(self._bus('SIMPL-BUS-10'))
        self.assertNotIn(viaje, self.ruta.horario_ids, 'un borrador no es un horario publicado')
        viaje.action_programar()
        self.ruta.invalidate_recordset(['horario_ids'])
        self.assertIn(viaje, self.ruta.horario_ids)
