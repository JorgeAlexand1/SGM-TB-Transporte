# Plan, Matriz y Resultados de Pruebas (Actividad 9)

## 1. Estrategia

| Tipo | Herramienta | Qué valida | Ubicación |
| :--- | :--- | :--- | :--- |
| Caja blanca (lógica pura) | **pytest** + pytest-cov | Reglas de retraso, desvío, señal, KPIs, geocerca, simulador, parser/cliente Traccar | `addons/*/tests/pytest/` |
| Funcional / caja negra | Runner de Odoo (`TransactionCase`) | Entradas válidas, inválidas y valores límite sobre modelos reales | `addons/*/tests/test_*.py` |
| Integración Traccar ↔ Odoo | Odoo + mocks de la API; **en vivo** contra un Traccar 6.17 efímero (`scripts/prueba_integracion_traccar.sh`) | Sincronización, duplicados, webhook, geocercas, exactitud | `transporte_gps_traccar/tests`, `test_calidad.py`, `test_traccar_vivo.py` |
| Rendimiento | Odoo (tag `rendimiento`) + `scripts/prueba_rendimiento.py` (JSON-RPC) | Tiempos con 10/30/60 recorridos y 1 400–8 700 posiciones | `test_rendimiento.py` |
| Interfaz | `HttpCase` + Chromium headless (tag `ui`) | Inicio, dashboard, mapa de rutas, formulario e informe sin errores JS | `test_ui.py`, `transporte_ui/tests` |
| Calidad de código | SonarQube | Defectos, duplicación, mantenibilidad, seguridad | `sonar-project.properties` |

**Ejecutar todo:** `bash scripts/ejecutar_pruebas.sh` (crea la BD desechable `sgmtb_test`; nunca toca la BD de transporte).

Para las pruebas de interfaz se necesitan Chromium **y** `python3-websocket` en el contenedor (Debian 11 está
archivado). Sin `python3-websocket` Odoo marca las pruebas de navegador como *saltadas* —no como fallidas—, por lo
que `ejecutar_pruebas.sh` trata cualquier prueba de interfaz saltada como fallo (defecto D-07):
```bash
docker exec -u root odoo16_web bash -c 'printf "deb http://archive.debian.org/debian bullseye main\ndeb http://archive.debian.org/debian-security bullseye-security main\n" > /etc/apt/sources.list && apt-get -o Acquire::Check-Valid-Until=false update && apt-get install -y --no-install-recommends chromium fonts-liberation python3-websocket'
```

## 2. Matriz de casos de prueba

Matriz creada el 20/11/2026 y **actualizada el 28/11/2026** tras la simplificación funcional. Los casos automatizados
se ejecutaron el 28/11/2026 en la BD desechable `sgmtb_cierre` (§3). *Evidencia* = prueba automatizada que lo comprueba
(log en `backups/odoo_tests.log`, regenerado por `scripts/ejecutar_pruebas.sh`).

