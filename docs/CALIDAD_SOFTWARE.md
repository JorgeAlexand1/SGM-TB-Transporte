# Evaluación de Calidad del Software — ISO/IEC 25010 y SonarQube (Actividad 9)

## 1. Relación con ISO/IEC 25010

| Característica | Subcaracterística | Evidencia en SGM-TB | Resultado |
| :--- | :--- | :--- | :--- |
| **Adecuación funcional** | Completitud | 24 RF y 15 RNF trazados a pruebas y evidencias (`TRAZABILIDAD.md`) | Casos CP-01 a CP-51 en la matriz; CP-36 (línea base de D-11) falló y quedó corregido por CP-37/CP-41; los demás aprobados |
| | Corrección | Fórmulas de KPIs verificadas contra registros (CP-11) y ejemplo del enunciado 08:15→08:23 (CP-05) | Correcto |
| | Pertinencia | Inicio y dashboard responden las 11 preguntas del enunciado (`GUIA_DEMOSTRACION.md`) | Sí |
| | Corrección – finalización automática (29/11) | El recorrido se cierra con la **hora GPS** de llegada a la última parada (antes, la hora del clic del administrador): el retraso de llegada y la duración real reflejan la llegada física. Misma evaluación que la finalización manual | CP-42, CP-48 |
| **Eficiencia de desempeño** | Comportamiento temporal | Dashboard 29 ms con 60 recorridos; reevaluar 60 viajes / 8 664 posiciones 270 ms (CP-16, 28/11/2026); en `transporte_dev` 21,07 ms de media, p95 44 ms (15 mediciones al 29/11) | Cumple RNF-03 (< 3 s) |
| | Utilización de recursos | Campos almacenados para agregaciones; consultas indexadas por fecha/bus/viaje | — |
| **Compatibilidad** | Interoperabilidad | Traccar API REST + forward JSON; Traccar Client por OsmAnd sobre HTTPS (túnel) | Verificado de extremo a extremo con Traccar 6.17 real (CP-24) |
| **Usabilidad** | Reconocibilidad / protección frente a errores | Datos simulados con cinta e insignia; filtros reales/simulados; interfaz en español (es_EC); menús por perfil; llegada calculada y choques de horario. Finalización automática con salvaguardas contra cierres accidentales (pasar cerca del destino al salir, llegar demasiado pronto, posiciones antiguas, fuera de orden, duplicadas o provisionales) | CP-17, CP-22, CP-26, CP-30, CP-44, CP-45 |
| | Operabilidad / accesibilidad (29/11) | El conductor no usa Odoo (solo Traccar Client) y no tiene que finalizar; estudiantes consultan buses y horarios sin cuenta en una página de una columna para el celular, con avisos de información desactualizada | CP-42, CP-49 |
| | Operabilidad | Formulario de bus 61 → 15 campos; registro + programación 12 → 5 datos (medición de interfaz, sin usuarios reales) | CP-35, `MEJORA_CONTINUA.md` §7 y §10 |
| **Fiabilidad** | Madurez | 0 fallos en 165 pruebas Odoo + 175 pytest + 7 de interfaz + 3 en vivo (29/11, BD desechable); SonarQube (29/11, `fcaf32b`): Fiabilidad **C** (3 hallazgos: `pytz` en 2 archivos y `parseInt` en `dashboard.js`, sin defectos funcionales) | `PLAN_PRUEBAS.md` §3 |
| | Disponibilidad | El receptor GPS público (Quick Tunnel) se perdió en las 3 suspensiones del servidor del 27/11 | Caso B, `MEJORA_CONTINUA.md` §9 |
| | Tolerancia a fallos | Traccar caído → log con error y el cron sigue (4 fallos el 26/11, recuperados solos); cada bus se sincroniza aislado (savepoint). Un error al finalizar automáticamente no impide guardar posiciones; el administrador puede finalizar a mano | tests GPS, CP-47 |
| | Recuperabilidad | Traccar Client guarda las posiciones sin conexión; desde D-11 la conciliación horaria las importa (completitud 100 % en `transporte_dev`, 29/11); la Quick Tunnel sigue exigiendo URL nueva | CP-41, `MEJORA_CONTINUA.md` §13 |
| | Integridad de datos | UNIQUE de posiciones (0 duplicados en `transporte_dev`), integridad 100 %, exactitud 100 % (1 356 posiciones reales), completitud 100 % tras D-11. Una posición atrasada o con id provisional no cierra un recorrido | CP-14, CP-19, CP-41, CP-45, CP-47 |
| **Seguridad** | Confidencialidad | RBAC (Consulta / Administrador; botones del recorrido solo para el administrador); defecto D-02 corregido. Consulta pública: el anónimo no tiene permisos sobre modelos, solo GET, datos en lista blanca (sin coordenadas de buses, ids de dispositivos, conductores, logs ni tokens), backend con login. SonarQube (29/11, `fcaf32b`): Seguridad **B** (2 hallazgos por uso de `pytz`), **0** Security Hotspots | CP-18, CP-49–CP-51 |
| | Autenticidad | Webhook con Bearer en tiempo constante; 401 sin token | tests GPS |
| | Responsabilidad | Chatter con seguimiento en viajes e incidencias; incidencias automáticas no borrables; cada recorrido guarda si lo finalizó el GPS o el administrador (`metodo_finalizacion`) y un mensaje con la posición Traccar de llegada | CP-15, CP-42 |
| **Mantenibilidad** | Modularidad | 4 módulos con dependencias unidireccionales; lógica pura en `lib/`; una función por regla de detección | — |
| | Capacidad de prueba | Cobertura `lib/` en SonarQube **97,6 %** (29/11, `fcaf32b`; `finalizacion.py` 100 % en pytest); reglas de finalización en funciones puras probadas con pytest; `scripts/ejecutar_pruebas.sh` | — |
| | Analizabilidad / modificabilidad | SonarQube (§2, 29/11, `fcaf32b`): mantenibilidad **A** (69 hallazgos), duplicación **0,2 %**; tolerancias parametrizadas sin tocar código | — |
| **Portabilidad** | Instalabilidad | Docker Compose; perfiles `tunel` y `tunel-fijo` | `GUIA_INSTALACION.md` |

