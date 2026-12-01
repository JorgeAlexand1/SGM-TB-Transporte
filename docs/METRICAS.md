# Reglas de Detección e Indicadores (Actividades 6 y 7)

Todo se calcula **en vivo** desde la base de datos (`transporte.calidad.dashboard.get_dashboard_data`) y con
la lógica pura de `addons/transporte_calidad/lib/reglas.py`. No hay valores estáticos: al registrar nuevos
recorridos el dashboard cambia (prueba automática `test_dashboard_se_actualiza_con_nuevos_recorridos`).

> **Resultados de la §3:** 10 recorridos de prueba **SIMULADOS** (plan de escenarios de `lib/simulador.py`), medidos
> el 28/11/2026 en la BD `transporte_dev` con el filtro «Solo simulados». Demuestran la lógica de cálculo. Los
> resultados con datos reales del teléfono se presentan **por separado** en la §5, con fecha, base y filtros.

---

## 1. Reglas de detección (A6)

Cada recorrido iniciado se evalúa al finalizar o cancelar, al llegar posiciones GPS y cada 5 min (cron).
Las incidencias se sincronizan de forma idempotente (clave: tipo + parada del viaje).

| Regla / incidencia | Condición | Severidad |
| :--- | :--- | :--- |
| Retraso en parada | `llegada_real − hora_programada > tol_retraso` | media ≤ 2·tol, alta ≤ 4·tol, crítica > 4·tol |
| Adelanto en parada | `llegada_real − hora_programada < −tol_adelanto` | baja |
| Retraso en la salida | `salida_real − salida_programada > tol_retraso` | igual que retraso |
| Retraso en la llegada | `llegada a destino − llegada_programada > tol_retraso` (solo si se llegó al destino) | igual que retraso |
| Parada omitida | parada sin llegada registrada al finalizar el viaje | alta |
| Recorrido incompleto | destino no alcanzado, o viaje cancelado después de iniciar | alta |
| Diferencia de tiempo | recorrido completo y `|real − estimada| > tol_duración %` **y** `> tol_retraso` min | media |
| Desviación de la ruta | ≥ N posiciones **consecutivas** a más de *corredor* m del trazado de referencia | media; alta si > 3·corredor |
| Pérdida de señal GPS | hueco entre reportes > *gap* min dentro de [salida real, llegada] (incluye bordes) | media; alta si > 3·gap |

**Detección de paradas (geocerca):** una parada queda *visitada* si una posición cae dentro de su
`radio_deteccion` **o** si el tramo entre dos posiciones consecutivas pasa por dentro del radio (hora interpolada
en el punto más cercano; no se interpola a través de huecos > 360 s). Ver `docs/MEJORA_CONTINUA.md`.

**Trazado de referencia:** el JSON `trazado_referencia` de la ruta (fijado desde un recorrido que cumple con
el botón «Usar como trazado de referencia»); si no existe, la polilínea que une las paradas en orden.

**Veredicto del recorrido:** *Cumple* = completo ∧ sin paradas omitidas ∧ sin desvío ∧ todas las paradas
puntuales ∧ llegada dentro de tolerancia. La pérdida de señal se registra pero no hace incumplir el viaje.

## 2. Tolerancias y justificación

| Parámetro | Valor | Justificación |
| :--- | :---: | :--- |
| Retraso tolerado | 5 min | Valor del enunciado (08:15 + 5 → 08:23 es retraso de 8 min); estándar habitual de puntualidad en transporte urbano. |
| Adelanto tolerado | 2 min | Un bus adelantado deja estudiantes en la parada; ventana OTP clásica [−2, +5]. |
| Radio de parada | 30–50 m (por parada) | Precisión típica del GPS de un teléfono (5–20 m) + longitud del bus + bahía de la parada. |
| Corredor de ruta | 150 m | Media cuadra en Ambato (~100 m) más el error GPS; con trazado de paradas recto, absorbe la curvatura de las calles. |
| Posiciones fuera seguidas | 3 | Con reportes cada 10–30 s son 30–90 s fuera: descarta saltos aislados del GPS (multipath). |
| Hueco de señal | 3 min | Con intervalo recomendado de 30 s son ≥ 6 reportes perdidos: no es ruido. |
| Diferencia de duración | 20 % y 5 min | Evita alertar en recorridos cortos por diferencias de 1–2 min. |
| Intervalo de Traccar Client | ≤ 30 s | Resultado de la mejora PDCA: con 30 s la detección de paradas es 100 % a 20 km/h. |

