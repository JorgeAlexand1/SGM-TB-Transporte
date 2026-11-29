/** @odoo-module **/
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { Component, onMounted, onWillStart, onWillUnmount, useState } from "@odoo/owl";

const REFRESCO_MS = 60000;

/** "2026-11-21 14:05:00" (UTC, formato del servidor) → milisegundos. */
function aMs(iso) {
    return Date.parse(iso.replace(" ", "T") + "Z");
}

/** Textos de la información GPS de un bus. Nunca se presenta una posición antigua como actual. */
export const ESTADO_GPS = {
    reciente: { texto: "GPS reciente", clase: "o_sgm_tag_bien", punto: "o_sgm_punto_ok" },
    ultima: { texto: "Última ubicación conocida", clase: "o_sgm_tag_regular", punto: "o_sgm_punto_ko" },
    sin_gps: { texto: "Sin información GPS", clase: "o_sgm_tag_neutro", punto: "o_sgm_punto_nulo" },
};

/**
 * Pantalla de Inicio de SGM-TB: dónde están los buses, próximas salidas y accesos según el perfil.
 * Los indicadores académicos están en el dashboard de calidad (solo administradores).
 */
export class InicioSgm extends Component {
    static template = "transporte_ui.Inicio";
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({ datos: null, cargando: false });
        this.desfase = 0;
        onWillStart(() => this.cargar());
        onMounted(() => {
            this.timer = setInterval(() => this.cargar(), REFRESCO_MS);
        });
        onWillUnmount(() => clearInterval(this.timer));
    }

    async cargar() {
        this.state.cargando = true;
        try {
            const datos = await this.orm.call("transporte.inicio", "get_inicio_data", []);
            this.desfase = aMs(datos.ahora) - Date.now();
            this.state.datos = datos;
        } finally {
            this.state.cargando = false;
        }
    }

    // ------------------------------------------------------------------ formato
    fechaLarga(iso) {
        const [a, m, d] = iso.split("-").map(Number);
        const texto = new Date(a, m - 1, d).toLocaleDateString("es-EC", {
            weekday: "long", day: "numeric", month: "long", year: "numeric",
        });
        return texto.charAt(0).toUpperCase() + texto.slice(1);
    }

    hora(iso) {
        return new Date(aMs(iso)).toLocaleTimeString("es-EC", { hour: "2-digit", minute: "2-digit" });
    }

    /** Hora si es hoy; día y hora si es otra fecha (evita confundir datos antiguos con actuales). */
    momento(iso) {
        const f = new Date(aMs(iso));
        const hoy = new Date(Date.now() + this.desfase);
        if (f.toDateString() === hoy.toDateString()) {
            return this.hora(iso);
        }
        return f.toLocaleString("es-EC", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
    }

    hace(iso) {
        const s = Math.max(0, Math.round((Date.now() + this.desfase - aMs(iso)) / 1000));
        if (s < 60) {
            return `hace ${s} s`;
        }
        return s < 3600 ? `hace ${Math.round(s / 60)} min` : this.momento(iso);
    }

    estadoGps(clave) {
        return ESTADO_GPS[clave] || ESTADO_GPS.sin_gps;
    }

    /** Descripción en una línea de la información GPS del bus. */
    detalleGps(b) {
        if (b.gps === "reciente") {
            return `Posición ${this.hace(b.fecha_gps)}`;
        }
        if (b.gps === "ultima") {
            return `Visto por última vez: ${this.momento(b.fecha_gps)}`;
        }
        return b.con_dispositivo ? "El dispositivo aún no envía posiciones" : "Sin dispositivo GPS asociado";
    }

    // ------------------------------------------------------------------ navegación
    accesos(seccion) {
        return this.state.datos.accesos.filter((a) => a.seccion === seccion);
    }

    tieneAcceso(clave) {
        return this.state.datos.accesos.some((a) => a.clave === clave);
    }

    abrir(clave) {
        const acceso = this.state.datos.accesos.find((a) => a.clave === clave);
        if (acceso) {
            this.action.doAction(acceso.accion);
        }
    }

    abrirViaje(id) {
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "transporte.viaje",
            res_id: id,
            views: [[false, "form"]],
        });
    }
}

registry.category("actions").add("transporte_ui_inicio", InicioSgm);