## 2. SonarQube

`sonar-project.properties` limita el análisis al código propio (`transporte_core`, `transporte_gps_traccar`,
`transporte_calidad`, `transporte_ui`, `scripts`), excluye los addons de otras asignaturas y la librería incluida
`static/lib` (Leaflet). La cobertura se importa desde los XML que genera `scripts/ejecutar_pruebas.sh`.

```bash
# 1. Servidor efímero (no reutiliza volúmenes de otros proyectos)
docker network create sgmtb_sonar
docker run -d --rm --name sgmtb_sonarqube --network sgmtb_sonar -p 127.0.0.1:9000:9000   -e SONAR_ES_BOOTSTRAP_CHECKS_DISABLE=true sonarqube:community
# 2. http://localhost:9000 (admin/admin, obliga a cambiarla) -> My Account -> Security -> Generate Token
# 3. Cobertura + análisis. El repo se monta en SU MISMA RUTA: los XML de cobertura traen rutas absolutas
#    y con "-v $PWD:/usr/src" SonarQube no los resuelve (cobertura 0 %). La URL usa la IP del contenedor
#    porque Java rechaza nombres de host con "_".
bash scripts/ejecutar_pruebas.sh
IP=$(docker inspect -f '{{(index .NetworkSettings.Networks "sgmtb_sonar").IPAddress}}' sgmtb_sonarqube)
docker run --rm --network sgmtb_sonar -e SONAR_HOST_URL=http://$IP:9000 -e SONAR_TOKEN=<token>   -v "$PWD:$PWD" -w "$PWD" sonarsource/sonar-scanner-cli -Dsonar.projectBaseDir="$PWD"
```

**En Windows (procedimiento usado el 28/11/2026).** Los XML de cobertura traen rutas `C:\Users\…`, que un escáner Linux no
resuelve. Se generó una copia con la ruta del contenedor y se pasó al escáner, con el repositorio montado en `/usr/src`:

```bash
sed "s#<source>[^<]*</source>#<source>/usr/src/addons/<modulo>/lib</source>#" backups/coverage-<modulo>.xml > backups/sonar/coverage-<modulo>.xml
# ... sonar-scanner-cli -Dsonar.projectBaseDir=/usr/src \
#   -Dsonar.python.coverage.reportPaths=backups/sonar/coverage-transporte_gps_traccar.xml,backups/sonar/coverage-transporte_calidad.xml
```

### Línea base (20/11/2026 · SonarQube Community 26.8 · evidencia `docs/evidencias/sonarqube_20261120.json`)