Todas se modifican en **Calidad ▸ Herramientas técnicas ▸ Ajustes de calidad** y se reaplican con «Guardar y reevaluar».

## 3. Indicadores (A7)

### 3.1 Métricas de transporte

| # | Indicador | Fórmula | Fuente de datos | Unidad | Resultado (simulado) | Interpretación |
| :-: | :--- | :--- | :--- | :---: | :---: | :--- |
| 1 | Cumplimiento de rutas | viajes con `cumple_ruta` / viajes evaluados × 100 | `transporte.viaje` (`cumple_ruta`, `resultado`) | % | **70,0** (7/10) | 3 viajes incumplen la ruta: parada omitida, desvío e incompleto. |
| 2 | Puntualidad | paradas puntuales / paradas visitadas × 100 (y viajes puntuales / evaluados) | `transporte.viaje.parada.puntualidad`, `transporte.viaje.puntual` | % | **80,7** (46/57) · viajes 70,0 | 11 llegadas fuera de [−2, +5] min, todas en los escenarios atrasado y congestión. |
| 3 | Retraso promedio | Σ retraso promedio por viaje / nº viajes; retraso por viaje = promedio de max(0, real − programada) en sus paradas | `transporte.viaje.retraso_promedio_min` | min | **2,24** | Por debajo de la tolerancia, aunque concentrado en 2 viajes. |
| 4 | Paradas cumplidas | paradas visitadas / paradas programadas × 100 | `transporte.viaje.paradas_atendidas`, `total_paradas_viaje` | % | **93,44** (57/61) | 4 paradas no visitadas (1 omitida + 3 del recorrido incompleto). |
| 5 | Desviación de la ruta | promedio del % de posiciones fuera del corredor por viaje; además viajes desviados y alejamiento máximo | `transporte.viaje.porcentaje_fuera_corredor`, `max_desviacion_m` | % / m | **1,38 %**, 1 viaje, máx. 448 m | Un solo viaje se salió del corredor (desvío de ~450 m). |
| 6 | Diferencia distancia estimada vs recorrida | promedio de (recorrida − estimada) / estimada × 100, solo en viajes con distancia estimada **y** recorrida > 0 | `transporte.ruta.distancia_estimada_km`, `transporte.viaje.distancia_recorrida_km` | % / km | **Sin valor** (0 de 10 viajes medibles) | Las 3 rutas DEMO de `transporte_dev` tienen distancia estimada 0 (no registrada). La regla devuelve «sin dato» en lugar de un porcentaje engañoso (`reglas._diferencia_distancia`). No se completó con valores inventados: ver §5.3. *Referencia histórica:* en la BD `transporte_universitario_gc` (19/11), con distancia estimada registrada, dio −24,7 % (−2,06 km). |
| 7 | Tiempo promedio de recorrido | Σ (llegada a destino − salida real) / viajes completos | `transporte.viaje.duracion_real_min` (y `duracion_estimada_min`) | min | **42,9** (estimado 41,1) | +4,4 % sobre lo planificado, empujado por el escenario de congestión. |
| 8 | Número y frecuencia de incidencias | conteo en el periodo; por cada 100 viajes y por día; Pareto por tipo | `transporte.incidencia` (no descartadas) | nº, nº/100 viajes, nº/día | **22**; 220/100 viajes | Pareto: *Retraso en parada* concentra el 50 %, y junto con *Parada omitida* el 68 %. |