| ID | Tipo | Requisito | Entrada | Resultado esperado | Resultado obtenido | Evidencia | Estado |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-: |
| CP-01 | Caja negra – inválida / límite | RF-01 | Capacidades negativas; bus con 0 sentados y 0 de pie | Negativas: `ValidationError`. Capacidad 0: **se acepta** (dato opcional desde el 27/11) | Igual | core `test_02_rechazo_capacidades_negativas_y_capacidad_opcional` | ✅ |
| CP-02 | Caja negra – válida/inválida | RF-03 | Ruta con 7 paradas; luego distancia −1 | Origen = 1.ª parada, destino = última, distancia sugerida > 3 km; −1 rechazado | P1 → P7; 4,4 km; ValidationError | `TestRutaYConfiguracion.test_origen_destino_distancia` | ✅ |
| CP-03 | Valores límite | RF-04 | Latitud/longitud fuera de [−90, 90] / [−180, 180]; radio de detección 0 | Rechazo en todos los casos | ValidationError | core `test_02_validacion_coordenadas`, `test_03_validacion_radio_deteccion` | ✅ |
| CP-04 | Caja negra – inválida | RF-06 | Mismo bus (o conductor) en dos viajes solapados | Rechazo por conflicto de horario | ValidationError | core `test_06/07_prevencion_conflictos_horarios_*` | ✅ |
| CP-05 | Caja blanca + negra | RF-11 | Parada programada 08:15, tolerancia 5, llegada 08:23 | Retraso **8,0 min**, puntualidad *atrasada*, 1 incidencia *Retraso en parada*, viaje *Incumple* | 8,0 min, atrasada, 1 incidencia, incumple | `test_cp05_ejemplo_enunciado_retraso_8_min`, pytest `test_ejemplo_enunciado_0815_0823` | ✅ |
| CP-06 | Valores límite | RF-11 | Retrasos 5,00 / 5,01 / −2,0 / −2,5 min | puntual / atrasada / puntual / adelantada | Igual | pytest `test_clasificar_parada_limites` | ✅ |
| CP-07 | Caja negra | RF-12 | Viaje con la 3.ª parada sin llegada | 1 *Parada omitida*, cumplimiento 66,67 % | Igual | pytest `test_parada_omitida_y_recorrido_incompleto`, Odoo `test_cp07_cp08…` | ✅ |
| CP-08 | Caja negra | RF-12 | Viaje que no llega al destino / cancelado en ruta | *Recorrido incompleto* + omitidas; sin retraso de llegada | Igual | `test_cp07_cp08…`, `test_cancelado_en_ruta_es_incompleto` | ✅ |
| CP-09 | Caja blanca – umbral | RF-13 | Duración +40 % (12 min) y +10 % (3 min) | Solo la primera genera *Diferencia de tiempo* | Igual | pytest `test_diferencia_tiempo_umbral` | ✅ |
| CP-10 | Caja blanca | RF-14 | 3 posiciones seguidas a 300 m del trazado vs 2 aisladas | Desvío solo con la racha de 3 | Igual | pytest `test_desviacion_requiere_racha_consecutiva` | ✅ |
| CP-10b | Caja blanca | RF-15 | Posiciones a los min 1, 2, 8, 9 de un viaje de 10 min; viaje con GPS sin posiciones | Hueco de 6 min; hueco de 10 min → *Pérdida de señal* | Igual | pytest `test_detectar_huecos_incluye_bordes`, `test_viaje_gps_sin_posiciones…` | ✅ |
| CP-11 | Caja blanca – fórmulas | RF-17 | 2 viajes de valores conocidos | Cumplimiento 50 %, paradas 83,33 %, puntualidad 80 %, retraso 2,0, 3 incidencias | Igual | pytest `test_kpis_transporte_formulas`; Odoo `test_cp11_kpis_coinciden_con_registros` | ✅ |
| CP-12 | Integración – mejora | RF-10 | Recorrido reportado cada 120 s; geocerca *punto* vs *segmento* | Punto: parada omitida falsa (incorrecta); segmento: 0 omitidas, detección correcta, hora interpolada | Igual | `test_cp12_geocerca_punto_vs_segmento` | ✅ |
| CP-13 | Integración E2E | RF-06/10–15/21 | Asistente: 10 recorridos (3 rutas, 2 buses, 8 escenarios) | 10/10 con las incidencias esperadas, todo marcado simulado, ids negativos | 10/10 (60/60 en 6 días) | `test_cp13_plan_diez_recorridos_deteccion_correcta` | ✅ |
| CP-14 | Integración Traccar | RF-07 | 3 sincronizaciones seguidas con las mismas posiciones; webhook sin token | 0 duplicados; HTTP 401 | Igual | GPS `test_gps_integracion` | ✅ |
| CP-15 | Caja negra – idempotencia | RF-16/22 | Reevaluar 3 veces; luego subir tolerancia a 10 min | 1 sola incidencia; la resuelta se conserva y el viaje pasa a *Cumple* | Igual | `test_idempotencia_y_trazabilidad` | ✅ |
| CP-16 | Rendimiento | RNF-03 | 10/30/60 recorridos (1 444/4 332/8 664 posiciones) | Dashboard, consulta, mapa y reevaluación < 3 000 ms | máx. 347 ms (reevaluar 60 viajes) | `test_rendimiento.py`, `rendimiento_jsonrpc.csv` | ✅ |
| CP-17 | Interfaz | RF-18/20, RNF-12 | Abrir dashboard, formulario de viaje simulado e informe | 12 KPIs + 3 gráficos sin errores JS; cinta SIMULADO y pestaña Evaluación; informe con incidencias | Igual | `test_ui.py` (3 pruebas) | ✅ |
| CP-18 | Seguridad | RNF-01 | Usuario *Consulta* crea una incidencia / abre el dashboard | AccessError al crear; dashboard visible | Igual (antes: AccessError al leer buses → **defecto D-02 corregido**) | `TestSeguridad` | ✅ |
| CP-19 | Integración – exactitud | RNF-06 | 4 posiciones en Odoo; Traccar devuelve 1 alterada y le falta 1 | Exactitud 50 %, medición registrada con ok = False | Igual | `test_exactitud_sync_con_traccar_simulado` | ✅ |
| CP-20 | Caja negra – KPIs por ruta | RF-17, RF-19 | Ruta con 1 recorrido que cumple y 1 con parada atrasada y omitidas | 2 evaluados, cumplimiento 50 %, puntualidad = Σ puntuales / Σ atendidas | Igual | `test_indicadores_por_ruta`, `test_mapa_rutas` | ✅ |
| CP-21 | Seguridad – mapa de rutas | RNF-01 | Usuario *Consulta* abre el mapa de rutas e intenta cambiar el trazado | Ve rutas e indicadores; AccessError al escribir | Igual | `TestSeguridad` | ✅ |
| CP-22 | Caja negra – Inicio | RF-08, RF-18 | Buses en recorrido, con GPS reciente, con posición antigua y sin GPS; recorridos programados | Inicio los separa en 4 estados sin mezclarlos y lista las próximas salidas como «programado»; una posición antigua se presenta como «última ubicación conocida» | Igual | `test_inicio_estado_de_buses_y_proximas_salidas`, `test_posicion_antigua_es_ultima_conocida` | ✅ |
| CP-23 | Seguridad – Inicio | RNF-01 | Usuario *Consulta* vs. *Responsable* | El acceso «Recorridos simulados» solo aparece al responsable | Igual | `test_accesos_segun_rol` | ✅ |
| CP-24 | Integración en vivo | RF-07, RF-09, RF-10, RNF-06 | 3 reportes OsmAnd (protocolo de Traccar Client) a un Traccar real, uno sobre cada parada de un viaje en curso | Traccar los guarda; Odoo los sincroniza con hora GPS, sin duplicar al re-sincronizar; las 3 paradas quedan *Atendida (GPS)*; exactitud Traccar ↔ Odoo 100 % | Igual | `test_traccar_vivo.py` (log `backups/odoo_traccar_vivo.log`) | ✅ |
| CP-25 | Usabilidad – dashboard por pestañas | RF-18, RNF-05 | Abrir el dashboard, activar «Fórmulas» y recorrer las 5 pestañas en un navegador real | Resumen: 8 KPIs y 2 gráficos, fórmulas ocultas hasta pedirlas; Flota: tabla + mapa (el mapa solo existe en esa pestaña); Rutas: evolución + 3 rutas; Historial; Software: 4 KPIs + tolerancias | Igual | `test_dashboard_renderiza_kpis_y_graficos`, `test_dashboard_pestanas_y_formulas` | ✅ |
| CP-26 | Usabilidad – menús por perfil | RNF-01, RF-18 | Usuario de consulta y administrador | Consulta: Inicio, Buses en vivo, Rutas y horarios. Administrador: además Operaciones, Seguimiento y Calidad. El menú raíz abre Inicio | Igual | `test_menus_por_perfil`, `test_menu_raiz_abre_inicio`, `test_inicio_renderiza` | ✅ |
| CP-27 | Usabilidad – pantalla En vivo (benchmarking Moovit) | RF-07, RF-18 | Un bus en ruta: pasa la 1.ª parada con 8 min de retraso; otra prueba con la 1.ª parada omitida y otra sin GPS | El bus aparece en el tramo 0, la próxima parada es la 2.ª con llegada = programada + 8 min y estado «Con retraso»; omitida cuenta como pasada sin llegada; sin GPS no hay punto en el mapa y la confianza es «Según horario». En el navegador: lista → línea → volver → búsqueda sin resultados | Igual | `test_en_vivo.py` (6 unitarias + `test_en_vivo_lista_y_vista_de_linea`) | ✅ |
| CP-28 | Caja negra – regresión (simplificación) | RF-01 | Crear un vehículo desde Flota y otro desde *Operaciones ▸ Buses* | El de Flota **no** es bus; el de Buses sí y recibe el modelo genérico «Sin marca / Bus» | Igual | `test_vehiculo_de_flota_no_es_bus`, `test_registro_bus_solo_con_identificacion`, `test_modelo_generico_solo_desde_transporte` | ✅ |
| CP-29 | Caja negra – válida | RF-06 | Recorrido con ruta, bus y salida, sin conductor: programar, iniciar y finalizar | Fecha y llegada estimada calculadas; flujo completo sin error | Igual | `test_recorrido_sin_conductor_flujo_completo`, `test_llegada_explicita_se_respeta` | ✅ |
| CP-30 | Caja negra – inválida | RF-06 | Dos recorridos sin conductor superpuestos con buses distintos; mismo bus superpuesto | Sin choque falso por conductor vacío; el mismo bus superpuesto se rechaza | Igual | `test_sin_conductor_no_genera_choques_falsos`, `test_mismo_bus_superpuesto_sigue_rechazado` | ✅ |
| CP-31 | Valores límite – estado del bus | RF-01, RF-06 | Bus *en servicio* programado en otro horario; bus *en mantenimiento* | El primero se acepta; el segundo se rechaza | Igual | `test_bus_en_servicio_puede_programarse_en_otro_horario`, `test_bus_en_mantenimiento_rechazado` | ✅ |
| CP-32 | Caja negra – conductor opcional | RF-06 | Conductor indicado sin licencia completa | Se sigue validando la licencia si se indica | ValidationError | `test_conductor_opcional_se_valida_si_se_indica` | ✅ |
| CP-33 | Adecuación funcional – monitoreo | RF-08, RF-18 | Bus con GPS y capacidad 0 | Aparece en el monitoreo (antes desaparecía, causa C3) | Igual | `test_bus_sin_capacidad_aparece_en_monitoreo` | ✅ |
| CP-34 | Seguridad – RPC | RNF-01 | Usuario de consulta llama por RPC al registro de posiciones GPS y de mediciones | AccessError | Igual | `test_rpc_registro_gps_y_mediciones_restringido` | ✅ |
| CP-35 | Usabilidad – medición de formularios | RNF-13 | Código `37fa458` vs actual con `scripts/medir_formularios.py` | Bus 61 → 15 campos visibles; recorrido 5 → 4 obligatorios; parada 4 → 3 | Igual (28/11, `docs/evidencias/medicion_formularios_20261128.txt`) | Script de medición (reproducible) | ✅ |
| CP-36 | Integración – completitud con datos reales | RF-07, RNF-14 | Comparar `GET /api/positions` de Traccar (01–30/11) con las posiciones no simuladas de Odoo, por id | 100 % de las posiciones de Traccar presentes en Odoo | **Dispositivo 2: 100 %; 1: 14,0 %; 3: 38,6 %** (faltan 859 posiciones que llegaron atrasadas) | `docs/evidencias/d11_completitud_sync_20261128.csv` | ❌ **D-11** (línea base). Tras la corrección: **100 %** en la copia `sgmtb_recuperacion` (CP-37) y en la base principal `transporte_dev` (CP-41, 29/11) |
| CP-37 | Integración – recuperación D-11 | RF-07, RNF-14 | Copia de `transporte_dev`; `recuperar_historial_traccar('2026-11-01')` contra el Traccar real (lectura) | Completitud ≥ 99 %, 0 duplicados, hora GPS original, sin asociar a recorridos, última ubicación sin cambio, 12 KPI sin cambio | 100 % (1 356/1 356), 0 duplicados, 859/859 idénticas, 0 asociadas, KPI iguales; 2.ª pasada 0 nuevas | `docs/evidencias/d11_recuperacion_sgmtb_recuperacion_20261128.txt` | ✅ |
| CP-38 | Integración – PB-03 automatizada | RNF-14 | Posición atrasada (hora GPS de hace 2 días) enviada por OsmAnd a un **Traccar real** después de sincronizar | La sincronización normal no la ve; la conciliación la importa una vez, con su hora GPS, sin asociarla al recorrido | Igual | `test_traccar_vivo.test_03_pb03_…`; `test_conciliacion.test_pb03_…` | ✅ |
| CP-39 | Seguridad de datos – reenvío con id 0 | RF-07, RNF-04 | Webhook con `position.id = 0` (Traccar reenvía antes de guardar), repetido 3 veces | Nunca se guarda un id ≤ 0; se consulta la API; 1 solo registro con el id definitivo | Igual | `TestWebhookIdProvisional` (4) | ✅ |
| CP-41 | Integración – aplicación de D-11 en la base principal | RF-07, RNF-14 | `transporte_dev` tras respaldo: `-u` de gps y calidad, conciliación horaria + `recuperar_historial_traccar('2026-11-01')` contra el Traccar real (lectura); comparación por id con la línea base tomada antes del `-u` | Completitud ≥ 99 % por dispositivo, 0 duplicados, hora GPS original, sin asociar a recorridos, recorridos y última ubicación sin cambio, 12 KPI sin cambio, 2.ª pasada 0 nuevas | 100 % (506/506, 159/159, 691/691); 859/859 idénticas a Traccar; 0 duplicados; 0 asociadas; huellas de recorridos y paradas iguales; KPI iguales; 2.ª pasada 0 nuevas | `docs/evidencias/d11_aplicacion_transporte_dev_20261129.txt` | ✅ |
| CP-40 | Caja blanca – posiciones fuera de orden | RF-10 | Posición sobre P1 que llega después de otra sobre P2 en el recorrido en curso | P1 se marca con la hora GPS de la posición atrasada; P2 no cambia | Igual | `test_fuera_de_orden_dentro_del_viaje_…` | ✅ |
| CP-42 | Integración – finalización automática por GPS | RF-23 | Recorrido en curso; el bus llega a la última parada (muestra dentro del radio, o cruce entre dos reportes en modo tramo) | *Completado*, finalización «Automática (GPS)», llegada real = hora GPS (interpolada en tramo), última parada *Atendida (GPS)* con la misma hora, bus *disponible*, mensaje en el historial | Igual | `test_finalizacion.test_llega_…`, `test_segmento_interpola_…`; calidad `test_llegada_real_es_la_hora_gps_…` | ✅ |
| CP-43 | Caja negra – paradas intermedias omitidas | RF-12, RF-23 | Ruta de 3 paradas; el bus se salta la intermedia y llega al final | Se finaliza; la intermedia queda *omitida* y el recorrido *Incumple* con *Parada omitida* | Igual | `test_paradas_intermedias_omitidas_se_conservan`; calidad `test_automatica_y_manual_…` | ✅ |
| CP-44 | Valores límite – cierre accidental | RF-23 | Bus junto al destino al salir; llegada a los 2 min (< 50 % de 10 min); alejamiento insuficiente | Sigue *En curso*; con la llegada real posterior se finaliza con esa hora | Igual | `test_pasar_cerca_del_destino_al_inicio_no_finaliza`, `test_llegada_demasiado_pronto_no_finaliza`; pytest `TestProgreso` (11) | ✅ |
| CP-45 | Integridad – posiciones no aptas | RF-23, RNF-04 | Posición en el destino: más antigua que la última recibida (fuera de orden), con > 30 min de antigüedad, inválida, simulada o duplicada | Ninguna finaliza; los duplicados no alteran un recorrido ya finalizado (misma hora, sin mensajes nuevos) | Igual | `test_posicion_fuera_de_orden_…`, `test_posicion_antigua_…`, `test_posicion_invalida_o_simulada_…`, `test_duplicados_no_alteran_…` | ✅ |
| CP-46 | Caja negra – estados del recorrido | RF-06, RF-23 | Recorrido cancelado; finalizado a mano antes de la llegada GPS; finalización desactivada en Ajustes | No se modifica (la manual conserva su hora y método); desactivada no finaliza y el ajuste «False» se conserva | Igual | `test_recorrido_cancelado_…`, `test_finalizacion_manual_antes_…`, `test_desactivada_…`, `test_ajuste_desactivado_se_conserva` | ✅ |
| CP-47 | Fiabilidad – geocerca, fallos y regresiones | RF-10, RF-23, RNF-05, RNF-14 | Modo punto vs tramo; Traccar caído y luego disponible; error al finalizar; llegada recuperada tarde por la conciliación (D-11); reenvío con id 0 (D-15) | Punto no detecta el cruce y tramo sí; tras el fallo finaliza; el error no impide guardar posiciones; la llegada atrasada no finaliza; el id 0 no se registra y la llegada se toma de la API con su id definitivo | Igual | `test_por_punto_…`, `test_fallo_temporal_…`, `test_error_al_finalizar_…`, `test_d11_…`, `test_d15_…`; pytest `TestLlegadaEn` (5) | ✅ |
| CP-48 | Equivalencia manual / automática | RF-23, RF-17 | Mismo trayecto GPS en dos buses: uno se finaliza solo, el otro a mano con la misma hora | Mismo estado, resultado, completo, puntual, paradas omitidas, retraso, duración, estado y puntualidad por parada, incidencias y estado del bus; solo cambia el método. El simulador no usa la finalización GPS | Igual | calidad `test_automatica_y_manual_producen_la_misma_evaluacion`, `test_simulador_no_se_ve_afectado` | ✅ |
| CP-49 | Caja negra – consulta pública sin cuenta | RF-24 | Visitante sin sesión abre `/transporte/consulta` y `/transporte/consulta/datos` | HTTP 200 sin login; ruta, bus, próxima parada y llegada estimada; con GPS desactualizado: aviso, horario y sin estimación | Igual | `test_consulta_publica.test_pagina_publica_sin_cuenta`, `test_datos_json_…`, `test_informacion_desactualizada_…` | ✅ |
| CP-50 | Seguridad – acceso público | RNF-15 | POST a las rutas públicas; RPC anónimo de escritura y de lectura; `/web` sin sesión; permisos del usuario público; RPC al método privado de datos | POST rechazado; RPC con error; `/web` → login; 0 permisos de lectura en 9 modelos; datos solo con claves de la lista blanca (sin coordenadas, ids, conductor, token) | Igual | `test_escritura_publica_rechazada`, `test_rpc_anonimo_rechazado`, `test_backend_exige_autenticacion`, `test_usuario_publico_sin_permisos_…`, `test_metodo_de_datos_no_es_invocable_por_rpc` | ✅ |
| CP-51 | Seguridad – funciones administrativas | RNF-01 | Usuario de consulta intenta finalizar un recorrido; gestor lo finaliza | AccessError para consulta; el gestor lo finaliza (método manual) | Igual | `test_operaciones_administrativas_solo_para_el_administrador` | ✅ |

