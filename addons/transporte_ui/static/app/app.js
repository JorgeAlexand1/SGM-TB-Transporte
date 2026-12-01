/* App pública SGM-TB: consume /transporte/consulta/datos (solo lectura, sin cuenta) y lo muestra como app móvil. */
(function () {
    'use strict';

    const DB_POR_DEFECTO = 'transporte_universitario_gc';
    const URL_DATOS = '/transporte/consulta/datos';
    const REFRESCO_MS = 30000;

    const ESTADO_BUS = {
        a_tiempo: ['A tiempo', 'ok'], con_retraso: ['Con retraso', 'mal'],
        fuera_de_ruta: ['Fuera de la ruta', 'mal'], sin_informacion: ['Sin información GPS', ''],
    };
    const ESTADO_FLOTA = {
        en_recorrido: ['En recorrido', 'ok'], sin_recorrido: ['Sin recorrido', ''], fuera_de_servicio: ['Fuera de servicio', 'mal'],
    };
    const GPS = { reciente: 'GPS al día', ultima: 'GPS desactualizado', sin_gps: 'Sin GPS' };

    const estado = { datos: null, tab: 'lineas', linea: null, filtro: '', offline: false, cargando: false };
    let eventoInstalar = null;

    // ---------- utilidades ----------
    const $ = (sel) => document.querySelector(sel);
    const esc = (v) => String(v == null ? '' : v).replace(/[&<>"']/g, (c) => (
        { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

    function leer(clave, defecto) {
        try { const v = localStorage.getItem(clave); return v === null ? defecto : JSON.parse(v); } catch (e) { return defecto; }
    }
    function guardar(clave, valor) {
        try { localStorage.setItem(clave, JSON.stringify(valor)); } catch (e) { /* almacenamiento no disponible */ }
    }

    // La base de datos se puede cambiar con ?db=<nombre> (queda recordada en el teléfono).
    const parametros = new URLSearchParams(location.search);
    if (parametros.get('db')) { guardar('sgm_db', parametros.get('db')); }
    const DB = leer('sgm_db', DB_POR_DEFECTO);

    let favoritos = leer('sgm_favoritos', []);
    const esFavorito = (codigo) => favoritos.includes(codigo);
    function alternarFavorito(codigo) {
        favoritos = esFavorito(codigo) ? favoritos.filter((c) => c !== codigo) : favoritos.concat([codigo]);
        guardar('sgm_favoritos', favoritos);
        pintar();
    }

    // "HH:MM" -> minutos del día (ignora el prefijo "dd/mm " de otro día).
    function aMinutos(hora) {
        if (!hora) { return null; }
        const m = /(\d{1,2}):(\d{2})$/.exec(hora);
        return m ? Number(m[1]) * 60 + Number(m[2]) : null;
    }
    function aHora(minutos) {
        if (minutos == null) { return ''; }
        const t = ((Math.round(minutos) % 1440) + 1440) % 1440;
        return String(Math.floor(t / 60)).padStart(2, '0') + ':' + String(t % 60).padStart(2, '0');
    }
    function minutosAhora() { const d = new Date(); return d.getHours() * 60 + d.getMinutes(); }
    function enCuanto(minutos) {
        if (minutos == null) { return ''; }
        let dif = minutos - minutosAhora();
        if (dif < -720) { dif += 1440; }
        if (dif <= 0) { return 'llegando'; }
        if (dif < 60) { return 'en ' + dif + ' min'; }
        return 'en ' + Math.floor(dif / 60) + ' h ' + (dif % 60) + ' min';
    }

    // Próximas llegadas a una parada de una línea: buses en recorrido (por su ETA) y salidas programadas.
    function llegadasEnParada(linea, nombreParada) {
        const parada = linea.paradas.find((p) => p.nombre === nombreParada);
        if (!parada) { return []; }
        const res = [];
        for (const b of linea.buses) {
            const sig = linea.paradas.find((p) => p.nombre === b.proxima_parada);
            const base = aMinutos(b.llegada_estimada || b.hora_programada);
            if (!sig || base == null || parada.minutos < sig.minutos) { continue; }
            res.push({ minutos: base + (parada.minutos - sig.minutos), bus: b.bus, enRuta: true,
                       estimada: Boolean(b.llegada_estimada) });
        }
        for (const s of linea.proximas_salidas) {
            const base = aMinutos(s.hora);
            if (base != null) { res.push({ minutos: base + parada.minutos, bus: s.bus, enRuta: false }); }
        }
        return res.sort((a, b) => a.minutos - b.minutos);
    }

    // ---------- datos ----------
    async function pedirDatos() {
        const r = await fetch(URL_DATOS, { credentials: 'same-origin', cache: 'no-store' });
        const tipo = r.headers.get('content-type') || '';
        if (!r.ok || !tipo.includes('json')) { throw new Error('sin-bd'); }
        return r.json();
    }

    async function cargar() {
        if (estado.cargando) { return; }
        estado.cargando = true;
        $('#btn-actualizar').classList.add('girando');
        try {
            let datos;
            try {
                datos = await pedirDatos();
            } catch (e) {
                if (!navigator.onLine) { throw e; }
                // Servidor con varias bases de datos: fijar la de SGM-TB en la sesión anónima y reintentar.
                await fetch('/web/login?db=' + encodeURIComponent(DB), { credentials: 'same-origin' });
                datos = await pedirDatos();
            }
            estado.datos = datos;
            estado.offline = false;
            guardar('sgm_ultimos_datos', datos);
        } catch (e) {
            estado.offline = true;
            if (!estado.datos) { estado.datos = leer('sgm_ultimos_datos', null); }
        } finally {
            estado.cargando = false;
            $('#btn-actualizar').classList.remove('girando');
            pintar();
        }
    }

    // ---------- vistas ----------
    function chipEstado(mapa, clave) {
        const [texto, clase] = mapa[clave] || [clave, ''];
        return `<span class="chip ${clase}">${esc(texto)}</span>`;
    }

    function vistaLineas(d) {
        if (!d.lineas.length) { return '<p class="vacio">No hay rutas publicadas.</p>'; }
        const orden = d.lineas.slice().sort((a, b) => Number(esFavorito(b.codigo)) - Number(esFavorito(a.codigo)));
        const tarjetas = orden.map((l) => {
            const prox = l.proximas_salidas[0];
            return `
            <div class="tarjeta tarjeta-linea" role="button" tabindex="0" data-linea="${esc(l.codigo)}" style="--color-linea:${esc(l.color)}">
                <span class="codigo">${esc(l.codigo)}</span>
                <div class="cuerpo">
                    <div class="nombre">${esFavorito(l.codigo) ? '★ ' : ''}${esc(l.nombre)}</div>
                    <div class="sub">${esc(l.origen)} → ${esc(l.destino)}</div>
                    <div class="meta">
                        ${l.buses.length ? `<span class="chip ok">${l.buses.length} en ruta</span>` : '<span class="chip">Sin buses en ruta</span>'}
                        ${prox ? `<span class="chip">Sale ${esc(prox.hora)}</span>` : ''}
                        ${l.duracion_min ? `<span class="chip">~${esc(l.duracion_min)} min</span>` : ''}
                    </div>
                </div>
                <span class="chevron" aria-hidden="true">›</span>
            </div>`;
        }).join('');
        return `<p class="seccion-titulo">Toca una línea para ver sus buses y paradas</p>${tarjetas}`;
    }

    function vistaDetalle(d, codigo) {
        const l = d.lineas.find((x) => x.codigo === codigo);
        if (!l) { estado.linea = null; return vistaLineas(d); }
        const buses = l.buses.map((b) => {
            const hora = b.llegada_estimada || b.hora_programada;
            return `
            <div class="tarjeta bus ${esc(b.estado)}">
                <div class="fila"><b>Bus ${esc(b.bus)}</b>${chipEstado(ESTADO_BUS, b.estado)}
                    ${b.demostracion ? '<span class="chip aviso">Demostración</span>' : ''}</div>
                ${b.proxima_parada ? `
                    <div class="eta">${esc(enCuanto(aMinutos(hora)))} <small>${b.llegada_estimada ? 'llegada estimada' : 'según horario'} ${esc(hora)}</small></div>
                    <div class="detalle">Próxima parada: <b>${esc(b.proxima_parada)}</b></div>` :
                    '<div class="detalle">Llegando al final del recorrido.</div>'}
                <div class="detalle">${esc(GPS[b.informacion_gps] || '')}${b.ultima_actualizacion ? ' · ' + esc(b.ultima_actualizacion) : ''}</div>
                ${b.aviso ? `<div class="aviso-bus" role="status">${esc(b.aviso)}</div>` : ''}
            </div>`;
        }).join('');

        const paradas = l.paradas.map((p, i) => {
            const aqui = l.buses.filter((b) => b.proxima_parada === p.nombre);
            const prox = llegadasEnParada(l, p.nombre)[0];
            const extremo = i === 0 || i === l.paradas.length - 1 ? 'extremo' : '';
            return `
            <li class="${extremo}">
                <div class="parada-nombre">${esc(p.nombre)}</div>
                <div class="parada-hora">+${esc(p.minutos)} min desde la salida${prox ? ` · próximo ${esc(aHora(prox.minutos))}` : ''}</div>
                ${aqui.map((b) => `<span class="bus-aqui">Bus ${esc(b.bus)} se acerca</span>`).join(' ')}
            </li>`;
        }).join('');

        const salidas = l.proximas_salidas.map((s) =>
            `<li><b>${esc(s.hora)}</b><span>bus ${esc(s.bus)}</span></li>`).join('');

        return `
            <button type="button" class="volver" data-accion="volver">‹ Líneas</button>
            <div class="cabecera-linea" style="--color-linea:${esc(l.color)}">
                <span class="codigo">${esc(l.codigo)}</span>
                <div><h2>${esc(l.nombre)}</h2><p>${esc(l.origen)} → ${esc(l.destino)}${l.duracion_min ? ` · ~${esc(l.duracion_min)} min` : ''}</p></div>
                <button type="button" class="estrella ${esFavorito(l.codigo) ? 'activa' : ''}" data-favorito="${esc(l.codigo)}"
                        aria-label="${esFavorito(l.codigo) ? 'Quitar de favoritas' : 'Marcar como favorita'}">★</button>
            </div>
            <div style="--color-linea:${esc(l.color)}">
                <p class="seccion-titulo">Buses en recorrido</p>
                ${buses || '<p class="vacio">Ningún bus en recorrido ahora.</p>'}
                <p class="seccion-titulo">Próximas salidas</p>
                ${salidas ? `<ul class="salidas">${salidas}</ul>` : '<p class="vacio">Sin salidas programadas en las próximas horas.</p>'}
                <p class="seccion-titulo">Recorrido (${l.paradas.length} paradas)</p>
                <div class="tarjeta"><ol class="metro">${paradas}</ol></div>
            </div>`;
    }

    function vistaParadas(d) {
        const indice = new Map();
        for (const l of d.lineas) {
            for (const p of l.paradas) {
                if (!indice.has(p.nombre)) { indice.set(p.nombre, []); }
                indice.get(p.nombre).push(l);
            }
        }
        const filtro = estado.filtro.trim().toLowerCase();
        const nombres = [...indice.keys()].filter((n) => !filtro || n.toLowerCase().includes(filtro)).sort();
        const tarjetas = nombres.map((nombre) => {
            const lineas = indice.get(nombre);
            const llegadas = lineas.flatMap((l) => llegadasEnParada(l, nombre).map((x) => Object.assign({ linea: l }, x)))
                .sort((a, b) => a.minutos - b.minutos);
            const prox = llegadas[0];
            return `
            <div class="tarjeta parada">
                <h3>${esc(nombre)}</h3>
                <div class="lineas">${lineas.map((l) =>
                    `<span class="chip linea" style="--color-linea:${esc(l.color)}">${esc(l.codigo)}</span>`).join('')}</div>
                <div class="proximo">${prox ?
                    `Próximo bus: <b>${esc(aHora(prox.minutos))}</b> (${esc(enCuanto(prox.minutos))}) · línea ${esc(prox.linea.codigo)}${prox.enRuta ? ' · en camino' : ' · según horario'}` :
                    '<span class="vacio">Sin buses previstos en las próximas horas.</span>'}</div>
            </div>`;
        }).join('');
        return `
            <input class="buscador" type="search" id="buscador" placeholder="Buscar parada…" value="${esc(estado.filtro)}"
                   aria-label="Buscar parada" autocomplete="off"/>
            <p class="seccion-titulo">${nombres.length} paradas</p>
            ${tarjetas || '<p class="vacio">No se encontró ninguna parada.</p>'}`;
    }

    function vistaBuses(d) {
        if (!d.flota.length) { return '<p class="vacio">No hay buses registrados.</p>'; }
        const filas = d.flota.map((f) => `
            <li class="tarjeta">
                <div><div class="placa">Bus ${esc(f.bus)}</div>
                    <div class="sub">${esc(GPS[f.informacion_gps] || '')}${f.ultima_actualizacion ? ' · ' + esc(f.ultima_actualizacion) : ''}</div></div>
                <div style="text-align:right">${chipEstado(ESTADO_FLOTA, f.estado)}${f.ruta ? `<div class="sub">Línea ${esc(f.ruta)}</div>` : ''}</div>
            </li>`).join('');
        return `<p class="seccion-titulo">Estado de la flota</p><ul class="flota">${filas}</ul>
            <p class="nota">La información GPS se considera desactualizada tras ${esc(d.minutos_sin_senal)} min sin posiciones.</p>`;
    }

    function vistaInfo() {
        const esIOS = /iphone|ipad|ipod/i.test(navigator.userAgent);
        const instalada = window.matchMedia('(display-mode: standalone)').matches || navigator.standalone;
        let instalar = '';
        if (instalada) {
            instalar = '<p class="nota">✔ La app ya está instalada en este teléfono.</p>';
        } else if (eventoInstalar) {
            instalar = '<button type="button" class="btn" data-accion="instalar">Instalar la app en este teléfono</button>';
        } else if (esIOS) {
            instalar = '<p class="nota">En iPhone: toca <b>Compartir</b> y luego <b>Agregar a pantalla de inicio</b>.</p>';
        } else {
            instalar = '<p class="nota">En Android: menú ⋮ del navegador ▸ <b>Instalar app</b> o <b>Agregar a la pantalla principal</b>.</p>';
        }
        return `
            <div class="tarjeta">
                <h3>SGM-TB · Buses universitarios</h3>
                <p class="nota">Consulta en tiempo real de rutas, paradas, horarios y llegada estimada de los buses.
                    No necesitas cuenta. Los datos se actualizan solos cada 30 segundos.</p>
                ${instalar}
            </div>
            <div class="tarjeta">
                <h3>Cómo leer la llegada estimada</h3>
                <p class="nota"><span class="chip ok">A tiempo</span> el bus va dentro de la tolerancia del horario.<br/>
                    <span class="chip mal">Con retraso</span> el bus acumula retraso; la hora estimada ya lo incluye.<br/>
                    Si el GPS está desactualizado se muestra la hora del horario programado y un aviso.</p>
            </div>
            <div class="tarjeta">
                <h3>Privacidad</h3>
                <p class="nota">Esta app no solicita ni registra tu ubicación. Solo muestra datos públicos de operación
                    (sin conductores ni coordenadas exactas de los buses). Tus líneas favoritas se guardan solo en este teléfono.</p>
            </div>
            <p class="nota" style="text-align:center"><a class="enlace" href="/web/login">Acceso del personal</a></p>`;
    }

    function pintar() {
        const conexion = $('#estado-conexion');
        conexion.className = estado.offline ? 'sin-red' : (estado.datos ? 'en-linea' : '');
        $('#texto-conexion').textContent = estado.datos
            ? (estado.offline ? 'Sin conexión · datos de ' : 'En vivo · ') + estado.datos.actualizado
            : (estado.offline ? 'Sin conexión' : 'Cargando…');
        $('#aviso-offline').hidden = !(estado.offline && estado.datos);
        document.querySelectorAll('.tabs button').forEach((b) => b.classList.toggle('activa', b.dataset.tab === estado.tab));

        const vista = $('#vista');
        const d = estado.datos;
        if (!d) {
            vista.innerHTML = estado.offline
                ? '<div class="cargando"><p>No se pudo conectar con el servidor.</p><button type="button" class="btn" data-accion="reintentar">Reintentar</button></div>'
                : '<div class="cargando"><div class="spinner"></div><p>Consultando los buses…</p></div>';
            return;
        }
        // Conservar el foco y el cursor del buscador al repintar.
        const buscador = document.activeElement && document.activeElement.id === 'buscador';
        if (estado.tab === 'lineas') {
            vista.innerHTML = estado.linea ? vistaDetalle(d, estado.linea) : vistaLineas(d);
        } else if (estado.tab === 'paradas') {
            vista.innerHTML = vistaParadas(d);
        } else if (estado.tab === 'buses') {
            vista.innerHTML = vistaBuses(d);
        } else {
            vista.innerHTML = vistaInfo();
        }
        if (buscador) {
            const input = $('#buscador');
            input.focus();
            input.setSelectionRange(input.value.length, input.value.length);
        }
    }

    // ---------- eventos ----------
    document.querySelector('.tabs').addEventListener('click', (ev) => {
        const b = ev.target.closest('button[data-tab]');
        if (!b) { return; }
        if (estado.tab === b.dataset.tab) { estado.linea = null; }
        estado.tab = b.dataset.tab;
        history.replaceState(null, '', '#' + estado.tab);
        pintar();
        window.scrollTo(0, 0);
    });

    $('#vista').addEventListener('click', async (ev) => {
        const fav = ev.target.closest('[data-favorito]');
        if (fav) { alternarFavorito(fav.dataset.favorito); return; }
        const linea = ev.target.closest('[data-linea]');
        if (linea) {
            estado.linea = linea.dataset.linea;
            history.pushState({ linea: estado.linea }, '', '#linea-' + encodeURIComponent(estado.linea));
            pintar(); window.scrollTo(0, 0); return;
        }
        const accion = ev.target.closest('[data-accion]');
        if (!accion) { return; }
        if (accion.dataset.accion === 'volver') { history.back(); }
        if (accion.dataset.accion === 'reintentar') { cargar(); }
        if (accion.dataset.accion === 'instalar' && eventoInstalar) {
            eventoInstalar.prompt();
            await eventoInstalar.userChoice;
            eventoInstalar = null;
            pintar();
        }
    });
    $('#vista').addEventListener('keydown', (ev) => {
        if (ev.key === 'Enter' && ev.target.matches('[data-linea]')) { ev.target.click(); }
    });
    $('#vista').addEventListener('input', (ev) => {
        if (ev.target.id === 'buscador') { estado.filtro = ev.target.value; pintar(); }
    });

    window.addEventListener('popstate', () => {
        const m = /^#linea-(.+)$/.exec(location.hash);
        estado.linea = m ? decodeURIComponent(m[1]) : null;
        if (estado.linea) { estado.tab = 'lineas'; }
        pintar();
    });

    $('#btn-actualizar').addEventListener('click', cargar);
    window.addEventListener('online', cargar);
    window.addEventListener('offline', () => { estado.offline = true; pintar(); });
    document.addEventListener('visibilitychange', () => { if (!document.hidden) { cargar(); } });

    window.addEventListener('beforeinstallprompt', (ev) => {
        ev.preventDefault();
        eventoInstalar = ev;
        if (estado.tab === 'info') { pintar(); }
    });

    // ---------- arranque ----------
    const hash = location.hash.replace('#', '');
    if (['lineas', 'paradas', 'buses', 'info'].includes(hash)) { estado.tab = hash; }
    const enlaceLinea = /^linea-(.+)$/.exec(hash);
    if (enlaceLinea) { estado.linea = decodeURIComponent(enlaceLinea[1]); }

    estado.datos = leer('sgm_ultimos_datos', null);  // mostrar algo al instante mientras llega lo nuevo
    pintar();
    cargar();
    setInterval(() => { if (!document.hidden) { cargar(); } }, REFRESCO_MS);
    // Cuenta regresiva "en N min" al día sin pedir datos al servidor.
    setInterval(() => { if (!document.hidden && document.activeElement?.id !== 'buscador') { pintar(); } }, 30000);

    if ('serviceWorker' in navigator) {
        navigator.serviceWorker.register('sw.js').catch(() => { /* sin HTTPS no hay modo sin conexión */ });
    }
})();
