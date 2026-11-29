# Verificación de cumplimiento del enunciado (Proyecto Final Integrador)

Contrastado el 22/11/2026 contra `proyectoFinal_GC.pdf` (10 actividades, restricción del §5, resultado esperado
del §6, entregables del §7, defensa del §8 y rúbrica de 100 puntos), con el sistema corriendo en la PC servidor.

> **Actualización del 28/11/2026.** Tras el trabajo de campo del 26–27/11 y la simplificación funcional, el estado
> detallado por exigencia (requisito → código → prueba → evidencia) está en [`TRAZABILIDAD.md`](TRAZABILIDAD.md).
> Este documento conserva el resumen por entregable y rúbrica, corregido con los datos del 28/11.

**Leyenda:** ✅ cumplido y comprobado · 🟡 cumplido con datos simulados, falta el dato real del teléfono ·
⛔ pendiente (requiere salir con el teléfono).

## 1. Resumen

| Estado | Qué |
| :-: | :--- |
| ✅ | Software, documentación, pruebas (29/11: 175 pytest, 165 Odoo, 7 interfaz, 3 en vivo), SonarQube (28/11), ISO 25010, mejora continua (6 análisis) |
| ✅ | **Perfiles simplificados (29/11)**: el administrador opera en Odoo; el conductor solo usa Traccar Client (sin cuenta); el recorrido se **finaliza solo** al llegar a la última parada (hora GPS); estudiantes consultan buses y horarios **sin cuenta** en `/transporte/consulta` (solo lectura, red local). Probado en BD desechable y **desplegado en `transporte_dev` el 29/11** (finalización automática desactivada hasta la prueba física supervisada) |
| ✅ | **Posiciones reales del teléfono por el túnel**: 1 356 en Odoo tras D-11 (497 antes), exactitud 100 % sobre 150 (27/11) y sobre 1 356 (29/11) |
| 🟡 | Los 10 recorridos documentados son **simulados**; los 2 no simulados son pruebas funcionales (`METRICAS.md` §5.1) |
| ⛔ | **Un recorrido real completo** (programado e iniciado en Odoo) que cumpla y otro que incumpla; captura de datos móviles |
| ✅ | **D-11**: las 859 posiciones reales que Traccar recibió atrasadas se recuperaron en `transporte_dev` el 29/11 (completitud 100 %, 0 duplicados, KPI sin cambios; `MEJORA_CONTINUA.md` §13.5.1) |

Ya hay posiciones reales del teléfono en Odoo. Lo que falta para la defensa es un recorrido real completo evaluado
por GPS (D-11 ya está corregido y aplicado en la base principal).

## 2. Actividad por actividad