### 3.2 Métricas de calidad del software

| # | Indicador | Fórmula | Fuente | Unidad | Resultado | Interpretación |
| :-: | :--- | :--- | :--- | :---: | :---: | :--- |
| 1 | Integridad de los registros GPS | posiciones válidas / posiciones almacenadas × 100 (+ duplicados descartados en logs) | `transporte.gps.posicion.valida`, `transporte.gps.sync.log` | % | **100** (1 941/1 941: 1 444 simuladas + 497 reales). Tras recuperar D-11 (29/11): **100** (2 800/2 800: 1 444 + 1 356) | Mide la **validez** de lo almacenado, no la **completitud** respecto de Traccar. El 28/11 se detectó que faltaban 859 posiciones reales que Traccar sí guardó (defecto D-11, §5.4): este indicador no lo reflejaba; la completitud se mide aparte (§5.4). |
| 2 | Exactitud Traccar ↔ Odoo | posiciones idénticas (lat/lon a 1e-6, fecha, velocidad) / verificadas × 100 | `verificar_exactitud_sync()` → `transporte.calidad.medicion` (tipo exactitud) | % | **100** (muestra de 150 posiciones reales, 27/11/2026 22:51 UTC). 29/11 tras D-11: **100** (1 356/1 356 reales) | Toda posición que Odoo guardó coincide con Traccar. Compara en sentido Odoo → Traccar: no detecta posiciones que existen en Traccar y nunca llegaron a Odoo (D-11). Prueba con Traccar simulado: 2 de 4 idénticas → 50 % (CP-19). |
| 3 | Tiempo de respuesta | promedio y p95 de las mediciones de dashboard, consultas, mapa y rendimiento (30 días); duración media de sincronización | `transporte.calidad.medicion.duracion_ms`, `transporte.gps.sync.log.duracion_ms` | ms | **18,5 ms** promedio, p95 29 ms (13 mediciones); sincronización 69 ms | Muy por debajo del umbral de 3 s (RNF-03). Ver `docs/PLAN_PRUEBAS.md §4`. |
| 4 | Detección correcta de incidencias | recorridos cuyo conjunto de incidencias detectadas = esperado / recorridos con escenario × 100 | `transporte.viaje.deteccion_correcta` (`incidencias_esperadas`) | % | **100** (10/10; 60/60 en 6 días con semillas distintas) | Antes de la mejora PDCA el escenario de muestreo disperso fallaba (falsa parada omitida). |

## 4. Consultas de verificación (PostgreSQL)

> **MT-03 es un promedio por recorrido (promedio de promedios), no ponderado por paradas**: cada viaje pesa lo mismo
> aunque tenga más paradas. Ejemplo: viaje A (2 paradas a 0 min) y viaje B (10 paradas a 10 min) → 5,0 min por
> recorrido; ponderado por parada sería 8,33 min. Verificado contra el dashboard el 26/11/2026 (MT-01/02/04/07/08 iguales
> a SQL; MT-03 y MT-05 iguales tras aplicar COALESCE).

