# Informe de Mejora Continua (Actividad 10)

## 1. Problema identificado

**D-01 — Paradas visitadas registradas como «omitidas».** Durante las pruebas del escenario
*muestreo disperso* (Traccar Client reportando cada 120 s), el sistema marcaba como omitidas paradas por las
que el bus sí pasó. Esto contamina tres indicadores: % de paradas cumplidas, % de cumplimiento de rutas y
% de detección correcta de incidencias, y genera incidencias falsas de *Parada omitida* y *Recorrido incompleto*.

Causa raíz técnica: la geocerca original (`transporte_gps_traccar`) solo marcaba la parada si **una muestra GPS**
caía dentro de su radio (30–50 m). Entre dos reportes el bus avanza `velocidad × intervalo` metros
(20 km/h × 120 s = 667 m), así que casi nunca hay una muestra dentro de un círculo de 35 m.

## 2. Ishikawa (causa–efecto)

```mermaid
flowchart LR
    subgraph Metodo["Método"]
        M1["Geocerca evalúa solo la muestra, no el tramo recorrido"]
        M2["Sin interpolación de la hora de paso"]
    end
    subgraph Medicion["Medición"]
        D1["Intervalo por defecto de Traccar Client = 300 s"]
        D2["Error GPS del teléfono 5-20 m"]
    end
    subgraph Maquina["Máquina / dispositivo"]
        Q1["Teléfono en ahorro de batería retrasa reportes"]
        Q2["Pérdida de cobertura de datos móviles"]
    end
    subgraph Material["Datos de referencia"]
        T1["Radio de parada pequeño (30-35 m)"]
        T2["Paradas en giros cerrados"]
    end
    subgraph ManoObra["Personas"]
        P1["Conductor no se detiene si no hay pasajeros"]
        P2["Configuración del cliente no estandarizada"]
    end
    subgraph Entorno["Entorno"]
        E1["Velocidad > 30 km/h en avenidas"]
        E2["Edificios: rebote de señal (multipath)"]
    end
    M1 & M2 & D1 & D2 & Q1 & Q2 & T1 & T2 & P1 & P2 & E1 & E2 --> EF["EFECTO: paradas visitadas registradas como omitidas"]
```

Causas priorizadas (verificadas con datos en §4): **M1** (método por muestra), **D1/P2** (intervalo largo sin
estandarizar), **T2 + E1** (giro cerrado a alta velocidad, causa residual).

## 3. Pareto

### 3.1 Defectos del software encontrados durante el desarrollo y las pruebas

Puntuación = severidad (1–5) × alcance (1–5: proporción de recorridos/usuarios afectados).

| Defecto | Severidad | Alcance | Puntuación | % | % acumulado |
| :--- | :-: | :-: | :-: | :-: | :-: |
| D-01 Paradas visitadas marcadas omitidas (intervalo GPS largo) | 5 | 5 | 25 | 22,9 | 22,9 |
| D-07 Pruebas de navegador saltadas en silencio | 4 | 5 | 20 | 18,3 | 41,3 |
| D-05 Servidor sin ruta de addons (`odoo.conf` vacío) | 5 | 3 | 15 | 13,8 | 55,0 |
| D-02 Rol *Consulta* sin acceso a buses | 4 | 3 | 12 | 11,0 | 66,1 |
| D-08 Mapas dependientes del CDN (en blanco sin Internet) | 4 | 3 | 12 | 11,0 | 77,1 |
| D-03 Última posición podía ser simulada | 3 | 2 | 6 | 5,5 | 82,6 |
| D-09 Mapa de rutas con diseño roto | 3 | 2 | 6 | 5,5 | 88,1 |
| D-06 Pérdida de señal tratada como incumplimiento | 2 | 2 | 4 | 3,7 | 91,7 |
| D-10 `@api.depends` perdido en el nº de puntos del trazado | 2 | 2 | 4 | 3,7 | 95,4 |
| D-04 `registrar()` no serializable por RPC | 1 | 1 | 1 | 0,9 | 96,3 |
| Otros (avisos de formato, imports sin uso) | 1 | 4 | 4 | 3,7 | 100 |

D-01, D-07 y D-05 suman el ~55 % del impacto y, con D-02 y D-08, el ~77 %. Se priorizó **D-01** porque afecta
la exactitud de las métricas (PDCA, §4). D-07 —segundo en impacto— es un defecto del *proceso de pruebas*: daba
confianza falsa en la interfaz, por eso el script ahora falla si una prueba de navegador se salta.
D-02 a D-10 se corrigieron directamente (ver `docs/PLAN_PRUEBAS.md §5`).

### 3.2 Incidencias operativas (desde el sistema)
El dashboard muestra el Pareto en vivo. Con los 10 recorridos simulados: *Retraso en parada* 50 %,
*Parada omitida* 18 % (68 % acumulado), *Retraso en llegada* 9 % (77 %). Sirve para priorizar acciones
operativas: los retrasos en parada son la incidencia más frecuente.

## 4. Ciclo PDCA

### PLAN
- **Indicador:** % de paradas detectadas en recorridos donde el bus visitó todas las paradas; % de detección
  correcta de incidencias.
- **Línea base** (`scripts/medir_deteccion_paradas.py`, 60 recorridos por intervalo, 3 rutas DEMO, 20 km/h,
  bus que no se detiene = peor caso):
  - Intervalo por defecto (300 s): **38,9 %** de paradas detectadas, **100 %** de los viajes con falsa omisión.
  - Intervalo de 30 s: **77,8 %** detectadas, 66,7 % de los viajes con falsa omisión.
  - Plan de 10 escenarios × 6 días: detección correcta **90 %** (54/60; fallan todos los de muestreo disperso).
- **Meta:** 100 % de paradas detectadas y 0 % de falsas omisiones con la configuración estándar del sistema.
- **Acciones:** (1) cambiar el método de la geocerca (causa M1); (2) estandarizar el intervalo de Traccar Client (D1/P2).

### DO
1. `geo_utils.proyeccion_en_segmento` y `geo_utils.paso_por_radio`: además de la muestra actual, se evalúa la
   distancia de la parada al **tramo** entre la muestra anterior y la actual; si pasa por el radio se marca
   visitada con la **hora interpolada** del punto más cercano.
2. Protección: no se interpola a través de huecos > 360 s (eso es pérdida de señal, no un paso).
3. Modo configurable (`Ajustes ▸ Transporte GPS ▸ Detección de paradas`): *segmento* por defecto; *punto*
   reproduce el comportamiento anterior para poder medir.
4. Pruebas nuevas: 6 pytest de geometría, `test_geocerca_segmento_detecta_paso_entre_muestras`,
   `test_cp12_geocerca_punto_vs_segmento` (Odoo).

### CHECK (`docs/evidencias/pdca_deteccion_paradas.csv`)

| Intervalo | Antes (punto) | Después (segmento) | Viajes con falsa omisión antes → después |
| :--- | :-: | :-: | :-: |
| 10 s | 100 % | 100 % | 0 % → 0 % |
| 15 s | 91,1 % | **100 %** | 33,3 % → **0 %** |
| 30 s | 77,8 % | **100 %** | 66,7 % → **0 %** |
| 60 s | 72,2 % | 94,4 % | 100 % → 33,3 % |
| 120 s | 50,0 % | 61,1 % | 100 % → 66,7 % |
| 300 s (por defecto) | 38,9 % | 61,1 % | 100 % → 100 % |

- Detección correcta de incidencias (plan de 10 escenarios × 6 días): **90 % → 100 %** (54/60 → 60/60).
- Hallazgo: con intervalos ≥ 60 s la mejora **no basta**. En giros cerrados la cuerda entre dos muestras
  «corta la esquina» y pasa lejos de la parada; a 35 km/h el residuo aparece incluso con 10 s en la parada en giro
  de la ruta 202. La mejora de software reduce el problema, pero no elimina la causa de medición (D1).

### ACT (estandarización)
1. Geocerca por tramo como **valor por defecto** del sistema (ya desplegada en `transporte_universitario_gc`).
2. **Configuración estándar de Traccar Client: frecuencia 30 s** (o 15 s), distancia 0, precisión alta, sin
   ahorro de batería. Documentada en `docs/GUIA_CLOUDFLARE.md` y `docs/GUIA_TRACCAR.md`.
3. Paradas en giros cerrados de avenidas rápidas: aumentar su radio a 50 m.
4. Control: el indicador «Detección correcta de incidencias» y el filtro «Detección incorrecta» de viajes
   quedan en el dashboard para vigilar regresiones; `test_cp12` impide volver al comportamiento anterior.
