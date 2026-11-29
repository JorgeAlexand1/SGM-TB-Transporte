# -*- coding: utf-8 -*-
"""Pruebas de la interfaz SGM-TB: datos de la pantalla de Inicio, accesos por rol, menú y login."""
from datetime import timedelta

from odoo import fields
from odoo.tests.common import HttpCase, new_test_user, tagged

from odoo.addons.transporte_calidad.tests.test_calidad import CalidadCommon


@tagged('post_install', '-at_install')
class TestInicio(CalidadCommon):

    def _posicion(self, bus, hace_min, pid):
        pos = self.env['transporte.gps.posicion'].sudo().create({
            'traccar_position_id': pid, 'vehicle_id': bus.id, 'latitud': -1.25, 'longitud': -78.62,
            'fecha_gps': fields.Datetime.now() - timedelta(minutes=hace_min)})
        bus.sudo().ultima_posicion_id = pos
        return pos

    def test_inicio_estado_de_buses_y_proximas_salidas(self):
        """Inicio distingue recorrido activo, GPS reciente, última ubicación conocida y sin GPS."""
        en_curso = self._viaje_manual()                     # bus2, sin posiciones
        self._posicion(self.bus1, 1, 990001)                # reciente
        salida = fields.Datetime.now() + timedelta(hours=1)
        programado = self.env['transporte.viaje'].create({
            'ruta_id': self.ruta1.id, 'vehicle_id': self.bus1.id, 'hora_salida_planificada': salida})
        programado.action_programar()

        d = self.env['transporte.inicio'].get_inicio_data()
        buses = {b['id']: b for b in d['buses']}
        self.assertEqual(buses[self.bus1.id]['gps'], 'reciente')
        self.assertEqual(buses[self.bus1.id]['proximo']['id'], programado.id)
        self.assertEqual(buses[self.bus2.id]['gps'], 'sin_gps')
        self.assertIsNone(buses[self.bus2.id]['lat'], 'sin GPS no se inventa una posición')
        self.assertEqual(buses[self.bus2.id]['recorrido']['id'], en_curso.id)
        self.assertEqual(d['resumen']['buses'], len(d['buses']))
        self.assertEqual(d['resumen']['en_recorrido'], len([b for b in d['buses'] if b['recorrido']]))
        self.assertEqual(d['resumen']['reciente'] + d['resumen']['ultima'] + d['resumen']['sin_gps'], len(d['buses']))
        self.assertIn(programado.id, [p['viaje_id'] for p in d['proximas']])
        self.assertNotIn('kpis', d, 'los indicadores académicos están en el dashboard de calidad')

    def test_posicion_antigua_es_ultima_conocida(self):
        """Una posición más antigua que «minutos sin señal» nunca se presenta como actual."""
        minutos = self.env['fleet.vehicle']._minutos_sin_senal()
        self._posicion(self.bus1, minutos + 30, 990002)
        bus = next(b for b in self.env['transporte.en.vivo'].get_flota()['buses'] if b['id'] == self.bus1.id)
        self.assertEqual(bus['gps'], 'ultima')
        self.assertTrue(bus['fecha_gps'])

    def test_bus_sin_capacidad_aparece_en_monitoreo(self):
        """Un bus registrado solo con identificación (sin aforo) es visible en Inicio, En vivo y el dashboard."""
        bus = self.env['fleet.vehicle'].with_context(default_es_bus_pasajeros=True).create(
            {'license_plate': 'TUI-SIN-AFORO'})
        self.assertIn(bus.id, [b['id'] for b in self.env['transporte.inicio'].get_inicio_data()['buses']])
        self.assertIn(bus.id, [b['id'] for b in self.env['transporte.en.vivo'].get_en_vivo()['flota']])
        dash = self.env['transporte.calidad.dashboard'].get_dashboard_data({})
        self.assertIn(bus.id, [v['id'] for v in dash['vehiculos']])

    def test_accesos_segun_rol(self):
        """Consulta: buses en vivo, rutas y horarios. Administración solo para el gestor."""
        consulta = new_test_user(self.env, login='tui_consulta', groups='transporte_core.group_transporte_user')
        d = self.env['transporte.inicio'].with_user(consulta).get_inicio_data()
        self.assertEqual({a['clave'] for a in d['accesos']}, {'en_vivo', 'rutas', 'horarios'})
        self.assertFalse(d['es_gestor'])
        jefe = new_test_user(self.env, login='tui_jefe', groups='transporte_core.group_transporte_manager')
        d = self.env['transporte.inicio'].with_user(jefe).get_inicio_data()
        claves = {a['clave'] for a in d['accesos']}
        self.assertTrue({'viajes', 'buses', 'incidencias', 'dashboard'} <= claves)
        self.assertTrue(d['es_gestor'])
        for acceso in d['accesos']:
            self.assertTrue(self.env.ref(acceso['accion']))

    def test_menus_por_perfil(self):
        """El usuario de consulta solo ve Inicio, Buses en vivo y Rutas y horarios (Rutas, Horarios)."""
        consulta = new_test_user(self.env, login='tui_menu_consulta', groups='transporte_core.group_transporte_user')
        raiz = self.env.ref('transporte_core.menu_transporte_root')
        visibles = self.env['ir.ui.menu'].with_user(consulta)._visible_menu_ids()
        hijos = raiz.child_id.filtered(lambda m: m.id in visibles).mapped('name')
        self.assertEqual(hijos, ['Inicio', 'Buses en vivo', 'Rutas y horarios'])
        rutas_horarios = self.env.ref('transporte_core.menu_transporte_operaciones')
        self.assertEqual(rutas_horarios.child_id.filtered(lambda m: m.id in visibles).mapped('name'),
                         ['Rutas', 'Horarios'])
        jefe = new_test_user(self.env, login='tui_menu_jefe', groups='transporte_core.group_transporte_manager')
        visibles = self.env['ir.ui.menu'].with_user(jefe)._visible_menu_ids()
        hijos = raiz.child_id.filtered(lambda m: m.id in visibles).mapped('name')
        self.assertEqual(hijos, ['Inicio', 'Buses en vivo', 'Rutas y horarios', 'Operaciones', 'Seguimiento', 'Calidad'])
        # el mapa GPS técnico ya no duplica «Buses en vivo» en el primer nivel
        self.assertEqual(self.env.ref('transporte_gps_traccar.menu_gps_map').parent_id,
                         self.env.ref('transporte_calidad.menu_calidad_tecnico'))

    def test_menu_raiz_abre_inicio(self):
        raiz = self.env.ref('transporte_core.menu_transporte_root')
        self.assertEqual(raiz.action, self.env.ref('transporte_ui.action_inicio'))
        self.assertTrue(raiz.web_icon_data)
        self.assertEqual(self.env.ref('transporte_ui.menu_inicio').parent_id, raiz)


@tagged('post_install', '-at_install')
class TestLogin(HttpCase):

    def test_login_con_marca_propia(self):
        resp = self.url_open('/web/login')
        self.assertEqual(resp.status_code, 200)
        html = resp.text
        for esperado in ('SGM-TB', 'Iniciar sesión', 'o_sgm_login', '/transporte_ui/static/img/favicon.svg'):
            self.assertIn(esperado, html)
        self.assertNotIn('Powered by', html)


@tagged('post_install', '-at_install', '-standard', 'ui')
class TestUiInicio(CalidadCommon, HttpCase):

    def test_inicio_renderiza(self):
        self._wizard().action_generar()
        listo = ("document.querySelectorAll('.o_sgm_inicio .o_sgm_kpi').length === 0"
                 " && document.querySelectorAll('.o_sgm_inicio .o_sgm_mini').length === 4"
                 " && document.querySelectorAll('.o_sgm_inicio .o_sgm_acceso').length === 7"
                 " && document.title.includes('SGM-TB')")
        self.browser_js('/web#action=transporte_ui.action_inicio', "console.log('test successful')",
                        ready=listo, login='admin', timeout=90)
