# Matriz de trazabilidad: enunciado → requisitos → implementación → pruebas → evidencias

Auditoría del 28/11/2026 contra `proyectoFinal_GC (3).pdf`, sobre el commit `85f3201` y la BD `transporte_dev`.
Complementa a `VERIFICACION_ENUNCIADO.md` (cumplimiento por entregable y rúbrica) y no lo repite: aquí cada exigencia se
sigue hasta el código, la prueba y la evidencia.

**Estados:** ✅ **Satisfecho** (implementado, probado y con evidencia) · 🟡 **Evidencia insuficiente** (implementado y
probado, pero falta la evidencia que pide el enunciado, normalmente con datos reales del teléfono) · ❌ **No cumple**
(defecto abierto) · 💡 **Mejora opcional** (no la exige el enunciado).

Abreviaturas de módulos: `core` = `transporte_core`, `gps` = `transporte_gps_traccar`, `cal` = `transporte_calidad`,
`ui` = `transporte_ui`. CP-xx = casos de `PLAN_PRUEBAS.md`.

## 1. Actividades 1–8 (funcionalidad)

| Act. | Exigencia del enunciado | Req. | Criterio de aceptación (resumen) | Implementación | Pruebas | Evidencia | Estado |
| :-: | :-- | :-- | :-- | :-- | :-- | :-- | :-: |
| 1 | Requisitos funcionales y no funcionales con criterios de aceptación | Todos | Cada RF/RNF con criterio verificable | `REQUISITOS.md` (22 RF, 14 RNF) | Esta matriz | `REQUISITOS.md` | ✅ |
| 2 | Odoo 16 + Fleet para los vehículos | RF-01 | Buses sobre `fleet.vehicle` | `core/models/fleet_vehicle.py` | CP-01, CP-28 | `docker-compose.yml`, módulo `fleet` instalado | ✅ |
| 2 | Traccar Server y Traccar Client | RNF-11 | Teléfono publica por OsmAnd | Contenedor `traccar_server` (Traccar 6.x) | CP-24 (Traccar real) | 1 356 posiciones de 3 dispositivos en Traccar (noviembre) | ✅ |
| 2 | Cloudflare Tunnel; protocolo HTTP/HTTPS validado | RNF-11 | OsmAnd sobre HTTPS por el túnel | Servicio `cloudflared-gps` (Quick Tunnel → `traccar:5055`) | — | Log de Traccar: peticiones `POST` de Traccar Client (`ktor-client`) con cabeceras de Cloudflare, por 4 URL de túnel entre el 26 y el 27/11 | ✅ |
| 2 | Recepción por **datos móviles**, no solo Wi-Fi | RNF-11 | Envío con el Wi-Fi apagado | Igual | — | El servidor no puede distinguir datos móviles de otra red externa: falta la captura A2-05 del teléfono (`GUIA_CLIENTE_CELULAR.md` §7) | 🟡 |
| 3 | Asociar dispositivo GPS ↔ vehículo | RF-02 | Un dispositivo en un solo bus; id ≥ 0 | `gps/models/fleet_vehicle.py` (`traccar_device_id`) | tests GPS | Dispositivos 1, 2 y 3 → TB-DEMO-01/02/03. El 4 no reportó y TB-DEMO-04 no tiene id | ✅ |
| 3 | Última posición, fecha y hora | RF-08 | Sin posiciones en > 5 min → «sin señal» | `gps/models/fleet_vehicle.py` (`_actualizar_estado_senal`), `ui/models/transporte_en_vivo.py` | CP-22, tests GPS | Inicio y Buses en vivo | ✅ |
| 3 | Historial de posiciones | RF-09 | Posición asociada al viaje en curso | `gps/models/gps_posicion.py` | tests GPS | 1 536 posiciones reales en Odoo (20 asociadas a `VJ/2026/00083`) | ✅ |
| 3 | Recorridos realizados; registrar información en Odoo | RF-09, RF-10 | Paradas por geocerca | `gps/models/transporte_viaje.py`, `gps/lib/geo_utils.py` | CP-12, CP-24 | — | ✅ |
| 3 | Posición y recorrido sobre un mapa | RF-19 | Trazado, paradas y estado | `gps/static/src/js/gps_map.js`, `cal/static/src/js/mapa_rutas.js`, `ui/static/src/js/en_vivo.js` | CP-17, CP-25, CP-27 (navegador) | Capturas `docs/presentacion/img/` (datos simulados) | ✅ |
| 3 | Evitar duplicados | RF-07, RNF-04 | 0 duplicados | UNIQUE `traccar_position_id`; ventana con 1 min de solape | CP-14, CP-24 | 0 duplicados en `transporte_dev` (también tras recuperar 859 posiciones el 29/11, CP-41); 1 724 descartados en las sincronizaciones de noviembre | ✅ |
| 3 | Identificar datos desactualizados o no disponibles | RF-08 | «Sin señal», «última ubicación conocida» | `ui/models/transporte_en_vivo.py` | CP-22 | — | ✅ |
| 3 | La sincronización debe traer **todas** las posiciones de Traccar | RNF-14 | Completitud ≥ 99 % | `gps/models/fleet_vehicle.py` (`_fecha_desde_sync`) | CP-36 | Línea base `evidencias/d11_completitud_sync_20261128.csv`: 14,0 % / 100 % / 38,6 %. Tras la corrección (`_conciliar_traccar`, cron horario): 100 % en la copia independiente (`evidencias/d11_recuperacion_…txt`, CP-37, CP-38) y **100 % en `transporte_dev`** el 29/11 (1 356/1 356, `evidencias/d11_aplicacion_transporte_dev_20261129.txt`, CP-41) | ✅ |
| 3 | Demostración con posiciones **reales del teléfono** | RF-07 | Posiciones reales en Odoo | Cron cada minuto + conciliación horaria | — | 1 356 posiciones reales (497 antes de D-11); exactitud 100 % sobre 150 (27/11) y sobre 1 356 (29/11) | ✅ |
| 4 | ≥ 2 vehículos con identificador y dispositivo | RF-01, RF-02 | — | `core` | CP-01, CP-28 | 4 buses (3 con dispositivo) | ✅ |
| 4 | ≥ 3 rutas con origen, destino, **distancia estimada** y horarios | RF-03 | Distancia estimada ≥ 0 | `core/models/transporte_ruta.py` | CP-02 | 3 rutas DEMO con origen/destino y tiempo; **distancia estimada 0** en las tres | 🟡 |
| 4 | ≥ 4 puntos de control por ruta con coordenadas y horario | RF-04, RF-05 | Coordenadas válidas, radio > 0 | `core/models/transporte_parada.py`, `transporte_ruta_parada` | CP-03 | 7, 6 y 5 paradas en las rutas DEMO | ✅ |
| 4 | Asignar ruta a vehículo en fecha y horario; un bus en varias rutas | RF-06 | Sin solapamientos del mismo bus | `core/models/transporte_viaje.py` | CP-04, CP-29–31 | Cada bus simulado hizo las 3 rutas | ✅ |
| 4 | Iniciar y finalizar recorridos: el administrador inicia; el GPS finaliza al llegar a la última parada (decisión del 29/11) | RF-06, RF-23 | Llegada real = hora GPS; sin cierres accidentales ni por posiciones antiguas, fuera de orden, duplicadas o provisionales; misma evaluación que la manual | `gps/models/transporte_viaje.py` (`_intentar_finalizacion_automatica`), `gps/lib/finalizacion.py`, `core/models/transporte_viaje.py` (`_completar_recorrido`) | CP-42–CP-48 | Pruebas automatizadas (29/11, 0 fallos). Desplegado en `transporte_dev` y **verificado en campo** con `VJ/2026/00083` (`metodo_finalizacion = 'gps'`, 29/11, `evidencias/recorrido_vj2026_00083_20261129.txt`) | ✅ |
| 5 | Conservar vehículo, ruta, fecha, coordenadas, velocidad, horas programadas y reales, distancias, paradas e incidencias | RF-09–RF-16 | Campos en el recorrido | `core` + `cal/models/transporte_viaje.py` | CP-13 | Formulario de recorrido, pestaña «Evaluación de calidad» | ✅ |
| 5 | ≥ 10 recorridos documentados, normales e incumplimientos | RF-21 | Simulados identificados como tales | `cal/wizard/simulacion.py`, `cal/lib/simulador.py` | CP-13 | 10 simulados (8 escenarios), marcados SIMULADO | ✅ |
| 5 | Pruebas de seguimiento **con teléfonos** | — | Recorridos reales evaluados | — | — | `VJ/2026/00083` (29/11, GPS real, `INCUMPLE`, finalización automática) + `VJ/2026/00080` (27/11, manual, `INCUMPLE`). Falta 1 recorrido real con resultado `CUMPLE` | 🟡 |
| 6 | Retrasos, paradas omitidas, desvíos, incompletos, tiempo estimado vs real, pérdida de señal | RF-11–RF-15 | Ejemplo 08:15 + 5 → 08:23 = 8 min | `cal/lib/reglas.py` (una función por regla) | CP-05–CP-10b | 38 incidencias automáticas | ✅ |
| 6 | Tolerancias definidas y justificadas; radio de proximidad; corredor | RF-22 | Cambiar tolerancia y reevaluar | `cal/models/res_config_settings.py` | CP-15 | `METRICAS.md` §2 | ✅ |
| 7 | 8 métricas de transporte con fórmula, fuente, unidad, resultado e interpretación | RF-17 | Coinciden con los registros | `cal/lib/reglas.py`, `cal/models/transporte_calidad_dashboard.py` | CP-11, CP-20 | `METRICAS.md` §3 y §5 (dashboard = SQL el 28/11) | ✅ |
| 7 | Métrica 6: diferencia de distancia | RF-17 | Valor calculado | `reglas._diferencia_distancia` | CP-11 | Sin valor en los simulados por falta de distancia estimada (`METRICAS.md` §5.3) | 🟡 |
| 7 | 4 métricas de calidad del software | RF-17, RNF-06 | Calculadas desde la BD | `cal/models/transporte_calidad_medicion.py`, dashboard | CP-19 | Integridad 100 %, exactitud 100 %, 18,5 ms, detección 100 % | ✅ |
| 7 | Sin valores estáticos | RF-17 | Cambian al agregar recorridos | Cálculo en vivo | `test_dashboard_se_actualiza_con_nuevos_recorridos` | — | ✅ |
| 8 | Dashboard en Odoo con ubicación, rutas, historial, cumplimiento, puntualidad, retrasos, distancias, incidencias y comparaciones | RF-18 | Sin errores JS; filtros | `cal/static/src/js/dashboard.js` (5 pestañas) | CP-17, CP-25 | Captura `03_dashboard_escritorio.png` (simulados) | ✅ |
| 8 | Indicadores se actualizan con nuevos recorridos | RF-17 | — | — | `test_dashboard_se_actualiza_con_nuevos_recorridos` | — | ✅ |
| 8 | Consulta de buses y horarios para estudiantes, sin cuenta (decisión del 29/11) | RF-24, RNF-15 | Solo lectura; sin permisos para el anónimo; datos en lista blanca; aviso de GPS desactualizado | `ui/controllers/publico.py`, `ui/models/transporte_consulta_publica.py`, `ui/views/consulta_publica_templates.xml` | CP-49–CP-51 | Pruebas HTTP anónimas (29/11) y verificación en `transporte_dev` tras el despliegue (200 sin sesión, lista blanca, POST 405, `/web` → login). Solo red local | ✅ |