| Act. | Qué pide el enunciado | Estado | Evidencia / dónde verlo |
| :-: | :--- | :-: | :--- |
| 1 | Requisitos funcionales y no funcionales con criterios de aceptación; mínimo: vehículos, rutas, paradas y horarios, GPS, históricos, retrasos y desviaciones, incidencias, métricas, mapas, seguridad/integridad/rendimiento | ✅ | `REQUISITOS.md`: 22 RF + 12 RNF con criterios de aceptación |
| 2 | Odoo 16 + **Fleet**; Traccar Server; Traccar Client; Cloudflare Tunnel; validar protocolo HTTP/HTTPS; datos móviles, no solo Wi-Fi | ✅ / 🟡 | Odoo 16 y Fleet instalados; Traccar 6.x en Docker; túnel probado el 22/11: una posición enviada por la URL pública `https://…trycloudflare.com` dio HTTP 200 (protocolo OsmAnd sobre HTTPS). 26–27/11: Traccar recibió peticiones de Traccar Client por 4 URL de túnel (cortes analizados en `MEJORA_CONTINUA.md` §9). **Falta** la captura del teléfono en datos móviles (`GUIA_CLIENTE_CELULAR.md` §7) |
| 3 | Asociar dispositivo↔vehículo; última posición; fecha/hora; historial; recorridos; registrar en Odoo; mapa; sin duplicados; detectar datos desactualizados | ✅ / ❌ | Campo *ID de dispositivo Traccar* en el bus (ambos buses vinculados); cron cada minuto; log de sincronización con duplicados descartados; estado «sin señal»; mapas Leaflet. Prueba en vivo contra Traccar real: exactitud 100 % (CP-24). Con el teléfono: 497 posiciones reales y exactitud 100 % (27/11); completitud insuficiente por D-11 (CP-36), corregida: 1 356/1 356 = 100 % en `transporte_dev` el 29/11 (CP-41) |
| 4 | ≥ 2 vehículos, ≥ 3 rutas, ≥ 4 puntos de control por ruta, horarios, asociación vehículo–ruta–dispositivo; un mismo bus en varias rutas/horarios | ✅ | 2 buses con GPS (TB-DEMO-01/02); 3 rutas con 7, 6 y 5 paradas; viajes con fecha y hora; cada bus simulado hizo las 3 rutas en horarios distintos (TB-DEMO-01: 3 rutas, TB-DEMO-02: 3 rutas) |
| 5 | Conservar vehículo/ruta, fecha, coordenadas, velocidad, hora programada y real de inicio y llegada, distancia estimada y recorrida, paradas visitadas, incidencias; **≥ 10 recorridos documentados**, normales e incumplimientos | 🟡 / ⛔ | 10 recorridos **SIMULADOS** (puntual, atrasado, parada omitida, desvío, incompleto, congestión…) con todos esos campos; marcados SIMULADO. Los recorridos reales siguen pendientes (`GUIA_TRABAJO_CAMPO.md` §6) |
| 6 | Reglas: retraso, punto de control, desvío, incompleto, tiempo estimado vs real, pérdida de señal; tolerancias definidas y justificadas; radio de proximidad; corredor de referencia | ✅ | `METRICAS.md` §2; ejemplo del enunciado 08:15 + 5 min, llegada 08:23 = 8 min de retraso (CP-05); 31 incidencias generadas en la BD actual |
| 7 | 8 métricas de transporte + 4 de calidad del software, con fórmula, fuente, unidad, resultado e interpretación; calculadas, no estáticas | ✅ | `METRICAS.md` §3 y consultas SQL §4; dashboard con botón *Fórmulas*. La **exactitud Traccar↔Odoo con datos reales** se mide con *Verificar exactitud Traccar* tras los recorridos reales |
| 8 | Dashboard en Odoo (alternativa A): ubicación, rutas, historial, cumplimiento, puntualidad, retrasos, distancias, incidencias, comparaciones por ruta y período; se actualiza con nuevos recorridos | ✅ | *Calidad del Servicio ▸ Dashboard* (5 pestañas), *Mapa de rutas*, pantalla *Inicio* y *En vivo*; prueba CP-22 (Inicio = registros). Se eligió Odoo, no Power BI |
| 9 | Caja negra, caja blanca, integración, rendimiento, automatizadas (pytest), SonarQube, ISO 25010; ≥ 10 casos documentados | ✅ | 27 casos en `PLAN_PRUEBAS.md`; ejecución del 22/11: pytest OK, 102 Odoo, rendimiento máx. ~350 ms, 7 UI, 2 en vivo; `CALIDAD_SOFTWARE.md` y `docs/evidencias/sonarqube_*.json` (Quality Gate aprobado, 0 bugs, 0 vulnerabilidades) |
| 10 | Problema relevante + Ishikawa, Pareto y PDCA con comparación antes/después | ✅ | `MEJORA_CONTINUA.md`: geocerca por tramo (detección correcta 90 % → 100 %, `pdca_deteccion_paradas.csv`) y refactor (complejidad 46 → ≤ 15) |

### 2.1 Mínimos de la Actividad 4 en la base real (`transporte_dev`, 22/11/2026)

| Mínimo | Requerido | Encontrado |
| :--- | :-: | :--- |
| Vehículos con dispositivo GPS | 2 | 3 al 28/11 (TB-DEMO-01 → 1, TB-DEMO-02 → 2, TB-DEMO-03 → 3); TB-DEMO-04 sin dispositivo. Los 5 autos de demostración de Flota ya no son buses |
| Rutas | 3 | 3 (DEMO-RUT-01, -02, -03) |
| Puntos de control por ruta | 4 | 7, 6 y 5 |
| Recorridos | 10 | 10 simulados + 2 no simulados (pruebas funcionales, `METRICAS.md` §5.1) |
| Incidencias detectadas | — | 38 automáticas al 28/11 (22 de simulados, 16 de las pruebas funcionales) |

## 3. Restricción del §5 y preguntas del §6

| Exigencia | Estado | Cómo se cumple |
| :--- | :-: | :--- |
| No solo instalar y mostrar un vehículo en un mapa | ✅ | Múltiples rutas, historial, evaluación automática y métricas verificables |
| Sin dashboards estáticos | ✅ | Los KPIs se calculan de los registros (CP-11, CP-22); cambian al registrar un viaje |
| Sin datos ficticios presentados como reales | ✅ | Todo lo simulado lleva `simulado = True`, cinta SIMULADO, filtro «Solo reales/simulados» y aviso en Inicio. Las rutas `DEMO-*` tienen nombres de demostración |
| Métricas comprobables | ✅ | Consultas SQL en `METRICAS.md` §4 |

Las 10 preguntas del §6 y dónde responderlas están en `GUIA_DEMOSTRACION.md` §3 (dónde está el bus, ruta,
paradas visitadas, horario, retraso, desvío, nº de recorridos, % cumplido, incidencias frecuentes, confiabilidad
y mejoras).