| Métrica SonarQube | Valor | Interpretación / acción |
| :--- | :--- | :--- |
| Quality Gate | **Aprobado** (Sonar way: cobertura nueva 100 % ≥ 80, duplicación nueva 0 % ≤ 3, 0 incidencias nuevas) | — |
| Bugs / Reliability rating | **0 / A** | 1.ª pasada: 3 (`python:S1244`, igualdad de floats). Corregidos: exactitud Traccar ↔ Odoo compara conteos enteros (`iguales == verificadas`) y el punto nulo GPS (0, 0) usa tolerancia `CERO_GPS`. |
| Vulnerabilities / Security rating | **0 / A** | 1.ª pasada: 3 `xml:S2068` en la vista de ajustes Traccar. **Falsos positivos**: `password="True"` solo enmascara el campo; los valores se guardan en `ir.config_parameter`. Excluidos de forma explícita y justificada en `sonar-project.properties`. |
| Security Hotspots | **0** (rating A) | SonarQube no marcó el webhook (`auth='none'`, `csrf=False`), los `sudo()` ni el SQL fijo; se justifican igualmente abajo. |
| Code Smells / Maintainability rating | **64 / A** · deuda 312 min (**0,2 %**) | Ver desglose. Tras los refactors del PDCA 2 (`evaluar_viaje` y `generar_recorrido`): 66 → 64 smells, 369 → 312 min. |
| Cobertura (`lib/`, lógica pura) | **97,2 %** | pytest-cov con ramas; modelos/vistas se validan con el runner de Odoo (95 pruebas + 5 de interfaz). |
| Duplicaciones | **0,3 %** de líneas | — |
| Tamaño | 6 699 líneas de código, 89 archivos, complejidad ciclomática 824 | — |

**Desglose de los code smells de la línea base (20/11) y decisión:**

| Regla | N | Decisión |
| :--- | :-: | :--- |
| `python:S9073` aserciones compuestas en tests pytest | 21 | Se mantienen: comparan tuplas de resultado en una sola aserción, con mensaje de diferencia completo de pytest. |
| `python:S117` nombres de variables locales | 18 | Se mantienen: convención de Odoo (`Viaje = self.env['transporte.viaje']` para modelos). |
| `python:S1192` literal repetido (nombres de modelo) | 11 | Se mantienen: `self.env['modelo']` es el idioma de Odoo; una constante por modelo reduciría la legibilidad. |
| `python:S3776` complejidad cognitiva > 15 | 4 | `reglas.evaluar_viaje` (46) y `simulador.generar_recorrido` (31) **se refactorizaron** y salieron de la lista (`docs/MEJORA_CONTINUA.md §5`). Quedan el script auxiliar `cargar_datos_demo` (29, no forma parte del sistema) y tres de 17–21, cubiertos por pruebas. |
| `javascript:S3358` / `S6661` (ternarios anidados, `Object.assign`) | 5 | Corregidos en el código nuevo (Inicio, mapa de rutas); quedan en `dashboard.js` (estilo, sin impacto). |
| Otros (`pytz`, import, `parseInt`, encadenamiento opcional, test de excepción) | 5 | `pytz` lo usa Odoo 16 para zonas horarias. El import «sin uso» de `branding.js` es intencional: obliga a registrar el menú de usuario antes de quitarle los enlaces a odoo.com. Resto menor. |

### Resultados actuales (28/11/2026 · evidencia `docs/evidencias/sonarqube_20261128.json`)

Código analizado: commit `85f3201` (simplificación) más las correcciones D-12 y D-13 de los scripts. Servidor efímero
**SonarQube Community 26.3** (la imagen disponible en el equipo); la línea base del 20/11 usó la 26.8. Las versiones aplican
conjuntos de reglas algo distintos (por ejemplo, `python:S9073` no aparece en la 26.3), así que la comparación de
*code smells* es orientativa. Bugs, vulnerabilidades, hotspots, cobertura y duplicación sí son comparables.

| Métrica | 20/11/2026 (línea base) | 28/11/2026 | Interpretación |
| :-- | :-: | :-: | :-- |
| Quality Gate | Aprobado | **Aprobado** | Primer análisis en un servidor nuevo: no hay «código nuevo» que evaluar, por eso no muestra condiciones |
| Bugs / Reliability | 0 / A | **0 / A** | — |
| Vulnerabilidades / Security | 0 / A | **0 / A** | Se mantiene la exclusión justificada de `xml:S2068` |
| Security hotspots | 0 | 1 → **0** | La 1.ª pasada marcó `python:S5443` en `scripts/medir_formularios.py` (archivo fijo en `/tmp`). Corregido (D-13) y verificado en la 2.ª pasada |
| Code smells / Maintainability | 64 / A | **58 / A** | Detalle abajo |
| Deuda técnica | 312 min (0,2 %) | **243 min (0,1 %)** | — |
| Cobertura de `lib/` | 97,2 % | **97,2 %** | Mismos 128 pytest |
| Duplicación | 0,3 % | **0,2 %** (25 líneas) | — |
| Tamaño | 6 699 líneas de código, 89 archivos | **9 130** líneas de código, 96 archivos | Crecieron `transporte_ui` (2 703) y las vistas simplificadas |