5. Próximo ciclo: validar con recorridos reales (Traccar Client a 30 s) y comparar contra el resultado simulado.

## 5. Segundo ciclo PDCA — confiabilidad de las pruebas y mantenibilidad (20/11/2026)

Problema: los resultados de calidad **parecían** mejores de lo que eran. Las 4 pruebas de navegador se saltaban sin
avisar (D-07), los mapas fallaban sin Internet (D-08) y no se veía que el mapa de rutas estaba roto (D-09), porque
nadie miraba la interfaz renderizada. Además, la regla central `reglas.evaluar_viaje` tenía complejidad cognitiva 46
(máximo recomendado 15), lo que hacía arriesgado tocar las reglas de detección.

| Fase | Acción |
| :--- | :--- |
| **PLAN** | Causas: dependencia no verificada (`python3-websocket`), Odoo informa «0 failed» aunque salte pruebas, recursos de un CDN y una función que acumula 9 reglas. Meta: 0 pruebas de interfaz saltadas, mapas sin dependencias externas y ninguna regla de detección con complejidad > 15, sin cambiar resultados. |
| **DO** | Dependencia instalada; `ejecutar_pruebas.sh` trata una prueba saltada como fallo; capturas automatizadas de escritorio y móvil; Leaflet incluido en el módulo; `evaluar_viaje` dividida en una función por regla (`_regla_retraso_inicio`, `_regla_retraso_llegada`, `_regla_diferencia_tiempo`, `_regla_recorrido_incompleto`, `_reglas_gps`, `_veredicto`); `generar_recorrido` dividida en `_preparar_nodos`, `_posicion`, `_hueco_senal`, `_velocidad_kmh` e `_instantes`. Se añadió una prueba de integración **en vivo** contra un Traccar real. |
| **CHECK** | Ver tabla. Mismos resultados de detección (74 pytest, 95 Odoo y 10/10 escenarios simulados correctos) antes y después del refactor; el simulador produce trazas idénticas byte a byte (huella SHA-256 sobre 72 combinaciones escenario × intervalo × semilla). |
| **ACT** | El script falla si una prueba de interfaz se salta; el paso 5 (Traccar en vivo) forma parte de la suite; SonarQube se ejecuta con `docs/CALIDAD_SOFTWARE.md §2`. Las funciones nuevas se escriben con complejidad ≤ 15. |

| Indicador | Antes | Después |
| :--- | :-: | :-: |
| Pruebas de interfaz realmente ejecutadas | 1 de 5 (4 saltadas) | **5 de 5** |
| Pruebas de integración contra Traccar real | 0 (solo mocks) | **2** (OsmAnd → Traccar → Odoo → exactitud 100 %) |
| Mapas que funcionan sin Internet | 0 de 3 | **3 de 3** (sin fondo de calles) |
| Complejidad cognitiva de `evaluar_viaje` / `generar_recorrido` | 46 / 31 | **≤ 15** (ya no las señala SonarQube) |
| Deuda técnica SonarQube | 399 min (1.ª pasada) | **312 min** |
| Bugs / vulnerabilidades SonarQube | 3 / 3 | **0 / 0** |

## 6. Tercer ciclo PDCA — usabilidad por *benchmarking* con Moovit (21/11/2026)

Problema: la retroalimentación del equipo sobre la interfaz fue «todo está muy abultado, mucha información, mala
repartición» y «se ve rígido y estático, como Odoo». Una persona que solo quiere saber **dónde va el bus y cuándo
llega** tenía que abrir el dashboard (12 indicadores) o el mapa GPS (sin horarios).

| Fase | Acción |
| :--- | :--- |
| **PLAN** | *Benchmarking* (herramienta de gestión de calidad) contra Moovit, app de transporte público de referencia. Prácticas que adoptamos: (1) cada ruta es una **línea con color e insignia**; (2) **vista de línea tipo metro** con el bus intercalado en el tramo en que va; (3) **cuenta regresiva** («4 min», «Llegando») en vez de horas; (4) **indicador de confianza** de la estimación en verde/ámbar/gris, como el semáforo de precisión de Moovit; (5) **mapa protagonista** con el panel a un lado (hoja inferior en el teléfono); (6) movimiento: buses que se deslizan, punto «en vivo» que late, transiciones cortas. Lo que NO copiamos: posiciones estimadas en el mapa sin GPS (serían datos presentados como reales). Meta: responder «¿dónde va y cuándo llega?» en ≤ 2 clics y desde una sola pantalla. |
| **DO** | Pantalla **En vivo** (`transporte_ui`, modelo `transporte.en.vivo`): lista de líneas con búsqueda por línea o parada, vista de línea con las paradas pasadas/omitidas/próxima, llegada estimada = hora programada + retraso acumulado, confianza según la señal GPS, próximas salidas. Refresco cada 15 s y cuenta regresiva cada segundo, sincronizada con el reloj del servidor. Inicio y dashboard con animaciones de entrada y realce al pasar el ratón; se respeta «reducir movimiento» del sistema operativo. |
| **CHECK** | Ver tabla. 6 pruebas unitarias nuevas (tramo, llegada estimada con retraso, parada omitida, confianza sin GPS, próximas salidas, permisos de consulta) y 1 de navegador (lista → línea → volver → búsqueda vacía). |
| **ACT** | «En vivo» reemplaza al mapa GPS como acceso principal en Inicio (el mapa sigue en *Telemetría GPS*). Regla para pantallas nuevas: una pregunta por pantalla, la respuesta en la primera vista y el detalle bajo demanda. |

| Indicador | Antes | Después |
| :--- | :-: | :-: |
| Clics desde Inicio hasta «¿cuándo llega el bus a mi parada?» | 3 + leer una tabla (Dashboard ▸ Flota ▸ fila) | **2** (En vivo ▸ línea) |
| Pantallas con llegada estimada por parada | 0 | **1** |
| Pantallas que indican qué tan confiable es el dato | 0 | **1** (verde/ámbar/gris) |
| Datos actualizados sin recargar | Inicio cada 60 s | Inicio 60 s; **En vivo 15 s + cuenta regresiva por segundo** |

## 7. Cuarto ciclo PDCA — simplificación funcional y usabilidad (27/11/2026)

**Problema.** Registrar un bus y programar un recorrido exigía datos que el enunciado no pide y que ninguna métrica
usa. El formulario de bus era el de Odoo Flota completo, el recorrido no se podía programar sin un conductor con
licencia vigente, y había menús duplicados. Además, Inicio mostraba 8 indicadores académicos en lugar de responder
«¿dónde están los buses y cuándo salen?».

### 7.1 Causas concretas encontradas en el código

| # | Causa | Ubicación (antes) | Efecto |
| :-: | :-- | :-- | :-- |
| C1 | `driver_id` con `required=True` y validación de licencia al programar y al iniciar | `transporte_core/models/transporte_viaje.py` | Sin un empleado conductor con licencia (número, categoría y vencimiento) no había recorrido |
| C2 | Restricción «capacidad total > 0» en el bus, al programar y en `_check_bus_elegible` | `transporte_core/models/fleet_vehicle.py`, `transporte_viaje.py` | Un bus sin aforo no se podía guardar ni asignar |
| C3 | La capacidad se usaba como filtro sustituto de «es bus» (`capacidad_total > 0`) | `transporte_calidad_dashboard.py`, `wizard/simulacion.py` | Un bus válido, con GPS y sin aforo, desaparecía del monitoreo |
| C4 | El bus se editaba en el formulario completo de Fleet (61 campos visibles); el GPS y la capacidad estaban en pestañas separadas | `fleet.fleet_vehicle_view_form` + herencias | Había que cambiar de pestaña 2 veces; `model_id` (marca/modelo) era obligatorio |
| C5 | Programar exigía `estado_operativo = disponible` | `action_programar` | No se podía programar la vuelta de la tarde de un bus que estaba en servicio en la mañana, aunque los horarios no se cruzaran |
| C6 | Código de parada obligatorio; la fecha del recorrido se escribía aparte de la hora de salida | `transporte_parada.py`, formulario de viaje | Datos redundantes |
| C7 | Menús duplicados: *Mapa de Buses* y *En vivo*; *Calidad del Servicio* (8 entradas) visible para el usuario de consulta | `menus.xml` de cada módulo | La navegación no distinguía perfiles |
| C8 | Inicio con 8 KPI, incidencias y 6 accesos | `transporte_ui` | El dato operativo (ubicación y horarios) quedaba en segundo plano |

### 7.2 Decisiones (PLAN → DO)