## 3. Resultados de ejecución

Ejecución del **28/11/2026** con `bash scripts/ejecutar_pruebas.sh sgmtb_cierre` (BD nueva y desechable; `transporte_dev`
no se usó para probar). Salida en `backups/pruebas_2026-11-28.log` (no versionado).

| Suite | Pruebas | Resultado 28/11/2026 | Referencia 22/11/2026 |
| :--- | :---: | :--- | :-: |
| pytest `transporte_gps_traccar` | 54 | 54 aprobadas · cobertura de `lib/` **99 %** (ramas) | 54 |
| pytest `transporte_calidad` | 74 | 74 aprobadas · cobertura de `lib/` **97 %** (ramas) | 74 |
| Odoo `core` + `gps_traccar` + `calidad` + `ui` | 119 | **0 fallos, 0 errores** | 102 |
| **Tras la corrección de D-11 (28/11, BD `sgmtb_d11`)** | pytest 153 (79 + 74) · Odoo **135** · rendimiento 1 (máx. 243 ms) · interfaz 7 · en vivo **3** | **0 fallos** (1.ª ejecución: 1 fallo de la propia prueba en el borde de la ventana, corregido en la prueba) | — |
| **Tras aplicar D-11 en `transporte_dev` (29/11, BD desechable `sgmtb_d11_aplicacion`, código `ef3ee44`)** | pytest 153 (79 + 74) · Odoo **135** · rendimiento 1 (máx. 286 ms) · interfaz 7 (0 saltadas) · en vivo **3** (incl. PB-03 contra Traccar real) | **0 fallos, 0 errores** (`backups/pruebas_d11_aplicacion_2026-11-29.log`) | — |
| **Roles, consulta pública y finalización automática (29/11, BD desechable `sgmtb_roles_final`)** | pytest 175 (101 + 74; `lib/finalizacion.py` 100 %) · Odoo **165** (+30) · rendimiento 1 (máx. 277 ms) · interfaz 7 (0 saltadas) · en vivo 3 | **0 fallos, 0 errores** (`backups/pruebas_roles_2026-11-29.log`). Iteración previa: 3 fallos de las propias pruebas (posiciones con fecha futura que el Traccar simulado no devuelve; mensaje de seguimiento leído en lugar del texto), corregidos en las pruebas | — |
| **Despliegue en `transporte_dev` (29/11, commit `4fc9bdb`)** | Verificación posterior: datos e históricos (huellas), 12 KPI, completitud 1 356/1 356, D-11, D-15, flujo del administrador, acceso anónimo y crons | **Todo conforme** (`evidencias/despliegue_roles_transporte_dev_20261129.txt`); finalización automática desactivada | — |
| Odoo rendimiento (`rendimiento`) | 1 (12 mediciones) | 0 fallos; máximo 270 ms | 0 fallos |
| Odoo interfaz (`ui`, Chromium headless) | 7 | 0 fallos, **0 saltadas** | 7 |
| Integración en vivo (`traccar_vivo`, Traccar 6.17.0 efímero) | 2 | 0 fallos, 0 saltadas | 2 |