```sql
-- 1. Cumplimiento de rutas y 3. retraso promedio (viajes evaluados de un periodo)
SELECT count(*) FILTER (WHERE cumple_ruta) * 100.0 / count(*) AS cumplimiento_pct,
       -- El ORM lee NULL como 0,0: COALESCE reproduce exactamente el dashboard (H-M01)
       avg(COALESCE(retraso_promedio_min, 0)) FILTER (WHERE paradas_atendidas > 0) AS retraso_promedio_min,
       avg(COALESCE(porcentaje_fuera_corredor, 0)) FILTER (WHERE tiene_gps AND cantidad_posiciones > 0) AS desviacion_pct,
       count(*) FILTER (WHERE puntual) * 100.0 / count(*) AS viajes_puntuales_pct
FROM transporte_viaje
WHERE resultado IN ('cumple','incumple') AND fecha_viaje BETWEEN '2026-11-19' AND '2026-11-19';

-- 2. Puntualidad y 4. paradas cumplidas
SELECT sum(paradas_puntuales) * 100.0 / sum(paradas_atendidas) AS puntualidad_pct,
       sum(paradas_atendidas) * 100.0 / sum(total_paradas_viaje) AS paradas_cumplidas_pct
FROM transporte_viaje WHERE resultado IN ('cumple','incumple');

-- Retraso de cada parada (ejemplo 08:15 -> 08:23 = 8 min)
SELECT v.name, p.secuencia, p.hora_planificada, p.hora_llegada_real, p.retraso_min, p.puntualidad
FROM transporte_viaje_parada p JOIN transporte_viaje v ON v.id = p.viaje_id ORDER BY v.name, p.secuencia;

-- 8. Pareto de incidencias
SELECT tipo, count(*) n, round(100.0 * sum(count(*)) OVER (ORDER BY count(*) DESC, tipo)
       / sum(count(*)) OVER (), 2) AS pct_acumulado
FROM transporte_incidencia WHERE estado <> 'descartada' GROUP BY tipo ORDER BY n DESC;

-- SW 1. Integridad GPS
SELECT count(*) FILTER (WHERE valida) * 100.0 / count(*) AS integridad_pct, count(*) total,
       count(*) FILTER (WHERE simulado) simuladas FROM transporte_gps_posicion;

-- SW 4. Detección correcta
SELECT deteccion_correcta, count(*) FROM transporte_viaje
WHERE deteccion_correcta IN ('correcta','incorrecta') GROUP BY 1;
```

Ejecutar con: `docker exec -it odoo16_db psql -U odoo -d transporte_universitario_gc`.

## 5. Resultados verificados (28/11/2026)

**Medición:** BD `transporte_dev`, periodo 01/11/2026–30/11/2026, sin filtro de ruta ni de bus. Se llamó a
`transporte.calidad.dashboard.get_dashboard_data` desde `odoo shell` con *rollback* (no escribe) y se repitió cada
cálculo con SQL directo sobre las tablas (consultas de la §4 con `fecha_viaje BETWEEN '2026-11-01' AND '2026-11-30'`).
Los 8 indicadores de transporte coinciden entre dashboard y SQL. Salida completa: `backups/kpis_2026-11-28.txt` (no versionado).

### 5.1 Indicadores de transporte por origen de los datos

| # | Indicador | Simulados (10 viajes) | Reales (2 viajes) | Todos (12) |
| :-: | :-- | :-: | :-: | :-: |
| 1 | Cumplimiento de rutas | 70,0 % | 50,0 % | 66,67 % |
| 2 | Puntualidad (paradas / viajes) | 80,7 % / 70,0 % | 12,5 % / 0 % | 72,31 % / 58,33 % |
| 3 | Retraso promedio | 2,24 min | 411,6 min | 70,47 min |
| 4 | Paradas cumplidas | 93,44 % | 61,54 % | 87,84 % |
| 5 | Desviación de la ruta | 1,38 % (máx. 448 m) | 0 % | 1,15 % |
| 6 | Diferencia de distancia | sin valor | −93,8 % (1 viaje) | −93,8 % (1 viaje) |
| 7 | Tiempo promedio de recorrido | 42,94 min | 2,1 min | 38,86 min |
| 8 | Incidencias | 22 | 16 | 38 (3,17 por viaje; 1,27 por día) |

**Los valores «reales» no representan el servicio.** Los dos recorridos no simulados son pruebas funcionales:

| Recorrido | Qué es | Por qué no es un recorrido de servicio |
| :-- | :-- | :-- |
| VJ/2026/00001 (14/11) | Primera prueba de integración | Sus 5 posiciones se enviaron con `curl` (hallazgo H-C02 de la auditoría del 26/11), no desde el teléfono. Salida real 13 h después de la programada (805,7 min de retraso medio). Fue cancelado. |
| VJ/2026/00080 (27/11, ruta `l-p-01`) | Prueba del marcado manual de paradas | Las 6 llegadas tienen `metodo_registro = manual` y se marcaron en 1,5 min. Solo 3 posiciones GPS y 0,263 km recorridos frente a 4,236 km estimados: de ahí el −93,8 % del indicador 6. |

No se modificaron ni reclasificaron estos registros. Para la defensa se deben presentar los indicadores con el filtro
«Solo simulados» (lógica) y, por separado, los recorridos reales completos que el equipo registre con
`docs/GUIA_TRABAJO_CAMPO.md`.

### 5.2 Indicadores de calidad del software

| # | Indicador | Resultado | Base |
| :-: | :-- | :-: | :-- |
| 1 | Integridad GPS | 100 % | 1 941 posiciones almacenadas (1 444 simuladas, 497 reales); 1 724 duplicados descartados en las 1 219 sincronizaciones del periodo |
| 2 | Exactitud Traccar ↔ Odoo | 100 % | Última medición: 27/11/2026 22:51 UTC, 150 posiciones reales; 99,67 % de sincronizaciones sin error (4 fallos el 26/11 por Traccar inaccesible, recuperados por el cron) |
| 3 | Tiempo de respuesta | 18,5 ms (p95 29 ms) | 13 mediciones de los últimos 30 días |
| 4 | Detección correcta de incidencias | 100 % (10/10) | Recorridos con escenario esperado (solo simulados) |

**Tras aplicar D-11 en `transporte_dev` (29/11/2026).** Los 12 valores de §5.1 y §5.2, con el mismo periodo (01–30/11)
y las mismas poblaciones (todos 12, reales 2, simulados 10 recorridos evaluados), son **idénticos** antes y después de
recuperar las 859 posiciones (§5.4). Solo cambian bases de cálculo: la integridad se mide ahora sobre 2 800 posiciones
y la última exactitud registrada verificó las 1 356 posiciones reales (ambas siguen en 100 %).

Los 12 valores con «Solo simulados» son **idénticos** a la línea base tomada antes de desmarcar los 5 autos de Flota
como buses (27/11, `backups/kpis_antes.txt`): la simplificación no alteró ningún cálculo. Las diferencias en «Todos» y
«Reales» se deben a VJ/2026/00080, evaluado después de esa línea base.

### 5.3 Investigación del indicador 6 (diferencia de distancias) sin valor

| Comprobación | Resultado |
| :-- | :-- |
| ¿Hay recorrido GPS? | Sí: los 10 simulados tienen entre 2,3 y 8,0 km recorridos |
| ¿La ruta tiene distancia estimada? | **No**: DEMO-RUT-01/02/03 tienen `distancia_estimada_km = 0`. Solo la ruta de prueba `l-p-01` tiene 4,236 km |
| ¿Qué hace la regla? | `reglas._diferencia_distancia` devuelve `None` si la estimada o la recorrida es 0, y el dashboard excluye esos viajes del promedio (`transporte_calidad_dashboard._fila_kpi`) |
| Conclusión | El cálculo es correcto; falta el **dato de entrada**. No es un defecto del cálculo |

**Acción (no ejecutada, requiere decisión del equipo):** registrar en cada ruta la distancia **vial** medida (por
ejemplo, la de un recorrido real completo o la de un mapa) y pulsar «Reevaluar» en sus recorridos. El botón
«Sugerir por paradas» calcula la suma de tramos rectos entre paradas: es una **cota inferior**, no la distancia vial,
y su uso se debe declarar como aproximación. No se rellenó ningún valor en `transporte_dev`.

### 5.4 Completitud de la sincronización Traccar → Odoo (defecto D-11)