- **Conductor opcional** (C1). El campo se conserva. Si se asigna un conductor, se sigue validando su licencia, pero
  ya no es condición para programar ni para iniciar. El choque de horario del conductor solo se evalúa cuando el
  recorrido tiene conductor; buscar `driver_id = False` habría marcado como choque cualquier par de recorridos sin
  conductor. **Se mantiene** la protección contra asignar el mismo bus a recorridos superpuestos.
- **Capacidad opcional** (C2, C3). Solo se prohíben valores negativos. El monitoreo, el dashboard y el simulador
  filtran por `es_bus_pasajeros`.
- **Formulario corto de bus** (C4). Es una vista propia, sin modificar Fleet: identificación (placa o número),
  *Seguimiento GPS* (ID de Traccar, estado de señal, sincronizar) y *Última ubicación conocida*. Marca/modelo, tipo
  y capacidad pasan a la pestaña «Datos adicionales (opcional)». Fleet exige un modelo, así que desde el menú de
  buses se propone uno genérico, declarado como «Sin marca / Bus» (no inventa datos). Desde la app Flota todo sigue
  igual.
- **Bus en servicio programable** (C5). Solo bloquean los estados *mantenimiento* y *fuera de servicio*. Los choques
  los controla `_check_conflictos_horarios`.
- **Recorrido en un paso** (C6). Basta con ruta, bus y salida. La fecha sale de la salida en hora local y la llegada
  estimada se calcula con el tiempo de la ruta, tanto en el formulario como al crear por código. Los botones dicen
  *Programar / Iniciar / Finalizar recorrido*. El código de parada es opcional y el radio de detección queda en la
  pestaña «Detección GPS (avanzado)». El corredor de referencia y los indicadores de la ruta pasan a pestañas.
- **Navegación por perfil** (C7), con los grupos y la autenticación estándar de Odoo:

  | Perfil | Menú |
  | :-- | :-- |
  | Consulta (`group_transporte_user`) | **Inicio** · **Buses en vivo** · **Rutas y horarios** (Rutas, Horarios) |
  | Administrador (`group_transporte_manager`) | Lo anterior + **Operaciones** (Recorridos, Buses, Conductores opcional) · **Seguimiento** (Historial de recorridos, Historial de posiciones GPS, Incidencias) · **Calidad** (Dashboard, Cumplimiento por ruta, Análisis, Mediciones del software, Verificar exactitud Traccar, Simulación, *Herramientas técnicas*: Mapa GPS de diagnóstico, Log de sincronización, Ajustes Traccar, Ajustes de calidad) |

- **Inicio operativo** (C8). Muestra el estado de los buses en 4 situaciones que no se mezclan:
  1. En recorrido.
  2. GPS reciente: la posición tiene menos de «minutos sin señal».
  3. Última ubicación conocida: la posición es antigua y se muestra con su fecha.
  4. Sin información GPS.

  También muestra las próximas salidas (marcadas «programado»), *Consultar* y, solo para administradores,
  *Administración*. El estado GPS se calcula al consultar y no depende del cron. Una posición simulada nunca se
  presenta como ubicación del bus. Si no hay recorridos activos, se explica que se muestra la última información GPS
  y los próximos recorridos. **Buses en vivo** ahora muestra todos los buses. Los que no tienen recorrido activo
  aparecen en gris, con la hora de su última posición, y sin animación «en vivo».

### 7.3 CHECK — medición antes / después

Para medir se usó `scripts/medir_formularios.py`, en solo lectura. El *antes* es el código del commit `37fa458`,
instalado en la BD desechable `sgmtb_antes`; el *después* es el código actual, en `sgmtb_simpl`. El script cuenta
los campos de la vista combinada que no son siempre invisibles y los obligatorios que no tienen valor por defecto.

| Formulario | Campos visibles (antes → después) | En la cara principal | Obligatorios sin valor por defecto |
| :-- | :-: | :-: | :-- |
| Bus | 61 → **15** | 28 → **10** | `model_id` → `license_plate` (identificación). **Además, antes**, una restricción oculta exigía capacidad > 0 |
| Recorrido | 55 → 54 | 14 → **12** | 5 → **4**: sale `driver_id`. La llegada estimada se completa sola si la ruta tiene tiempo estimado |
| Ruta | 18 → 18 | 12 → **7** | 2 → 2 (`name`, `codigo`) |
| Parada | 6 → 5 | 6 → **4** | 4 → **3**: sale `codigo` |
| Conductor | 61 → 61 | 16 → 16 | 1 → 1. **Antes** era un requisito previo de todo recorrido; **ahora** es opcional |

En el recorrido casi no baja el total de campos visibles porque la pestaña académica «Evaluación de calidad» (unos
40 campos) se mantiene. Solo aparece después de evaluar el recorrido.

**Entradas mínimas para registrar un bus con GPS y programar su primer recorrido.** Se contaron sobre los
formularios; no es una medición cronometrada con usuarios.

| Paso | Antes | Después |
| :-- | :-- | :-- |
| Registrar el bus | Placa, marca/modelo, pestaña *Operación* → capacidad, pestaña *GPS* → ID Traccar: **4 datos y 2 cambios de pestaña** | Identificación e ID Traccar: **2 datos y 0 cambios de pestaña** |
| Requisito previo: conductor | Nombre, pestaña *Conducción* → «es conductor», n.º de licencia, vencimiento (categoría por defecto): **4 datos y 1 cambio de pestaña** | **No es necesario** |
| Programar el recorrido | Ruta, bus, conductor, salida (fecha y llegada con valor por defecto o calculadas) + *Programar despacho*: **4 datos** | Ruta, bus, salida + *Programar recorrido*: **3 datos** |
| **Total** | **12 datos, 3 formularios, 3 cambios de pestaña** | **5 datos, 2 formularios, 0 cambios de pestaña** |

**Pruebas ejecutadas el 27/11/2026 en BD desechables** (`transporte_dev` no se usó para probar):

| Suite | Resultado |
| :-- | :-- |
| pytest (lógica pura, `gps_traccar` + `calidad`) | 128/128 |
| Odoo `core` + `gps_traccar` + `calidad` + `ui`, BD nueva `sgmtb_simpl` | **0 fallos de 118** (incluye 12 pruebas nuevas en `test_simplificacion.py` y 6 reescritas en `test_interfaz.py`) |
| Rendimiento (`rendimiento`) | 0 fallos; máximo 223 ms (reevaluar 8 664 posiciones); dashboard 17–23 ms |
| Interfaz en navegador (`ui`, Chromium headless) | **7/7, 0 saltadas** (Inicio nuevo y Buses en vivo incluidos) |
| Integración en vivo con Traccar 6.17 efímero | 2/2 |

La primera ejecución detectó un defecto: `_visible_menu_ids()` de Odoo considera visible un menú con acción aunque
su carpeta esté restringida por grupo. Por eso Inicio ofrecía accesos de administración al perfil de consulta. Se
corrigió exigiendo que toda la cadena de menús padres sea visible (`transporte.inicio._menu_visible`) y la prueba
`test_accesos_segun_rol` lo cubre.

**Actualización de `transporte_dev`.** Se respaldó en `backups/pre_simplificacion_2026-11-27.dump` y se actualizaron
los 4 módulos con `-u`, sin errores ni advertencias. Los conteos no cambiaron: 13 viajes, 1 469 posiciones,
31 incidencias, 9 vehículos, 5 rutas y 16 paradas.

### 7.4 ACT (estandarización)

- Regla para campos nuevos: un campo es obligatorio solo si lo usa una métrica, una regla de detección o la
  integridad (por ejemplo, choques de horario). Lo demás va en una pestaña «opcional» o «avanzado».
- Una pantalla de consulta no muestra datos antiguos como actuales. Toda posición lleva su antigüedad («hace X min»
  o la fecha), y las horas programadas se rotulan como «programado» o «estimada».
- Los menús se organizan por perfil con los grupos de Odoo. Las herramientas técnicas van en un solo submenú.
- `test_simplificacion.py` (core) y `test_interfaz.py` (UI) fijan estas reglas como pruebas de regresión.

### 7.5 Relación con ISO/IEC 25010

| Característica / subcaracterística | Evidencia |
| :-- | :-- |
| Usabilidad · *operabilidad* | Bus: 61 → 15 campos visibles; registro y programación: 12 → 5 datos; 0 cambios de pestaña |
| Usabilidad · *reconocibilidad de la adecuación* | Menús por perfil; nombres «Recorridos», «Programar recorrido», «Buses en vivo», «Rutas y horarios» |
| Usabilidad · *protección frente a errores de usuario* | Se mantienen los choques de horario del bus y el bloqueo de buses en mantenimiento; la llegada se calcula y no se escribe a mano |
| Usabilidad · *estética de la interfaz* | Inicio con 2 paneles y accesos; estados GPS diferenciados por color y texto |
| Adecuación funcional · *corrección* | Una posición antigua ya no aparece como «en vivo» (el estado se calcula al consultar); un bus sin aforo ya no desaparece del dashboard |
| Seguridad · *confidencialidad* | El perfil de consulta solo ve Inicio, Buses en vivo y Rutas y horarios; sin portal anónimo ni cuentas nuevas |
| Mantenibilidad · *modificabilidad* y *capacidad de prueba* | Un solo cálculo del estado de la flota (`transporte.en.vivo.get_flota`) para Inicio y En vivo; reglas cubiertas por pruebas |