## 2. Actividades 9 y 10 (calidad)

| Act. | Exigencia | Implementación / documento | Pruebas / ejecución | Evidencia | Estado |
| :-: | :-- | :-- | :-- | :-- | :-: |
| 9 | Caja negra (válidas, inválidas, límite) | `addons/*/tests/test_*.py` | CP-01–04, 06–08, 15, 20, 22, 28–32, 42–51 | Ejecución 29/11: 165/165 | ✅ |
| 9 | Caja blanca (métricas, retrasos, incumplimientos) | `addons/*/tests/pytest/` | 175 pytest (29/11); cobertura de `lib/` 97–99 % (`finalizacion.py` 100 %) | `backups/coverage-*.xml` | ✅ |
| 9 | Integración Traccar–Odoo | `test_traccar_vivo.py`, `scripts/prueba_integracion_traccar.sh` | CP-24 y CP-38: 3/3 contra Traccar 6.17.0; CP-36/37/41 con datos reales | CP-36 falló (D-11); CP-37 (copia) y CP-41 (`transporte_dev`, 29/11) 100 % tras corregir | ✅ |
| 9 | Rendimiento con distintas cantidades de registros | `test_rendimiento.py`, `scripts/prueba_rendimiento.py` | 10/30/60 recorridos; máx. 270 ms | `PLAN_PRUEBAS.md` §4, `evidencias/rendimiento_jsonrpc.csv` | ✅ |
| 9 | Pruebas automatizadas (pytest u otra) | `scripts/ejecutar_pruebas.sh` | 5 pasos; falla si una prueba de interfaz se salta | `backups/pruebas_roles_2026-11-29.log` (último; anteriores `pruebas_2026-11-28.log`, `pruebas_d11_aplicacion_2026-11-29.log`) | ✅ |
| 9 | SonarQube del código propio | `sonar-project.properties` | Análisis del 28/11 (2 pasadas) | `evidencias/sonarqube_20261128.json` + línea base 20/11 | ✅ |
| 9 | ISO/IEC 25010 | `CALIDAD_SOFTWARE.md` §1 | — | — | ✅ |
| 9 | ≥ 10 casos con entradas, esperado, obtenido y evidencia | `PLAN_PRUEBAS.md` §2 | 36 casos | — | ✅ |
| 9 | Seguridad y control de acceso | Grupos de Odoo; `verificar_gestor` en RPC | CP-18, 21, 23, 26, 34 | — | ✅ |
| 9 | Usabilidad | Simplificación (PDCA 4) | CP-35 (medición de interfaz) | `evidencias/medicion_formularios_20261128.txt` | ✅ medición · 🟡 sin usuarios reales |
| 10 | Problema relevante + Ishikawa + Pareto + PDCA con antes/después | `MEJORA_CONTINUA.md` §1–§7 (D-01, pruebas, usabilidad) | `pdca_deteccion_paradas.csv`: 90 % → 100 % | — | ✅ |
| 10 | Incidentes reales del trabajo de campo | `MEJORA_CONTINUA.md` §8 (caso A) y §9 (caso B, D-11) | Caso A: 282 s → 32 s. Caso B: PDCA en CHECK pendiente | `evidencias/caso_a_*.csv`, `caso_b_cronologia_*.csv`, Ishikawa SVG | ✅ A · 🟡 B |
| 10 | Pareto cuando haya datos suficientes | `MEJORA_CONTINUA.md` §3 y §11 | Defectos (impacto) e incidencias (frecuencia, 38) | — | ✅ (no se hace Pareto de los incidentes recientes por falta de observaciones) |