Comparación del 28/11/2026 entre `GET /api/positions` de Traccar (01–30/11) y `transporte_gps_posicion` (no simuladas),
por identificador de posición de Traccar. Evidencia: `docs/evidencias/d11_completitud_sync_20261128.csv`.

| Dispositivo Traccar → bus | En Traccar | En Odoo | Faltan | Completitud |
| :-- | :-: | :-: | :-: | :-: |
| 1 → TB-DEMO-01 | 506 | 71 | 435 | 14,0 % |
| 2 → TB-DEMO-02 | 159 | 159 | 0 | 100 % |
| 3 → TB-DEMO-03 | 691 | 267 | 424 | 38,6 % |

Las 859 posiciones que faltan tienen hora GPS (`fixTime`) del 24 al 26/11, pero Traccar las **recibió** el 27/11 entre
21:27 y 21:33 UTC: el teléfono las tenía guardadas y las envió al recuperar la conexión con una URL de túnel nueva.
Odoo pide a Traccar las posiciones por hora GPS a partir de la última que ya tiene menos 1 minuto (o de las últimas 24 h
si el bus no tiene ninguna), así que una posición que llega **tarde** con hora GPS antigua queda fuera de la ventana y no
se importa nunca. Análisis y plan en `docs/MEJORA_CONTINUA.md §9.4`.

Consecuencia para los indicadores: la integridad (100 %) y la exactitud (100 %) son correctas para lo que miden, pero
ninguno de los dos mide la completitud. Se propone como indicador complementario
**completitud = posiciones de Traccar presentes en Odoo / posiciones en Traccar × 100** (medido aquí con un script;
no está implementado en el dashboard).

**Corrección (28/11/2026, `MEJORA_CONTINUA.md` §13).** Conciliación horaria por ventanas con ids definitivos y
medición complementaria **Completitud Traccar → Odoo** (menú *Calidad ▸ Medir completitud Traccar* y panel aparte en
la pestaña Software del dashboard; no sustituye a los 12 indicadores). En la copia independiente `sgmtb_recuperacion`
la recuperación histórica llevó la completitud de 36,65 % a **100 %** (1 356/1 356), con 0 duplicados, exactitud 100 %
sobre las 1 356 posiciones y los 12 indicadores sin cambios.

**Aplicación en la base principal `transporte_dev` (29/11/2026).** Medición por **id definitivo** de Traccar, con los
mismos dispositivos (1, 2 y 3, asociados a TB-DEMO-01/02/03) y el mismo periodo (01/11/2026 hasta el momento de la
medición, tramos de 24 h). El dispositivo 4 no está asociado a ningún bus y nunca reportó: queda fuera del alcance.
Evidencia: `docs/evidencias/d11_aplicacion_transporte_dev_20261129.txt`.

| Dispositivo Traccar → bus | En Traccar | En Odoo antes | Faltaban | En Odoo después | Completitud antes → después |
| :-- | :-: | :-: | :-: | :-: | :-: |
| 1 → TB-DEMO-01 | 506 | 71 | 435 | 506 | 14,03 % → **100 %** |
| 2 → TB-DEMO-02 | 159 | 159 | 0 | 159 | 100 % → **100 %** |
| 3 → TB-DEMO-03 | 691 | 267 | 424 | 691 | 38,64 % → **100 %** |
| **Total** | **1 356** | **497** | **859** | **1 356** | **36,65 % → 100 %** |

Las 859 importadas son exactamente los ids que faltaban en la línea base, coinciden 859/859 con Traccar (dispositivo,
hora GPS original, coordenadas y velocidad), no generaron duplicados, no se asociaron a ningún recorrido y no cambiaron
la última ubicación de ningún bus. La medición oficial del sistema (*Calidad ▸ Medir completitud Traccar*, 45 días)
registró 100 % (1 356/1 356). Alcance: las 1 356 posiciones reales de Traccar son un subconjunto de las 2 800 de Odoo;
las otras 1 444 son posiciones simuladas (ids negativos) que no provienen de Traccar y no entran en esta medición.
Criterio de aceptación de PB-03 (≥ 99 %): **cumplido** en la base principal.