## 8. Caso A — Sin posiciones nuevas con el teléfono inmóvil (configuración de Traccar Client, 27/11/2026)

> **Alcance.** Es un comportamiento **configurable de Traccar Client**, un componente externo. No es un defecto del
> software de SGM-TB. Se analiza porque afecta la calidad de los datos que recibe el sistema.

### 8.1 Incidencia
En una prueba estática del 27/11 (teléfono quieto, servidor encendido y túnel activo), el equipo observó en el teléfono
que Traccar Client seguía comunicándose con el servidor, pero no llegaban ubicaciones nuevas con la frecuencia
configurada. Con «Detección de paradas» (*Stop detection*) activada, el envío era esporádico. Al desactivarla, las
posiciones empezaron a llegar con regularidad.

### 8.2 Evidencia en los registros (dispositivo 1, `sgmtb-bus01`)
Fuente: `GET /api/positions` de Traccar. Solo se tomaron posiciones recibidas en menos de 2 min (en vivo). Sin
coordenadas: `docs/evidencias/caso_a_intervalos_dispositivo1_20261127.csv`.

| Tramo (hora local) | Estado del teléfono | Posiciones | Intervalo entre posiciones |
| :-- | :-- | :-: | :-- |
| 16:29:11 → 17:02:43 | Quieto (velocidad 0) | 6 en 33,5 min | 105–432 s, irregular (mediana 282 s) |
| 17:03:40 → 17:16:41 | Quieto (velocidad 0) | 26 en 13 min | 30–36 s (mediana 32 s) salvo uno de 53 s |

El cambio de régimen se produjo entre las 17:02 y las 17:04 sin que el teléfono se moviera. Los registros del servidor
**no** guardan la configuración del cliente, así que la hora exacta del cambio de opción no se puede verificar desde
el servidor. La relación entre ambos se apoya en la observación del equipo y en la documentación oficial.

### 8.3 Ishikawa — «No llegan posiciones nuevas con el teléfono inmóvil»

![Ishikawa caso A](presentacion/img/ishikawa_caso_a.svg)

| Categoría | Causa | Estado |
| :-- | :-- | :-- |
| **Configuración** | «Detección de paradas» activa: en estado estacionario el cliente usa el *heartbeat* y no el intervalo | **Verificada** (cambio de régimen en 8.2 + documentación oficial) |
| Configuración | El intervalo de 30 s solo se aplica con distancia 0 o precisión alta | Verificada en la documentación; no fue la causa (tras el cambio llegaron cada 32 s) |
| **Método** | Procedimiento de campo sin lista de verificación de la configuración del cliente | Verificada: la guía no mencionaba la opción |
| Método | Prueba estática, justo la condición en la que la opción ahorra batería | Verificada (condición de la prueba) |
| **Medición** | Sin indicador de antigüedad de la última posición por dispositivo durante la prueba | Verificada: se detectó a simple vista |
| **Dispositivo** | Ahorro de batería u optimización de Android que difiere ubicaciones | Hipótesis (no se registró la configuración del sistema) |
| Dispositivo | Detección de movimiento del teléfono imprecisa | Hipótesis |
| **Personas** | Opción desconocida para el equipo; valores por defecto aceptados sin revisar | Verificada (relato del equipo) |
| **Entorno** | Señal GPS débil en interiores (precisión 13–27 m, un valor de 100 m) | Observada; no explica el cambio de régimen |
| Entorno | Pérdida de datos móviles | Descartada: el servidor recibió posiciones durante toda la prueba |

**Causa confirmada:** la opción «Stop detection». Según la documentación oficial de Traccar Client
(<https://www.traccar.org/client-configuration/>), el estado en movimiento/quieto se detecta automáticamente: en
movimiento se usa la distancia o el intervalo y, quieto, el intervalo de *heartbeat*. Si se desactiva la opción, la
aplicación queda siempre «en movimiento» y usa la distancia o el intervalo.

### 8.4 PDCA

| Fase | Contenido |
| :-- | :-- |
| **PLAN** | Meta: con el teléfono quieto, recibir una posición cada ≤ 60 s (el sistema marca «sin señal» a los 5 min y la geocerca necesita ≤ 30 s, §4). Línea base: mediana 282 s, máximo 432 s. |
| **DO** | «Detección de paradas» desactivada en el teléfono del dispositivo 1. |
| **CHECK** | Mediana 32 s, máximo 53 s, 26 posiciones en 13 min (antes: 6 en 33,5 min). Meta cumplida en la prueba estática. Falta repetir en un recorrido y en los demás teléfonos. |
| **ACT** | Configuración estándar en `GUIA_CLIENTE_CELULAR.md`: intervalo 30 s, distancia 0, precisión alta, *Stop detection* **desactivada**, *offline buffering* activado y sin optimización de batería para la aplicación. Verificar antes de cada salida (8.5). |

| Configuración de Traccar Client | Antes | Después |
| :-- | :-- | :-- |
| Detección de paradas | Activada | **Desactivada** |
| Intervalo / distancia / precisión | 30 s / 0 / alta | Sin cambio |
| Posiciones con el teléfono quieto | Mediana 282 s | **Mediana 32 s** |

### 8.5 Procedimiento de configuración y verificación
1. En Traccar Client: identificador del dispositivo igual al *ID de dispositivo* de Traccar asociado al bus; URL del
   túnel vigente; intervalo 30; distancia 0; precisión alta; *Stop detection* desactivada; *Offline buffering* activado.
2. Android: excluir Traccar Client de la optimización de batería y permitir la ubicación «todo el tiempo».
3. Verificación estática (5 min, teléfono quieto): en Odoo, *Seguimiento ▸ Historial de posiciones GPS*, filtrar por
   el bus. Se esperan ≥ 8 posiciones en 5 min y el bus en «GPS reciente».
4. Si llegan menos, revisar el punto 1 antes de salir.

### 8.6 Relación con ISO/IEC 25010
| Característica | Relación |
| :-- | :-- |
| Fiabilidad · *disponibilidad* | Con el vehículo detenido, la ubicación solo se actualizaba cada ~5 min |
| Adecuación funcional · *corrección* | Con muestras escasas, la geocerca puede omitir paradas (§4) y una parada larga podría parecer pérdida de señal |
| Eficiencia · *utilización de recursos* | La opción existe para ahorrar batería: se desactiva conscientemente durante los recorridos |
| Usabilidad · *protección frente a errores* | El procedimiento 8.5 evita repetir la configuración errónea |

## 9. Caso B — Interrupciones de la conexión externa con Cloudflare Quick Tunnel (27/11/2026)

### 9.1 Incidencia
Durante el trabajo de campo, los teléfonos dejaron de entregar posiciones al servidor. Para recuperar el servicio hubo
que crear una Quick Tunnel nueva y escribir la nueva URL en cada teléfono. El log de `cloudflared` muestra:

```
00:21:49Z ERR Serve tunnel error error="datagram manager error: timeout: no recent network activity" … protocol=quic
00:21:50Z ERR Register tunnel error from server side error="Unauthorized: Tunnel not found"   (18 veces hasta 00:25:27Z)
00:25:38Z ERR no more connections active and exiting
```

El texto registrado es `timeout: no recent network activity` sobre una conexión QUIC (`protocol=quic`).

### 9.2 Cronología verificada
Fuentes cruzadas: eventos de energía de Windows (Kernel-Power 506 = entra en modo de espera moderno, 507 = sale),
log de Traccar (cabecera `Host` de cada petición), log de Odoo (ejecuciones de cron) y log de `cloudflared`.
Detalle: `docs/evidencias/caso_b_cronologia_20261127.csv`. Horas locales (UTC−5):

| URL del túnel | Último dato recibido | Suspensión del servidor | Después |
| :-- | :-- | :-- | :-- |
| n.º 1 | 12:29 | 12:32 → 13:42 y 14:10 → 16:09 | Los teléfonos vuelven a enviar a las 16:27 por la **URL n.º 2** |
| n.º 2 | 17:22 | 17:20:51 → 17:40:49 | Odoo sin crons de 17:22 a 17:40. A las 17:44 se recrea `cloudflared` (**URL n.º 3**) |
| n.º 3 | 18:29 | 18:28:09 → 19:21:44 | 19:21:49: todos los crons de Odoo se ejecutan juntos; `cloudflared` registra `no recent network activity` y luego `Tunnel not found` |

**Hechos verificados:**
1. Las tres pérdidas de URL coinciden con periodos en que el **equipo servidor entró en modo de espera moderno**
   (Windows 11). Mientras tanto, los contenedores no ejecutaron trabajo: Odoo no corrió sus crons de cada minuto.
2. En el último corte, al reanudar, Cloudflare respondió `Tunnel not found` a cada intento de reconexión de la misma
   Quick Tunnel y `cloudflared` terminó. Una Quick Tunnel no tiene credenciales persistentes: no se puede volver a
   registrar, hay que pedir otra, con otra URL.
3. Tras cada reconexión, los teléfonos enviaron en ráfaga posiciones guardadas (*offline buffering*): 1 027 peticiones
   en la primera conexión de la URL n.º 2.

**No demostrado:** que Cloudflare elimine una Quick Tunnel por inactividad o tras un tiempo determinado. Solo consta
que, después de 53 min de suspensión del servidor, la Quick Tunnel ya no existía para Cloudflare. De los cortes n.º 1 y
n.º 2 no se conserva el log de `cloudflared`, porque el contenedor se recreó a las 17:44.

### 9.3 Ishikawa — «Los teléfonos no pueden entregar posiciones al servidor»

![Ishikawa caso B](presentacion/img/ishikawa_caso_b.svg)

| Categoría | Causa | Estado |
| :-- | :-- | :-- |
| **Entorno** | El servidor es un portátil que entra en modo de espera moderno | **Verificada** (eventos 506/507 coinciden con los 3 cortes) |
| Entorno | Pérdida de datos móviles del teléfono | Posible; no observada en estos cortes |
| **Configuración** | Quick Tunnel: URL aleatoria, sin cuenta ni credenciales; no se puede re-registrar | **Verificada** (`Tunnel not found` repetido) |
| Configuración | Plan de energía del servidor con suspensión automática | Verificada indirectamente (suspensiones sin acción registrada del equipo) |
| **Método** | Cambiar de URL obliga a reconfigurar cada teléfono a mano | Verificada |
| Método | Sin procedimiento para mantener el servidor despierto durante el trabajo de campo | Verificada |
| **Medición** | Nadie vigilaba el túnel; el corte se notó por la falta de posiciones | Verificada |
| Medición | Odoo marca «sin señal» por bus a los 5 min, pero no distingue «túnel caído» de «teléfono sin datos» | Verificada (diseño) |
| **Dispositivo** | Cierre o reinicio de Traccar Client en el teléfono | Hipótesis; los teléfonos volvieron a enviar sin reinstalar |
| **Personas** | Tapa del portátil cerrada o equipo inactivo durante las pruebas | Hipótesis compatible con los eventos de Windows |
| Servicio externo (Cloudflare) | Cierre del túnel por inactividad | **No demostrada**: no se afirma |

### 9.4 Defecto propio descubierto: posiciones atrasadas que nunca llegan a Odoo (D-11)

Al cruzar Traccar con Odoo para medir este caso apareció un defecto **de SGM-TB** (METRICAS.md §5.4):

| Paso | Qué pasó |
| :-- | :-- |
| 1 | Los teléfonos guardaron posiciones del 24 al 26/11 que no pudieron enviar (*offline buffering*) |
| 2 | Con la URL n.º 2 las enviaron: Traccar recibió 859 posiciones atrasadas el 27/11 entre 21:27 y 21:33 UTC |
| 3 | El cron de Odoo consulta `/api/positions` por **hora GPS** desde la última posición guardada − 1 min (o desde hace 24 h) |
| 4 | Esas posiciones tenían hora GPS anterior a la ventana: Odoo no las importó (dispositivo 1: 14,0 % completo; dispositivo 3: 38,6 %) |

Ningún indicador lo mostraba: la integridad mide la validez de lo guardado y la exactitud compara lo guardado con
Traccar, no al revés. **Estado: corregido el 28/11 con la opción b) como vía principal y a) solo como aviso inmediato y sin confiar en su id (ver §13).** Opciones evaluadas:

| Opción | Ventaja | Inconveniente |
| :-- | :-- | :-- |
| a) Reenvío de eventos de Traccar al webhook de Odoo (ya existe en `controllers/main.py`) | Cada posición llega al recibirse, sin importar su hora GPS | Configurar `traccar.xml` y probar el webhook; el cron queda de respaldo |
| b) Conciliación periódica (p. ej. cada hora) con una ventana amplia (7 días) | No depende de Traccar; los duplicados ya se descartan por UNIQUE | Más carga por consulta; solo cubre 7 días |
| c) Ampliar la ventana del cron de cada minuto | Cambio mínimo | Consultas grandes cada minuto |

Criterio de aceptación propuesto: en la prueba PB-03 (§9.5), completitud ≥ 99 % y 0 duplicados. Recuperar las 859
posiciones en `transporte_dev` (sincronización con una ventana amplia) **agrega** registros que existen en Traccar sin
modificar los existentes, pero cambia los conteos de los indicadores: queda para decisión del equipo.
**Actualización 29/11:** el equipo aprobó la recuperación y se aplicó en `transporte_dev`: completitud 36,65 % →
100 %, 0 duplicados y los 12 indicadores sin cambios (§13.5.1).

### 9.5 Pruebas controladas diseñadas (no ejecutadas)
Se ejecutan en una **ventana de prueba acordada**, con un dispositivo de prueba y sin sesiones de seguimiento reales
activas. Sus resultados se registran aparte de los incidentes observados.

| ID | Objetivo | Procedimiento | Resultado esperado / medida |
| :-- | :-- | :-- | :-- |
| PB-01 | Pérdida y recuperación de conectividad | Teléfono quieto enviando cada 30 s. Detener `cloudflared-gps` 10 min y volver a iniciarlo (o cortar los datos del teléfono) | Tiempo hasta recibir de nuevo; si hace falta URL nueva |
| PB-02 | Tiempo hasta detectar datos desactualizados | Durante PB-01, consultar Inicio y el estado del bus cada minuto | El bus deja de figurar con «GPS reciente» en ≤ 5 min + 1 min de cron |
| PB-03 | Conservación de posiciones pendientes y recepción posterior | *Offline buffering* activo: 10 min sin conectividad y restablecer. Esperar la conciliación horaria (o *Recuperar posiciones atrasadas*) y comparar con *Calidad ▸ Medir completitud Traccar* | Completitud ≥ 99 % por dispositivo y 0 duplicados. **Ya automatizada** (§13.5) con Traccar simulado y con Traccar real; falta la versión con teléfono |
| PB-04 | Ausencia de duplicados | Tras PB-03, sincronizar a mano tres veces | 0 duplicados por `traccar_position_id`; los logs registran duplicados descartados |
| PB-05 | Odoo durante la caída del túnel | Durante PB-01, abrir Inicio, Buses en vivo y el dashboard en `localhost` y medir el tiempo | Odoo responde (el túnel solo publica el receptor GPS); la sincronización sigue OK porque Odoo llega a Traccar por la red interna |
| PB-06 | Suspensión del servidor | Suspender el portátil 5 min y reanudar | Registrar si `cloudflared` reconecta o responde `Tunnel not found` (hoy no está demostrado) |

### 9.6 PDCA (disponibilidad de la conexión externa)

| Fase | Contenido |
| :-- | :-- |
| **PLAN** | Meta: ningún corte por suspensión durante el trabajo de campo y recuperación ≤ 5 min. Línea base del 27/11: 3 URL en un día; cortes de 20 y 53 min coincidentes con suspensiones. |
| **DO** | (1) Plan de energía del servidor sin suspensión con corriente durante las pruebas y «cerrar la tapa: no hacer nada». (2) Lista de verificación antes de salir (túnel vivo, prueba estática 8.5). (3) Procedimiento de reconfiguración rápida en `GUIA_CLOUDFLARE.md`. |
| **CHECK** | Pendiente: ejecutar PB-01, PB-02 y PB-06 y repetir un día de campo contando cortes y URL usadas. |
| **ACT** | Si se confirma, estandarizar el plan de energía. La solución definitiva es un túnel con nombre (perfil `tunel-fijo`) o un servidor permanente (§12). |