| Regla (28/11) | N | Decisión |
| :-- | :-: | :-- |
| `python:S117` nombres de variables locales | 20 | Convención de Odoo (`Viaje = self.env[...]`) |
| `python:S1192` literal repetido | 13 | Nombres de modelo de Odoo |
| `css:S4666` selector duplicado | 7 | Bloques `@media` y de animación en `dashboard.scss` / `inicio.scss`; estilo |
| `javascript:S6582` / `S6661` / otros JS | 11 | Encadenamiento opcional, `Object.assign`, `parseInt`; estilo, sin defecto funcional |
| `python:S3776` complejidad cognitiva > 15 | 4 | `transporte.en.vivo.get_flota` (17), `reglas.detectar_paradas` (17), `dashboard.verificar_exactitud_sync` (21) y el script auxiliar `cargar_datos_demo` (29). Las tres primeras están cubiertas por pruebas; candidatas a dividir en el próximo ciclo |
| `python:S6890` uso de `pytz` | 1 | Odoo 16 usa `pytz` para las zonas horarias; se mantiene por compatibilidad |

Puntos de seguridad revisados manualmente (aunque SonarQube no los marcó):
- `controllers/main.py` usa `auth='none'` + `csrf=False`: es un webhook servidor a servidor protegido con Bearer
  (`hmac.compare_digest`).
- Uso de `sudo()` en sincronización y dashboard: escritura de posiciones/logs/mediciones por procesos del sistema.
- `wizard/simulacion.py` ejecuta SQL directo (`SELECT LEAST(MIN(...))`): consulta fija, sin parámetros del usuario.
- Popups de los mapas: nombres de rutas/paradas escapados (`escape`) para evitar XSS almacenado.

### Análisis final de SonarQube (29/11/2026 · commit `fcaf32b` · evidencia `docs/evidencias/sonarqube_20261129.txt`)

El análisis final se ejecutó el **29/11/2026** sobre el commit `fcaf32b` (incluye D-11/D-15, roles, consulta pública, finalización automática por GPS y cierre documental).

| Métrica (Overall Code) | 20/11/2026 (línea base) | 28/11/2026 (`85f3201`) | 29/11/2026 (`fcaf32b`) |
| :--- | :-: | :-: | :-: |
| Quality Gate | Aprobado | Aprobado | **Pendiente de verificación** *(API local responde `401` sin token)* |
| Cobertura (`lib/`) | 97,2 % | 97,2 % | **97,6 %** |
| Duplicación | 0,3 % | 0,2 % | **0,2 %** |
| Mantenibilidad (rating / hallazgos) | A / 64 | A / 58 | **A / 69** |
| Seguridad (rating / hallazgos) | A / 0 | A / 0 | **B / 2** |
| Fiabilidad (rating / hallazgos) | A / 0 | A / 0 | **C / 3** |
| Security Hotspots | 0 | 1 → 0 | **0** |

**Identificación, regla y justificación técnica de los hallazgos de Seguridad y Fiabilidad (`fcaf32b`):**

1. **Uso de `pytz` en `addons/transporte_calidad/wizard/simulacion.py` (líneas 9, 53, 55, 80)** — Regla **`python:S6890`** *(seguridad / fiabilidad)*.
   - *Contexto:* convierte fechas y horas de simulación entre `America/Guayaquil` y `UTC` (`pytz.timezone`, `pytz.utc.localize`).
   - *Justificación y decisión:* Odoo 16 utiliza `pytz` de forma nativa en su núcleo para el manejo de zonas horarias (`self.env.user.tz` y campos `Datetime`). Se decide **mantener temporalmente `pytz`** por compatibilidad con Odoo 16, sujeto a validación posterior ante una eventual migración a `zoneinfo`. No se clasifica como falso positivo ni se ha modificado el código.
2. **Uso de `pytz` en `addons/transporte_ui/models/transporte_consulta_publica.py` (líneas 12, 33, 40, 53)** — Regla **`python:S6890`** *(seguridad / fiabilidad)*.
   - *Contexto:* convierte marcas temporales `UTC` a la hora local `America/Guayaquil` para la vista pública de solo lectura (`/transporte/consulta`).
   - *Justificación y decisión:* mismo criterio de compatibilidad con el ecosistema de fechas de Odoo 16. Se decide **mantener temporalmente `pytz`**, sujeto a validación posterior.
3. **Preferencia por `Number.parseInt()` en `addons/transporte_calidad/static/src/js/dashboard.js` (línea 97)** — Regla **`javascript:S7773`** *(fiabilidad)*.
   - *Contexto:* `parseInt(valor) || false` al leer los filtros `<select>` de `ruta_id` y `vehicle_id`.
   - *Justificación y decisión:* hallazgo de estilo/robustez estática en JavaScript sin impacto funcional sobre identificadores enteros de Odoo. Por restricción de cierre técnico (no alterar código funcional en producción), queda registrado como mejora menor pendiente.