## 4. Rendimiento

**Dentro del servidor** (tag `rendimiento`, BD de prueba):

| Recorridos / posiciones | Dashboard | Consulta recorridos | Mapa de un viaje | Reevaluar todos |
| :--- | ---: | ---: | ---: | ---: |
| 10 / 1 444 | 14 ms | 0 ms | 4 ms | 43 ms |
| 30 / 4 332 | 18 ms | 1 ms | 3 ms | 130 ms |
| 60 / 8 664 | 29 ms | 1 ms | 6 ms | 270 ms |

Medición del 28/11/2026 (`sgmtb_cierre`). La del 20/11 dio un máximo de 347 ms al reevaluar 60 recorridos: misma
tendencia lineal; la diferencia entra en la variación entre ejecuciones en el mismo portátil.

**Extremo a extremo por JSON-RPC** (`scripts/prueba_rendimiento.py`, 5 repeticiones, 60 recorridos):

| Operación | Promedio | Máximo |
| :--- | ---: | ---: |
| Consulta de 10 / 100 / 1 000 recorridos | 14,6 / 21,2 / 21,2 ms | 22,6 ms |
| Mapa de buses / trazado de un viaje (211 pos.) | 12,3 / 19,0 ms | 23,5 ms |
| Métricas del dashboard 1 / 7 / 30 / 90 días | 19,8 / 43,4 / 40,4 / 42,0 ms | 48,8 ms |