### 9.7 Relación con ISO/IEC 25010
| Subcaracterística (Fiabilidad) | Hallazgo |
| :-- | :-- |
| *Disponibilidad* | El receptor GPS público dejó de estar disponible en cada suspensión del servidor |
| *Tolerancia a fallos* | Traccar Client conservó las posiciones (*buffering*) y Odoo siguió funcionando en local; pero D-11 hizo que Odoo no importara las posiciones atrasadas |
| *Recuperabilidad* | La Quick Tunnel no se recupera: exige URL nueva y reconfigurar cada teléfono |
| *Madurez* | Infraestructura de demostración (portátil + Quick Tunnel), no de producción |

## 10. Verificación del cuarto ciclo (caso C) — 28/11/2026

Se repitió la medición de §7.3 con `scripts/medir_formularios.py` sobre el código actual (BD desechable `sgmtb_cierre`)
y sobre el anterior (`37fa458`, BD `sgmtb_test`). Los resultados son idénticos a los del 27/11
(`docs/evidencias/medicion_formularios_20261128.txt`):

| Formulario | Campos visibles | Obligatorios sin valor por defecto |
| :-- | :-: | :-: |
| Bus | 61 → **15** | 1 → 1 (`model_id` → `license_plate`) |
| Recorrido | 55 → 54 | 5 → **4** |
| Parada | 6 → 5 | 4 → **3** |

El script reproduce los conteos de campos. Las entradas mínimas (12 → 5 datos, 3 → 2 formularios, 3 → 0 cambios de
pestaña) salen del recorrido de los formularios descrito en §7.3, no del script. **Son mediciones de la interfaz: no se
ha hecho ninguna evaluación con usuarios reales** (tiempo por tarea, errores, satisfacción). Esa evaluación es el
siguiente paso del ciclo: 3–5 personas ajenas al desarrollo, tarea «registrar un bus con GPS y programar su
recorrido», midiendo tiempo, errores y cuestionario SUS.

Regresión del 28/11 en `sgmtb_cierre`: Odoo 119/119 (incluida `test_vehiculo_de_flota_no_es_bus`), interfaz 7/7,
pytest 128/128. En `transporte_dev`, los 5 autos de demostración de Flota (ids 1–5) ya no son buses, siguen activos y no
tienen viajes, posiciones ni incidencias. Los 12 indicadores de los recorridos simulados no cambiaron.

**ISO/IEC 25010:** *usabilidad · operabilidad* (61 → 15 campos) y *protección frente a errores* (llegada calculada,
choques de horario); *mantenibilidad · modificabilidad* (un solo cálculo del estado de la flota) y *capacidad de
prueba* (13 pruebas de regresión nuevas).

## 11. Pareto — estado actual

**Incidencias detectadas por el sistema** (`transporte_dev`, 01–30/11/2026, 38 incidencias):

| Tipo | N | % | % acumulado |
| :-- | :-: | :-: | :-: |
| Retraso en parada | 17 | 44,7 | 44,7 |
| Parada omitida | 9 | 23,7 | 68,4 |
| Retraso en la salida | 3 | 7,9 | 76,3 |
| Diferencia tiempo estimado/real | 2 | 5,3 | 81,6 |
| Recorrido incompleto | 2 | 5,3 | 86,8 |
| Retraso en la llegada | 2 | 5,3 | 92,1 |
| Adelanto en parada | 1 | 2,6 | 94,7 |
| Desviación de la ruta | 1 | 2,6 | 97,4 |
| Pérdida de señal GPS | 1 | 2,6 | 100 |

22 son simuladas y 16 provienen de los dos recorridos de prueba de METRICAS.md §5.1: este Pareto mezcla escenarios de
prueba con pruebas funcionales, no servicio real.

**Incidentes de operación recientes (casos A y B, D-11): no se hace Pareto.** Hay una sola observación del caso A, un
día con 3 cortes del caso B y una ocurrencia de D-11: son muy pocas para priorizar por frecuencia y sus impactos se
miden en unidades distintas (minutos sin servicio, posiciones no importadas). Se priorizan por criterio —D-11 primero,
porque pierde datos sin aviso— hasta reunir observaciones de los próximos días de campo.

## 12. Mejoras futuras y alcance (no implementadas)

Odoo ya tiene usuarios, grupos y sesiones. La extensión consiste en **dar acceso remoto seguro y continuo** a lo que
existe, no en crear otro sistema de usuarios ni un portal público.

> El túnel actual (`cloudflared-gps`) publica **solo el receptor GPS de Traccar** (`traccar:5055`, protocolo OsmAnd).
> La interfaz web de Odoo **no** está publicada: se usa en `localhost:8070` del servidor.

| Mejora | Motivo | Estado |
| :-- | :-- | :-- |
| Hosting permanente de Odoo y Traccar (VPS o equipo dedicado) | Caso B: el portátil se suspende | Futuro |
| Disponibilidad continua (sin suspensión, reinicio automático, monitoreo del túnel con alerta) | Caso B | Futuro |
| Dominio propio y túnel con nombre (perfil `tunel-fijo`, ya previsto en `docker-compose.yml`) | URL estable; no reconfigurar teléfonos | Futuro |
| HTTPS y control de acceso para usuarios externos de Odoo (Cloudflare Access u otro proxy autenticado delante del login de Odoo; 2FA) | Consulta remota segura | Futuro |
| Protección de las ubicaciones (solo usuarios autenticados, retención limitada del historial, sin datos personales del conductor) | Privacidad | Futuro |
| Resiliencia ante cortes: conciliación horaria (D-11) | Casos B y D-11 | **Implementada** (§13) |
| Alerta de túnel caído y reenvío inmediato configurado en Traccar | Caso B | Futuro |

## 13. Quinto ciclo PDCA — D-11: completitud de la sincronización Traccar → Odoo (28/11/2026)

> Corrección autorizada por el equipo el 28/11/2026 tras el análisis de §9.4. Sustituye el estado «analizado, no
> corregido» de esa sección.

### 13.1 Problema y causa raíz
Traccar guardaba 1 356 posiciones de los tres dispositivos; Odoo tenía 497 (completitud 14,0 %, 100 % y 38,6 % por
dispositivo, `METRICAS.md` §5.4). Las 859 que faltaban tenían hora GPS del 24 al 26/11 y Traccar las recibió el 27/11:
el teléfono las guardó sin conexión (*offline buffering*) y las envió al configurarse una URL de túnel nueva (caso B).

**Causa raíz (verificada en el código):** `fleet_vehicle._fecha_desde_sync` pedía a Traccar
`GET /api/positions?from=<última hora GPS guardada − 1 min>`. La API filtra por **hora GPS** (`fixTime`), no por hora
de recepción, así que una posición que llega tarde con hora antigua queda siempre fuera de la ventana. Con un bus sin
posiciones previas, la ventana era de 24 h. Ninguna ejecución posterior volvía a mirar atrás.

**Por qué no se detectó antes:**
- La integridad mide la validez de lo guardado y la exactitud compara lo guardado contra Traccar (Odoo → Traccar);
  ninguna mide lo que nunca llegó.
- Las pruebas usaban un cliente simulado que devolvía todas las posiciones sin filtrar por fecha, a diferencia de la
  API real.

**Precaución adicional investigada (reenvío/webhook).** El desarrollador de Traccar confirma que el reenvío de
posiciones (`forward.type=json`) ocurre **antes** de guardarlas, por lo que `position.id` llega como 0
(<https://www.traccar.org/forums/topic/traccar-not-forwarding-positionid/>, respuesta «Yes» a «Are positions sent before
being saved…?»; no hay opción de configuración que lo cambie). Con el código anterior, `parse_posicion` aceptaba el id 0:
la primera posición reenviada se habría guardado con `traccar_position_id = 0` y, por la restricción UNIQUE, **todas las
siguientes se habrían descartado como duplicadas**. Es un segundo defecto latente (el reenvío no estaba configurado en
este despliegue, así que no llegó a producir pérdidas).

### 13.2 Ishikawa

![Ishikawa D-11](presentacion/img/ishikawa_d11.svg)

| Categoría | Causa | Estado |
| :-- | :-- | :-- |
| Método | Sincronización incremental por hora GPS desde la última posición − 1 min | Verificada (código) |
| Método | Sin conciliación periódica con ventana amplia | Verificada |
| Medición | Integridad y exactitud no miden completitud; la exactitud solo compara Odoo → Traccar | Verificada |
| Diseño de datos | La API filtra por `fixTime`; la primera sincronización mira solo 24 h | Verificada (código y API) |
| Dispositivo | *Offline buffering* envía días después con hora GPS antigua | Verificada (859 posiciones con `serverTime − fixTime` de 1 a 3 días) |
| Pruebas | El cliente simulado no filtraba por fecha como la API real | Verificada (`_sync` de `test_gps_integracion.py`) |
| Pruebas | Ningún escenario de corte y reenvío en el plan de pruebas | Hipótesis de proceso |
| Entorno | Cortes del túnel por suspensión del servidor (caso B) | Verificada; es el disparador, no la causa |