### 5.5 Efecto de la finalización automática por GPS en los indicadores (29/11/2026)

**No cambia ninguna fórmula ni ninguna fuente de los 12 indicadores.** Cambia la procedencia de un dato de entrada en
los recorridos **nuevos** que se cierren solos: la llegada real (`hora_llegada_real`) pasa a ser la hora GPS de llegada
a la última parada, en vez de la hora en que el administrador pulsa *Finalizar recorrido*.

| Indicador | Efecto esperado |
| :-- | :-- |
| Puntualidad de recorridos, retraso promedio, tiempo promedio (duración) | Más fieles a la operación: ya no incluyen la demora entre la llegada física y el clic del administrador |
| Cumplimiento de rutas, paradas cumplidas, puntualidad por parada, desviación, incidencias | Sin cambio de cálculo: las paradas intermedias omitidas se conservan y se evalúan igual (CP-43) |
| Integridad, exactitud, detección correcta | Sin cambio |

- La evaluación es la misma que con la finalización manual (CP-48: mismo resultado, retrasos, duración, paradas e
  incidencias con la misma hora de llegada).
- Los recorridos históricos de `transporte_dev` **no se modifican ni se reevalúan**: su campo
  `metodo_finalizacion` queda vacío. Al desplegar, los 12 valores de §5.1 y §5.2 deben seguir siendo idénticos
  (verificación del procedimiento de `GUIA_LEVANTAR_APLICACION.md` §7).
- `metodo_finalizacion` (Manual / Automática GPS) permite, más adelante, comparar ambos grupos. Aún no hay recorridos
  reales finalizados por GPS: no se reporta ningún valor medido de este efecto.


### 5.6 Recorrido real VJ/2026/00083 — prueba-erick (29/11/2026)

> Actualización 29/11/2026 — recorrido real con finalización automática por GPS.

**Datos verificados en `transporte_dev` a las 13:11 ECT:**

| Campo | Valor |
| :-- | :-- |
| Viaje | VJ/2026/00083 |
| Ruta | prueba-erick |
| Bus | Bus - Erick |
| Estado | completed |
| Simulado | false (recorrido real) |
| Inicio real | 2026-11-29 11:30:40 ECT (16:30:40 UTC) |
| Llegada real | 2026-11-29 11:53:24 ECT (16:53:24 UTC) |
| Duración | 22,7 min (22 min 44 s) |
| Paradas | 3 de 4 atendidas |
| Parada omitida | Río Cutuchi-UTA (secuencia 2) |
| Método finalización | **gps** (automática al llegar a Estadio de Huachi) |
| Resultado | **INCUMPLE** |
| Incidencias | 4 automáticas (perdida_senal, adelanto_parada, parada_omitida, diferencia_tiempo) |
| Posiciones GPS | 20 posiciones reales asociadas |

**Efecto medido en el dashboard de `transporte_dev` (29/11/2026, período 01–30/11/2026):**

> Poblaciones evaluadas por el dashboard: **Todos = 13** (10 simulados + 3 no simulados: `VJ/2026/00001` cancelado con salida, `VJ/2026/00080` manual y `VJ/2026/00083` GPS), **Solo reales = 3**, **Solo simulados = 10**. Total de recorridos completados: **12** (10 simulados + 2 reales). Incidencias totales: **42** (22 simuladas + 20 en los 3 evaluados no simulados).