El crecimiento es lineal con el número de posiciones en la reevaluación (O(posiciones × tramos)); las consultas
del dashboard trabajan sobre campos almacenados y escalan con el número de viajes.

## 5. Defectos encontrados durante las pruebas

| ID | Defecto | Detectado por | Corrección |
| :-- | :-- | :-- | :-- |
| D-01 | Paradas visitadas registradas como omitidas con intervalos GPS largos | CP-12, `medir_deteccion_paradas.py` | Geocerca por tramo + intervalo ≤ 30 s (PDCA) |
| D-02 | El rol *Consulta* no podía leer `fleet.vehicle` (no veía viajes) | CP-18 | ACL de lectura en `transporte_core/security` |
| D-03 | La «última posición» de un bus podía tomarse de una posición simulada | Revisión de código | Filtro `simulado = False` en `fleet_vehicle._procesar_posiciones_nuevas` |
| D-04 | `registrar()` devolvía un recordset: falla por XML/JSON-RPC | `prueba_rendimiento.py` | Devuelve el id |
| D-05 | `config/odoo.conf` local vacío: el servidor arrancaba sin `/mnt/extra-addons` | Inspección de logs | Reconstruido desde `odoo.conf.example` |
| D-06 | Expectativa errónea: la pérdida de señal hacía «incumplir» el viaje | CP-13 | Se definió como incidencia de calidad de datos (no incumple) |
| D-07 | Las pruebas de navegador se **saltaban** en silencio (faltaba `python3-websocket`) y el resumen decía «0 fallos» | Revisión del log (`skipped … websocket-client`) | Dependencia instalada; `ejecutar_pruebas.sh` falla si hay pruebas de interfaz saltadas |
| D-08 | Los 3 mapas dependían del CDN jsDelivr: sin Internet (o en pruebas) quedaban en blanco | Capturas de pantalla automatizadas | Leaflet 1.9.4 incluido en `transporte_gps_traccar/static/lib/leaflet` (checksum npm verificado) |
| D-09 | Mapa de rutas: panel lateral de 380 px de alto y mapa invisible (`.o_action` de Odoo es columna flex) | Capturas + medición de cajas en el navegador | Contenedor propio `.o_cmr_cuerpo` en fila; prueba `test_mapa_rutas_renderiza…` |
| D-10 | `_compute_trazado_puntos` perdió `@api.depends` (edición interrumpida): el nº de puntos no se recalculaba | Revisión del `git diff` al retomar | Decorador restaurado; `test_trazado_referencia` |
| D-11 | La sincronización pide a Traccar por **hora GPS** desde la última posición guardada: las posiciones que el teléfono envía tarde (*offline buffering*) con hora antigua no se importan nunca. Faltan 859 posiciones reales en `transporte_dev` | CP-36 (comparación Traccar ↔ Odoo del 28/11) | **Corregido** (conciliación horaria por ids definitivos, `MEJORA_CONTINUA.md` §13); verificado en copia (CP-37) y **aplicado en `transporte_dev` el 29/11** (CP-41: completitud 100 %, 0 duplicados, KPI sin cambios) |
| D-15 | Latente: `parse_posicion` aceptaba `id = 0`. Traccar reenvía (forward) antes de guardar, con id 0: el primer reenvío se habría guardado con id 0 y todos los siguientes se habrían descartado como duplicados | Revisión previa a la corrección de D-11 (foro oficial de Traccar) | La API exige id > 0; el webhook no registra ids provisionales y consulta la API (CP-39) |
| D-12 | En Windows, `ejecutar_pruebas.sh` escribía los XML de cobertura y JUnit en `C:\c\Users\…` (Python de Windows no entiende la ruta `/c/…` de Git Bash): SonarQube no habría encontrado la cobertura | Preparación del análisis SonarQube del 28/11 | Ruta convertida con `cygpath -m` |
| D-13 | `scripts/medir_formularios.py` usaba un archivo fijo `/tmp/vacio.conf` (SonarQube S5443, *security hotspot*) | SonarQube 28/11 | `tempfile.mkstemp`; mediciones idénticas |
| D-14 | La matriz y `REQUISITOS.md` conservaban criterios previos a la simplificación (capacidad > 0, solo buses «Disponibles», conductor obligatorio) y citaban 2 pruebas que ya no existían | Auditoría de trazabilidad del 28/11 | Matriz y requisitos actualizados (`TRAZABILIDAD.md`) |