## 3. Restricciones (§5), preguntas (§6) y defensa (§8)

| Exigencia | Estado | Observación |
| :-- | :-: | :-- |
| Sin dashboards estáticos | ✅ | CP-11, `test_dashboard_se_actualiza_con_nuevos_recorridos` |
| Sin datos ficticios presentados como reales | ✅ | Simulados marcados y filtrables. Los 2 recorridos «reales» se documentan como pruebas funcionales (`METRICAS.md` §5.1) |
| Métricas comprobables | ✅ | `METRICAS.md` §4 y §5 (SQL = dashboard) |
| Demostrar con GPS obtenido mediante Traccar Client | ✅ | `VJ/2026/00083` (29/11): 20 posiciones reales del teléfono, 3/4 paradas detectadas y finalización automática por GPS |
| Un caso de cumplimiento y uno de incumplimiento | 🟡 | Incumplimiento real acreditado: `VJ/2026/00083` (GPS real). Simulados: sí. Falta 1 cumplimiento real por GPS |

## 4. Mejoras opcionales (no exigidas)

| Mejora | Motivo | Referencia |
| :-- | :-- | :-- |
| ✅ Medición de completitud Traccar → Odoo (implementada el 28/11 como medición complementaria) | D-11 | `METRICAS.md` §5.4 |
| 💡 Dividir las 3 funciones con complejidad cognitiva 17–21 | SonarQube `python:S3776` | `CALIDAD_SOFTWARE.md` §2 |
| 💡 Evaluación de usabilidad con usuarios reales (tiempo, errores, SUS) | La medición actual es de la interfaz | `MEJORA_CONTINUA.md` §10 |
| ✅ Finalización automática por GPS y consulta pública sin cuenta (29/11) | Simplificación de perfiles: el conductor solo usa Traccar Client | `ARQUITECTURA.md` §5 |
| 💡 Hosting permanente, túnel con nombre, acceso remoto seguro a Odoo | Caso B | `MEJORA_CONTINUA.md` §12 |
| 💡 Publicar la consulta pública por Internet (dominio, HTTPS, hosting permanente) | Hoy solo en la red local del servidor | `ARQUITECTURA.md` §5.1 |
| 💡 Registrar la distancia vial de las rutas DEMO | Métrica 6 sin valor en simulados | `METRICAS.md` §5.3 |

## 5. Pendientes priorizados

1. ~~**D-11**~~: corregido, verificado en una copia y **aplicado en `transporte_dev` el 29/11/2026** (`MEJORA_CONTINUA.md`
   §13.5.1, CP-41). Falta solo la PB-03 física con el teléfono (punto 5).
1b. ~~Desplegar roles, consulta pública y finalización automática en `transporte_dev`~~: **desplegado y probado en campo**
   con `VJ/2026/00083` el 29/11 (`evidencias/recorrido_vj2026_00083_20261129.txt`).
2. **Al menos 1 recorrido real completo con resultado `CUMPLE`** con el teléfono, programado e **iniciado en Odoo antes de salir** (el caso de incumplimiento real ya está acreditado con `VJ/2026/00083`).
3. Captura A2-05 (datos móviles) y A3, más las capturas faltantes de `VJ/2026/00083` (mapa GPS, Evaluación de calidad, incidencias e informe PDF).
4. Distancia vial de las rutas DEMO usadas en la defensa (MT-06).
5. Pruebas controladas PB-01 a PB-06 y re-ejecución final de SonarQube sobre `b927df7` cuando el usuario genere un token.