## 4. Entregables del §7

| # | Entregable | Estado | Archivo |
| :-: | :--- | :-: | :--- |
| 1 | Análisis y requisitos | ✅ | `REQUISITOS.md` |
| 2 | Arquitectura y modelo de datos | ✅ | `ARQUITECTURA.md` (módulos y ERD) |
| 3 | Odoo 16 integrado con Traccar | ✅ | `addons/transporte_gps_traccar` |
| 4 | Conectividad externa funcional | ✅ / ⛔ | Túnel verificado; falta evidencia desde datos móviles (`GUIA_CLOUDFLARE.md`) |
| 5 | Módulo para administrar rutas | ✅ | `addons/transporte_core` |
| 6 | Historial de recorridos y datos GPS | ✅ / ⛔ | 10 simulados; reales pendientes |
| 7 | Indicadores y dashboard en Odoo | ✅ | `addons/transporte_calidad`, `transporte_ui` |
| 8 | Matriz y evidencias de pruebas | ✅ | `PLAN_PRUEBAS.md`, `backups/*.log` (se regeneran con `ejecutar_pruebas.sh`) |
| 9 | Análisis SonarQube | ✅ | `docs/evidencias/sonarqube_20261120*.json`, `sonar-project.properties` |
| 10 | Informe de mejora continua y código fuente | ✅ | `MEJORA_CONTINUA.md`, repositorio |

## 5. Defensa (§8)

| Se verificará | Estado |
| :--- | :-: |
| Registro del vehículo, asignación de ruta, consulta de posiciones, historial e indicadores | ✅ (guion en `GUIA_DEMOSTRACION.md`) |
| Demostrar con información GPS obtenida mediante **Traccar Client** | ⛔ pendiente de recorrido real |
| Un caso de cumplimiento y uno de incumplimiento, con sus reglas | ✅ simulado · ⛔ real |
| Diseño, resultados de calidad y mejoras | ✅ presentación de 15 diapositivas en `docs/presentacion/` |

## 6. Rúbrica (100 puntos)

| # | Criterio | Pts | Estado | Qué lo respalda / qué falta |
| :-: | :--- | :-: | :-: | :--- |
| 1 | Análisis y requisitos | 10 | ✅ | `REQUISITOS.md` |
| 2 | Arquitectura e infraestructura | 10 | 🟡 | Funciona con el teléfono por el túnel; la Quick Tunnel se pierde si el servidor se suspende (caso B); falta la captura de datos móviles |
| 3 | Integración Odoo–Traccar | 15 | ✅ | Posiciones reales con exactitud 100 % y completitud 100 % tras corregir y aplicar D-11 (29/11) |
| 4 | Rutas, paradas y recorridos | 10 | ✅ | §2.1 |
| 5 | Historial e incidencias | 10 | ✅ | 31 incidencias automáticas sobre 10 recorridos |
| 6 | Métricas y dashboard | 15 | ✅ | 12 indicadores con fórmula y consultas |
| 7 | Pruebas | 10 | ✅ | 27 casos + ejecución completa |
| 8 | Calidad (ISO 25010 + SonarQube) | 10 | ✅ | `CALIDAD_SOFTWARE.md` |
| 9 | Mejora continua | 5 | ✅ | Ishikawa, Pareto y PDCA con antes/después; casos reales A y B (§8–§9) |
| 10 | Presentación y defensa | 5 | 🟡 | Presentación lista; las capturas son simuladas y la demo en vivo necesita el teléfono |

## 7. Lo que falta para cerrar (en orden)

> Lista vigente al 28/11/2026: `TRAZABILIDAD.md` §5. La lista original del 22/11 se conserva abajo como referencia:
> los pasos 1, 2 (parcial) y 4 ya se hicieron; el 6 no se ejecutó (no se alteran registros históricos: se documentan
> como pruebas funcionales).


1. Levantar el túnel y configurar el teléfono ([`GUIA_CLIENTE_CELULAR.md`](GUIA_CLIENTE_CELULAR.md)).
2. Probar conectividad **con Wi-Fi apagado** y tomar las capturas A2-04, A2-05 y A3.
3. Crear 3 rutas reales con 4 paradas (`GUIA_TRABAJO_CAMPO.md` §5) y hacer **≥ 10 recorridos reales** (puntual,
   atrasado, parada omitida, desvío, incompleto y pérdida de señal), documentándolos.
4. Ejecutar *Verificar exactitud Traccar* con esos datos y anotar el resultado en `METRICAS.md` §3.2 (fila 2).
5. Reemplazar las capturas simuladas de `docs/presentacion/` por las reales y regenerar el PDF.
6. Borrar las posiciones «reales» de prueba (curl) antes de la defensa para que «Solo reales» muestre solo el
   teléfono.