## 6. Pendiente de ejecutar por el equipo (requiere hardware / servicios externos)
- **Recorrido real completo con resultado CUMPLE** con Traccar Client, programado e iniciado en Odoo *antes* de salir. Al 29/11/2026 ya se ejecutó y documentó el recorrido físico **`VJ/2026/00083`** (ruta `prueba-erick`, `Bus - Erick`, 20 posiciones GPS reales por túnel Cloudflare, detección de 3 de 4 paradas, 1 parada omitida, 4 incidencias y **finalización automática por GPS**, resultado **INCUMPLE**; evidencia `docs/evidencias/recorrido_vj2026_00083_20261129.txt` y capturas `vj2026_00083_*_20261129.png`). Falta ejecutar al menos 1 recorrido físico real con resultado **CUMPLE**.
- Pruebas controladas de conectividad PB-01, PB-02, PB-04–PB-06 con teléfono (`MEJORA_CONTINUA.md` §9.5). PB-03 ya está
  automatizada (CP-38); falta repetirla con un teléfono.
- Evaluación de usabilidad con usuarios reales (no ejecutada; `MEJORA_CONTINUA.md` §10).
- Exactitud contra Traccar: **ya medida** con posiciones reales el 27/11 (100 %, 150 posiciones) y el 29/11 tras D-11
  (100 %, 1 356/1 356). Completitud (CP-36) **medida** tras corregir D-11 en `transporte_dev`: 100 % (CP-41).

## 7. Cobertura por tipo de prueba (actividad 9)

| Tipo | Casos | Automatizado |
| :-- | :-- | :-: |
| Caja negra (válidas, inválidas, límite) | CP-01–04, 06–08, 15, 20, 22, 28–32 | Sí |
| Caja blanca (fórmulas, retrasos, reglas) | CP-05, 09–11, 10b; 128 pruebas pytest | Sí |
| Integración Traccar–Odoo | CP-12–14, 19, 24 (Traccar real), 36 (datos reales) | Sí (CP-36 con script) |
| Rendimiento | CP-16 | Sí |
| Automatización | `scripts/ejecutar_pruebas.sh` (5 pasos; falla si una prueba de interfaz se salta) | Sí |
| Seguridad y control de acceso | CP-18, 21, 23, 26, 34; webhook sin token → 401 (CP-14) | Sí |
| Usabilidad | CP-17, 25–27, 33; medición CP-35; evaluación con usuarios pendiente | Parcial |
| Fiabilidad / conectividad | CP-37–39 (recuperación, PB-03 con Traccar real, reenvío con id 0); PB-01, 02, 04–06 con teléfono pendientes | Parcial |