| # | Indicador | Solo simulados (10) | Solo reales (3) | Todos (13) |
| :-: | :-- | :-: | :-: | :-: |
| 1 | Cumplimiento de rutas (`cumple_ruta`) | **70,0 %** (7/10) | **33,33 %** (1/3) | **61,54 %** (8/13) |
| 2 | Puntualidad (paradas / viajes) | **80,7 %** (46/57) · 70,0 % | **27,27 %** (3/11) · 0,0 % | **72,06 %** (49/68) · 53,85 % |
| 3 | Retraso promedio | **2,24 min** | **274,77 min** (arrastrado por `VJ/00001` curl) | **65,13 min** |
| 4 | Paradas cumplidas | **93,44 %** (57/61) | **64,71 %** (11/17) | **87,18 %** (68/78) |
| 5 | Desviación de la ruta | **1,38 %** (1 viaje, máx. 448,1 m) | **11,67 %** (0 viajes, máx. 101,2 m) | **3,75 %** (1 viaje, máx. 448,1 m) |
| 6 | Diferencia de distancia | *Sin valor* (0/10) | **−44,7 %** (−1,95 km, 2 viajes) | **−44,7 %** (−1,95 km, 2 viajes) |
| 7 | Tiempo promedio | **42,94 min** (est. 41,11) | **12,40 min** (est. 37,50, 2 viajes) | **37,39 min** (est. 40,45, 11 viajes) |
| 8 | Incidencias totales | **22** (220/100 viajes) | **20** (666,67/100 viajes) | **42** (323,08/100 viajes) |

**Indicadores de calidad del software en `transporte_dev` (29/11/2026):**
- **Integridad GPS:** **100,0 %** (`2 980 / 2 980` en Todos; `1 536 / 1 536` reales; `1 444 / 1 444` simulados; `4 698` duplicados descartados de `5 382` traídas).
- **Exactitud Traccar ↔ Odoo:** **100,0 %** (`1 356 / 1 356` posiciones reales verificadas, última medición `2026-11-29 12:28:53 UTC`; `99,84 %` de `2 518` sincronizaciones sin error).
- **Tiempo de respuesta:** **21,07 ms** promedio, **p95 = 44 ms** (`15` mediciones); duración media de sincronización `61,56 ms`.
- **Detección correcta de incidencias:** **100,0 %** (`10 / 10` en simulados; `N/A` `0/0` en reales por no tener escenario predefinido).
- *(Complementario)* **Completitud Traccar → Odoo:** **100,0 %** (`1 356 / 1 356` en 45 días, `2026-11-29 12:28:52 UTC`).

Los 12 indicadores con «Solo simulados» son **idénticos** a los reportados en §5.1 y §5.2. Esta sección añade el contexto del nuevo recorrido real sin modificar las mediciones históricas.

**Nota de contexto operativo:** El teléfono actuó como dispositivo GPS asociado al vehículo de prueba (`Bus - Erick`) durante un desplazamiento a pie; no se presenta como un viaje en autobús comercial. Se conserva también `VJ/2026/00080` («Jorge-prueba 1», 27/11, marcado manual de paradas) como evidencia física previa.

**Qué acredita VJ/2026/00083:**
- ✅ Integración real Odoo–Traccar–Cloudflare (GPS real, no simulado)
- ✅ Finalización automática por GPS (RF-23): `metodo_finalizacion = 'gps'`
- ✅ Detección automática de parada omitida (RF-12): Río Cutuchi-UTA → incidencia `parada_omitida`
- ✅ Detección de pérdida de señal GPS (RF-15): 11,4 min de hueco → incidencia `perdida_senal`
- ✅ Veredicto INCUMPLE automático (RF-16)
- ✅ Recorrido real con resultado INCUMPLIMIENTO documentado para la defensa

Evidencias en `docs/evidencias/`: `recorrido_vj2026_00083_20261129.txt`, `vj2026_00083_formulario_20261129.png`, `vj2026_00083_en_vivo_20261129.png`, `vj2026_00083_traccar_20261129.png`, `vj2026_00083_ajustes_finalizacion_20261129.png`. *(Faltan como archivos independientes: captura del mapa GPS del recorrido, pestaña Evaluación de calidad, lista de 4 incidencias e informe PDF).*