7. Mejora sugerida a partir de los datos reales: ajustar la distancia estimada de cada ruta (la métrica 6 sale
   −24,7 % con datos simulados porque estos siguen la recta entre paradas).


## 8. Actualización 29/11/2026 — Recorrido real VJ/2026/00083

**Recorrido físico realizado el 29/11/2026, 11:30–11:53 ECT (ruta `prueba-erick`).**

### Resumen de resultados verificados en `transporte_dev`

| Dato | Valor |
| :-- | :-- |
| Viaje | VJ/2026/00083 (id=79) |
| Inicio real | 11:30:40 ECT |
| Llegada real | 11:53:24 ECT |
| Duración | 22 min 44 s |
| Finalización | **Automática por GPS** (`metodo_finalizacion = 'gps'`) ← RF-23 acreditado |
| Paradas visitadas | 3 de 4 (Presidencial ✅, Río Cutuchi-UTA ❌, Av. Cervantes ✅, Estadio de Huachi ✅) |
| Resultado | **INCUMPLE** (parada omitida detectada automáticamente) |
| Incidencias | 4: perdida_senal (11,4 min), adelanto_parada (−6,6 min), parada_omitida, diferencia_tiempo |
| Posiciones GPS | 20 reales (Traccar Client → Cloudflare Tunnel → Odoo) |

### Qué acredita para los criterios de la rúbrica

| Criterio | Estado | Nota |
| :-- | :-: | :-- |
| Act. 2 — Traccar Client + datos móviles/WiFi | ✅ | GPS real por túnel Cloudflare (cloudflared_gps Up durante el recorrido) |
| Act. 3 — Integración Odoo–Traccar | ✅ | 20 posiciones reales, exactitud 100 %, completitud 100 % (D-11 ya aplicado) |
| Act. 5 — ≥ 10 recorridos documentados | 🟡 | 12 completados (10 simulados + 2 reales); ambos reales con resultado INCUMPLE |
| Act. 6 — Detección de reglas: parada omitida, pérdida señal | ✅ | 2 de las 9 reglas activadas en este recorrido real |
| Def. — Finalización automática por GPS | ✅ | Primer recorrido real con `metodo_finalizacion = 'gps'` en `transporte_dev` |
| Def. — Caso INCUMPLE para la defensa | ✅ | VJ/2026/00083 es el caso real de incumplimiento |
| Def. — Caso CUMPLE para la defensa | ⛔ | Sigue pendiente: ningún recorrido real ha cumplido todas las paradas |

### Recorridos no simulados en `transporte_dev` (actualizado 29/11)

| Viaje | Estado | Resultado | Notas |
| :-- | :-- | :-- | :-- |
| VJ/2026/00001 | cancelled | incumple | Prueba funcional con curl; no válido como evidencia de campo |
| VJ/2026/00002 | draft | sin_evaluar | Sin completar |
| VJ/2026/00078 | scheduled | sin_evaluar | Programado, sin iniciar |
| VJ/2026/00080 | completed | incumple | Jorge-prueba 1 (27/11); marcado manual de paradas |
| **VJ/2026/00083** | **completed** | **incumple** | **Erick, 29/11; finalización GPS automática; evidencia principal** |

### Evidencias organizadas en `docs/evidencias/` para `VJ/2026/00083`
- ✅ Resumen verificado en BD: `recorrido_vj2026_00083_20261129.txt`
- ✅ Captura del formulario completado: `vj2026_00083_formulario_20261129.png`
- ✅ Captura de Buses en vivo: `vj2026_00083_en_vivo_20261129.png`
- ✅ Captura de Traccar Server en línea: `vj2026_00083_traccar_20261129.png`
- ✅ Captura de Ajustes (finalización automática activada): `vj2026_00083_ajustes_finalizacion_20261129.png`
- ⛔ Faltan como archivos exportados: captura del mapa GPS del recorrido, pestaña Evaluación de calidad, vista de las 4 incidencias e informe PDF descargado de Odoo.

### Recomendación para la defensa

Para la demostración en vivo se recomienda:
1. **Caso INCUMPLE:** VJ/2026/00083 (ya disponible en `transporte_dev`) — mostrar el formulario, la parada omitida, las 4 incidencias y el campo `metodo_finalizacion = Automática (GPS)`.
2. **Caso CUMPLE con GPS real:** Programar y ejecutar un nuevo recorrido con la finalización automática activada, asegurando que el teléfono pase por todos los radios de las paradas con intervalo ≤ 30 s.
3. Los recorridos simulados (VJ/2026/00066–00075) siguen disponibles para demostrar los KPIs y el dashboard.