### 13.3 PLAN
- **Indicador:** completitud Traccar → Odoo = posiciones de Traccar presentes en Odoo (por id definitivo) /
  posiciones en Traccar × 100, por dispositivo. Medición **complementaria**: no sustituye a los 12 indicadores.
- **Línea base (28/11, `transporte_dev`):** 14,0 % / 100 % / 38,6 %; 859 posiciones faltantes.
- **Meta:** completitud ≥ 99 % por dispositivo y 0 duplicados, sin alterar posiciones existentes ni asociar las
  recuperadas a recorridos ya cerrados.
- **Decisiones:**
  1. Prioridad a la **conciliación periódica** con ids definitivos de la API (no depende de configurar Traccar).
  2. El webhook solo como vía rápida y **sin confiar en el id del reenvío**.
  3. Recuperación histórica primero en una **base independiente**; `transporte_dev` solo tras respaldo y aprobación.

### 13.4 DO
| Cambio | Archivo |
| :-- | :-- |
| Lógica pura: `id_definitivo`, `ventanas` (tramos de 24 h), `completitud`, `fuera_de_orden` | `transporte_gps_traccar/lib/conciliacion.py` |
| La API exige id definitivo (> 0); el reenvío acepta id 0 pero el llamador no lo registra con ese id | `lib/traccar_parser.py` |
| `_conciliar_traccar(desde, hasta)`: recorre la ventana por tramos, compara por id definitivo, importa solo lo que falta (hora GPS original), registra el log con origen *Conciliación* y «ya presentes» (no son duplicados) | `models/fleet_vehicle.py` |
| Cron **horario** `_cron_conciliar_traccar` (ventana configurable, 7 días por defecto); botón «Recuperar posiciones atrasadas» y `recuperar_historial_traccar(desde, hasta)` solo para gestores | `models/fleet_vehicle.py`, `data/ir_cron.xml`, vistas, ajustes |
| Webhook: si el id no es definitivo, no registra nada y consulta la API con la sincronización normal del bus (ids definitivos). Si Traccar aún no la guardó, la trae el cron del minuto siguiente o la conciliación | `models/fleet_vehicle.py` (`procesar_webhook`) |
| Posiciones fuera de orden: solo se asocian al recorrido **en curso** y si son posteriores a su salida real; si llegan tarde, la geocerca se recalcula sobre la secuencia completa y ordenada (solo marca paradas pendientes). Nunca se asocian a recorridos cerrados | `_procesar_posiciones_nuevas` |
| Medición complementaria «Completitud Traccar → Odoo» (menú *Calidad ▸ Medir completitud Traccar* y panel en la pestaña Software del dashboard, aparte de los 4 indicadores) | `transporte_calidad` |
| Pruebas: 25 pytest, 13 Odoo de conciliación/webhook (con un Traccar simulado que **filtra por hora GPS** como la API real) y 3 de completitud | `tests/pytest/test_conciliacion.py`, `tests/test_conciliacion.py`, `transporte_calidad/tests/test_completitud.py` |

### 13.5 CHECK

**Pruebas automatizadas (28/11/2026, BD desechable `sgmtb_d11`, `scripts/ejecutar_pruebas.sh`):** pytest 153/153
(79 + 74; `lib/conciliacion.py` con 100 % de cobertura), Odoo 135/135, rendimiento 1/1 (máx. 243 ms), interfaz 7/7 sin
saltadas y en vivo **3/3** contra Traccar 6.17.0 real. La primera ejecución dio 1 fallo **de la propia prueba** (una
posición exactamente en el borde de la ventana de 2 días del cron); se movió 10 min dentro y no se tocó el código.

| Comprobación | Prueba | Resultado |
| :-- | :-- | :-- |
| Reproduce el defecto: la sincronización de cada minuto no ve posiciones atrasadas | `test_pb03_reproduce_d11_y_la_conciliacion_recupera` (Traccar simulado que filtra por hora GPS) y `test_03_pb03_…` (**Traccar real**) | 0 nuevas antes de conciliar |
| Recupera y conserva la hora GPS original | mismas | 5/5 (simulado) y 1/1 (real) con su hora GPS |
| Sin duplicados; idempotente | `test_idempotente_y_sin_duplicados`, `test_bordes_de_tramo_no_duplican`, `test_reenvios_repetidos_son_idempotentes` | 2.ª pasada: 0 nuevas; borde entre tramos: 1 registro |
| No asocia a recorridos cerrados ni anteriores a la salida | `test_recorrido_cerrado_no_recibe_posiciones_tardias`, `test_atrasadas_no_se_asocian_…` | `viaje_id` vacío |
| Última ubicación no retrocede | `test_atrasadas_no_se_asocian_…_ni_mueven_la_ultima_ubicacion` | Sin cambio |
| Fuera de orden dentro del recorrido en curso | `test_fuera_de_orden_dentro_del_viaje_marca_la_parada_con_su_hora_gps` | La parada pendiente se marca con la hora GPS de la posición atrasada; la ya atendida no cambia |
| Webhook con id 0 | `test_id_cero_no_se_registra_con_ese_id_y_se_consulta_la_api`, `test_aun_no_guardada_en_traccar_…` | Nunca se guarda `traccar_position_id ≤ 0`; si Traccar aún no la guardó, la trae la sincronización siguiente |
| Cron con ventana configurable; errores de Traccar | `test_cron_respeta_la_ventana_configurada`, `test_error_de_traccar_queda_en_el_log` | Ventana respetada; error en el log sin excepción |
| Solo gestores pueden lanzar la recuperación | `test_recuperar_historial_solo_gestores` | AccessError para el perfil de consulta |
| Medición de completitud aparte de los 12 indicadores | `test_completitud.py` (3) | 50 % → 100 %; los 4 indicadores de software no cambian |

**Recuperación histórica en una base independiente** (`sgmtb_recuperacion`, restaurada del respaldo
`backups/pre_d11_2026-11-28.dump`; evidencia `docs/evidencias/d11_recuperacion_sgmtb_recuperacion_20261128.txt`):

| Indicador | Antes | Después |
| :-- | :-: | :-: |
| Completitud dispositivo 1 / 2 / 3 | 14,03 % / 100 % / 38,64 % | **100 % / 100 % / 100 %** |
| Completitud total | 36,65 % (497/1 356) | **100 % (1 356/1 356)** |
| Posiciones en Odoo | 1 941 | 2 800 (+859: 435 del disp. 1 y 424 del disp. 3) |
| Recuperadas idénticas a Traccar (hora GPS, coordenadas, velocidad, dispositivo) | — | **859/859** |
| Rango de hora GPS de las recuperadas | — | 24/11 17:18 a 26/11 21:32 UTC (original) |
| Duplicados por `traccar_position_id` | 0 | **0** |
| Recuperadas asociadas a un recorrido | — | **0** |
| Última ubicación de cada bus | sin cambio | sin cambio (posiciones 1113, 1356 y 1344) |
| Exactitud Traccar ↔ Odoo (todas las reales) | 100 % (muestra 150) | **100 % (1 356/1 356)** |
| Segunda pasada | — | 0 nuevas |
| 12 indicadores (todos / reales / simulados, 01–30/11) | — | **Sin cambios** |
| Duración de la recuperación (01/11 a hoy, tramos de 24 h) | — | 1,2–1,5 s por bus |

Los 12 indicadores no cambian porque ninguna posición recuperada pertenece a un recorrido. La integridad sigue en
100 %, ahora sobre 2 800 posiciones.

#### 13.5.1 Aplicación en la base principal `transporte_dev` (29/11/2026)

Autorizada por el equipo el 29/11. Evidencia: `docs/evidencias/d11_aplicacion_transporte_dev_20261129.txt`. Estos
resultados son de la **base principal**; los de la tabla anterior son de la copia `sgmtb_recuperacion` (28/11).

**Procedimiento.**
1. Línea base por id definitivo **antes** de tocar la base (Traccar no había recibido posiciones nuevas desde el 27/11:
   la línea base coincidió con la del 28/11). Los KPI previos se calcularon con el código anterior (`7faaf30`), porque
   el servidor ya montaba `ef3ee44` y sin `-u` faltaba una columna.
2. Respaldo nuevo `backups/pre_aplicacion_d11_2026-11-29.dump` (catálogo legible, base `transporte_dev`, 1 941
   posiciones, 14 recorridos y 38 incidencias dentro del respaldo); se conserva también `pre_d11_2026-11-28.dump`.
