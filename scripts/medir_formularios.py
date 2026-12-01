# -*- coding: utf-8 -*-
"""Mide la complejidad de los formularios principales (evidencia de la actividad 10). Solo lectura.

Uso (Git Bash, con MSYS_NO_PATHCONV=1):
    docker cp scripts/medir_formularios.py odoo16_web:/tmp/
    docker exec odoo16_web python3 /tmp/medir_formularios.py <bd> <ruta_addons>
<ruta_addons> es la carpeta con los módulos a medir (/mnt/extra-addons para el código actual, o una copia de otro
commit obtenida con «git archive»). Se carga SOLO esa ruta: «odoo shell» añade /mnt/extra-addons desde odoo.conf y
mediría el código equivocado. Imprime, por formulario:
  - campos visibles: nodos <field> de la vista combinada que no son invisibles siempre;
  - campos en la cara principal: visibles fuera de las pestañas (<notebook>);
  - obligatorios sin valor por defecto: los que el usuario debe completar sí o sí.
No escribe nada en la base de datos.
"""
import json

from lxml import etree

from odoo.tools.safe_eval import safe_eval

FORMULARIOS = [
    # (etiqueta, modelo, xmlid de la acción del menú; se usa su contexto y su vista de formulario)
    ('Bus', 'fleet.vehicle', 'transporte_core.action_transporte_bus'),
    ('Recorrido', 'transporte.viaje', 'transporte_core.action_transporte_viaje'),
    ('Ruta', 'transporte.ruta', 'transporte_core.action_transporte_ruta'),
    ('Parada', 'transporte.parada', 'transporte_core.action_transporte_parada'),
    ('Conductor', 'hr.employee', 'transporte_core.action_transporte_conductor'),
]


def _siempre_invisible(nodo):
    mod = nodo.get('modifiers')
    if mod and json.loads(mod).get('invisible') is True:
        return True
    return nodo.get('invisible') in ('1', 'True', 'true')


def _visible(nodo):
    while nodo is not None:
        if _siempre_invisible(nodo):
            return False
        nodo = nodo.getparent()
    return True


def medir(env, etiqueta, modelo, accion_xmlid):
    accion = env.ref(accion_xmlid)
    ctx = dict(env.context)
    try:
        ctx.update(safe_eval(accion.context or '{}', {'uid': env.uid}))
    except Exception:  # noqa: BLE001 - contextos con expresiones complejas: se ignoran
        pass
    vista_form = next((v.view_id.id for v in accion.view_ids if v.view_mode == 'form'), False)
    Modelo = env[modelo].with_context(ctx)
    arch = Modelo.get_views([(vista_form, 'form')], {})['views']['form']['arch']
    raiz = etree.fromstring(arch)
    nodos = [n for n in raiz.iter('field') if n.getparent() is not None
             and not any(a.tag == 'field' for a in n.iterancestors())]  # sin subvistas (one2many)
    visibles = [n for n in nodos if _visible(n)]
    principales = [n for n in visibles if not any(a.tag == 'notebook' for a in n.iterancestors())]
    nombres = {n.get('name') for n in visibles}
    defaults = Modelo.default_get(list(Modelo._fields))
    campos = Modelo.fields_get(attributes=['required', 'readonly'])
    obligatorios = sorted(
        f for f, a in campos.items()
        if a.get('required') and not a.get('readonly') and f in nombres
        and (f not in defaults or defaults[f] is False)
        and not Modelo._fields[f].compute)
    # obligatorios declarados solo en la vista (required="1")
    obligatorios += sorted(n.get('name') for n in visibles
                           if json.loads(n.get('modifiers') or '{}').get('required') is True
                           and n.get('name') not in obligatorios
                           and (n.get('name') not in defaults or defaults[n.get('name')] is False))
    print('%-10s visibles=%2d  cara_principal=%2d  obligatorios_sin_defecto=%d %s' % (
        etiqueta, len(visibles), len(principales), len(obligatorios), obligatorios))


def main(bd, ruta_addons):
    import os
    import tempfile

    import odoo
    from odoo import SUPERUSER_ID, api

    # Configuración vacía en un archivo temporal propio (mkstemp: nombre impredecible y permisos 0600), para que
    # no se lea /etc/odoo/odoo.conf ni un archivo fijo en /tmp que otro proceso pudiera haber dejado (SonarQube S5443).
    fd, conf_vacia = tempfile.mkstemp(suffix='.conf')
    os.close(fd)
    try:
        odoo.tools.config.parse_config([
            '-c', conf_vacia, '-d', bd,
            '--addons-path=/usr/lib/python3/dist-packages/odoo/addons,' + ruta_addons,
            '--db_host=' + os.environ['HOST'], '--db_user=' + os.environ['USER'],
            '--db_password=' + os.environ['PASSWORD'],
        ])
    finally:
        os.remove(conf_vacia)
    odoo.addons.__path__[:] = [p for p in odoo.addons.__path__ if p.startswith('/usr/lib') or p == ruta_addons]
    with odoo.registry(bd).cursor() as cr:
        env = api.Environment(cr, SUPERUSER_ID, {})
        print('BD %s · código %s' % (bd, ruta_addons))
        for etiqueta, modelo, accion in FORMULARIOS:
            medir(env, etiqueta, modelo, accion)
        cr.rollback()


if __name__ == '__main__':
    import sys
    main(sys.argv[1], sys.argv[2])