3. `-u transporte_gps_traccar,transporte_calidad --stop-after-init` sin errores ni advertencias (Odoo recargó
   también `transporte_ui`, que depende de ambos y no tiene cambios) y `docker restart odoo16_web` (sin recrearlo).
4. **Primera pasada — automática.** El cron horario nuevo se crea con la próxima ejecución en la hora del `-u`, así
   que corrió al reiniciar el servidor (12:27 UTC), antes de la recuperación manual. Con su ventana de 7 días
   importó las 859 posiciones (435 + 0 + 424), sin errores, duplicados ni rechazos, en 0,3–0,8 s por bus.
5. **Segunda pasada — manual** `recuperar_historial_traccar('2026-11-01')`, con los crons de sincronización
   bloqueados para no ejecutarse a la vez: 1 356 consultadas, 1 356 ya presentes, **0 importadas** (1,4 s por bus).

| Verificación | Antes (línea base 29/11) | Después |
| :-- | :-: | :-: |
| V1 · Completitud disp. 1 / 2 / 3 | 14,03 % / 100 % / 38,64 % | **100 % / 100 % / 100 %** |
| V1 · Completitud total (por id definitivo) | 36,65 % (497/1 356) | **100 % (1 356/1 356)**; conjunto importado = los 859 ids faltantes |
| Posiciones en Odoo (reales / simuladas) | 1 941 (497 / 1 444) | 2 800 (1 356 / 1 444) |
| V2 · Exactitud de las recuperadas (dispositivo, hora GPS, coordenadas, velocidad) | — | **859/859**; hora GPS original 24/11 17:18 – 26/11 21:32 UTC |
| V2 · Exactitud de todas las reales (medición oficial) | 100 % (muestra 150) | **100 % (1 356/1 356)** |
| V3 · Duplicados por `traccar_position_id` | 0 | **0** |
| V4 · Segunda conciliación | — | **0 nuevas** |
| V5 · Recorridos (estados, paradas, asociaciones previas) | 14; huellas registradas | Huellas **idénticas**; 0 recuperadas asociadas a un recorrido |
| V6 · Última ubicación de cada bus | Traccar 1113 / 1356 / 1344 | **Sin cambio** |
| V7 · 12 indicadores (todos / reales / simulados, 01–30/11; 12 / 2 / 10 evaluados) | ver §5.3 de METRICAS | **Sin cambios** (también el tiempo de respuesta) |
| V8 · Crons 1 min, conciliación 1 h, webhook con id 0 | — | Activos sin errores; webhook con id 0 no registra nada y consulta la API |
| V9 · Inicio, Buses en vivo, Rutas, Recorridos, Historial GPS, Dashboard (gestor) | — | OK, sin errores |

**V10 · Pruebas automatizadas tras la aplicación** (BD desechable `sgmtb_d11_aplicacion`, mismo código):
pytest 153/153, Odoo 135/135, rendimiento 1/1 (máx. 286 ms), interfaz 7/7 sin saltadas y en vivo 3/3 contra Traccar
6.17.0 real. La prueba **PB-03** automatizada (Traccar simulado y Traccar real) pasa: la sincronización de cada minuto
no ve la posición atrasada y la conciliación la recupera con su hora GPS original. La **PB-03 física con el teléfono
sigue sin ejecutarse** (§9.5).

**Resultado del CHECK en la base principal:** meta cumplida (completitud ≥ 99 % por dispositivo → 100 %, 0
duplicados, sin alterar registros previos ni recorridos cerrados, 12 indicadores sin cambios).

### 13.6 ACT
- Cron horario de conciliación (7 días) como estándar; la sincronización de cada minuto sigue siendo la vía rápida.
- **No configurar el reenvío de Traccar como fuente de identidad**: si se activa `forward.type=json`, el webhook ya
  ignora el id 0 y consulta la API. Recomendación: no activarlo mientras el cron cubra la latencia (≤ 1 min).
- La medición «Completitud Traccar → Odoo» se ejecuta después de cada día de campo, junto con la exactitud.
- Los clientes simulados de las pruebas deben **filtrar como la API real** (`TraccarFalso`): así este defecto se
  habría detectado antes.
- `transporte_dev`: **aplicado el 29/11/2026** tras la aprobación del equipo y un respaldo nuevo (§13.5.1). Queda como
  estándar operativo la conciliación horaria; la recuperación manual (*Recuperar posiciones atrasadas*) solo para
  ventanas mayores a 7 días.
- Lección de la aplicación: un cron nuevo creado por `-u` queda con la próxima ejecución en la hora de la actualización
  y corre en cuanto se reinicia el servidor. En futuras actualizaciones con crons de datos, tomar la línea base **antes**
  del `-u` (como se hizo) y contar con que el cron actuará primero.

### 13.7 Relación con ISO/IEC 25010
| Subcaracterística | Antes → después |
| :-- | :-- |
| Fiabilidad · *recuperabilidad* | Las posiciones que llegaban tarde se perdían para Odoo → se recuperan de forma automática (cron) o manual |
| Fiabilidad · *tolerancia a fallos* | Un reenvío con id 0 habría bloqueado el registro de posiciones → se ignora el id y se consulta la API |
| Adecuación funcional · *completitud / corrección* | Completitud 36,65 % → 100 % sin alterar registros previos |
| Mantenibilidad · *capacidad de prueba* | Traccar simulado que filtra por fecha + prueba contra Traccar real |


## 14. Validación en campo con finalización automática por GPS (`VJ/2026/00083`, 29/11/2026)

El 29/11/2026 se ejecutó el recorrido real `VJ/2026/00083` sobre la ruta `prueba-erick` (`Bus - Erick`, desplazamiento a pie con el teléfono como dispositivo Traccar Client conectado al túnel Cloudflare).

- **Comportamiento verificado:**
  - Salida real: `11:30:40` ECT; llegada real: `11:53:24` ECT (`22 min 44 s`).
  - Detección automática de **3 de 4 paradas** (Presidencial `+1,6 min`, Av. Cervantes `+1,5 min`, Estadio de Huachi `-6,6 min`), conservando los horarios GPS.
  - Identificación automática de parada omitida (**Río Cutuchi-UTA**) y veredicto **INCUMPLE** con **4 incidencias** (`perdida_senal`, `adelanto_parada`, `parada_omitida`, `diferencia_tiempo`).
  - **Finalización automática por GPS** al detectar la llegada a la última parada (`metodo_finalizacion = 'gps'`, 48 m del punto, sin clic manual).
- **Observación de mejora continua:** se registró un hueco de señal GPS de `11,4 min` (`INC-00056`, `perdida_senal`), lo que reafirma la necesidad de mantener el intervalo de Traccar Client en `≤ 30 s` y sin ahorro de batería en el teléfono durante las pruebas de campo.
- **Evidencias:** `docs/evidencias/recorrido_vj2026_00083_20261129.txt` y capturas `vj2026_00083_*_20261129.png`. Se conserva `VJ/2026/00080` («Jorge-prueba 1», 27/11, marcado manual) como evidencia previa diferenciada.

### 14.1 Cierre de verificación y actuación PDCA sobre el análisis final de SonarQube (29/11/2026)

En continuidad con la disciplina de verificación estática y mantenibilidad establecida en el segundo ciclo PDCA (§5), el análisis final de SonarQube ejecutado el **29/11/2026** sobre el commit `fcaf32b` aporta evidencia en las etapas **CHECK** y **ACT**:

- **CHECK (verificación):** el panel *Overall Code* confirma cobertura sobre `lib/` de **97,6 %**, duplicación de **0,2 %**, **0** *Security Hotspots* y mantenibilidad **A** (69 hallazgos). En Seguridad (**B**, 2 hallazgos) y Fiabilidad (**C**, 3 hallazgos), todos los avisos corresponden exclusivamente al uso de `pytz` (`python:S6890` en `simulacion.py` y `transporte_consulta_publica.py`) y a `parseInt` en `dashboard.js` (`javascript:S7773`), sin defectos funcionales ni vulnerabilidades explotables en los flujos verificados. El estado del Quality Gate queda pendiente de verificación por falta de token de acceso a la API local.
- **ACT (actuación):** se estandariza como decisión técnica **mantener temporalmente `pytz`** por compatibilidad con Odoo 16 (sujeto a validación posterior ante una eventual migración a `zoneinfo`), sin clasificar el hallazgo como falso positivo ni alterar código operativo en el cierre, y se registra `Number.parseInt()` en `dashboard.js` como mejora menor pendiente para el próximo mantenimiento.
