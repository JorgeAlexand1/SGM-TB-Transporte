# Guion de Demostración y Defensa

## 0. Antes de la defensa
- `docker compose up -d && docker compose --profile tunel up -d`; Traccar Client a 30 s apuntando al túnel.
- En Odoo, el bus de prueba tiene su `ID de dispositivo Traccar` y el viaje del día está **Programado**.
- Dashboard filtrado «Solo reales» para mostrar los datos del teléfono; «Solo simulados» para los escenarios.
- Plan B sin teléfono ni Internet: los mapas cargan igual (Leaflet va incluido; sin Internet el fondo de calles es
  gris). La cadena real Traccar → Odoo se demuestra con `bash scripts/prueba_integracion_traccar.sh` (Traccar efímero,
  posiciones por el protocolo de Traccar Client, ~40 s).

## 1. Flujo en vivo (≈ 10 min)
0. **Login y pantalla de Inicio** (SGM-TB Transporte ▸ Inicio): indicadores en vivo de los últimos 7 días, buses en
   ruta con su avance, incidencias más frecuentes y accesos directos según el rol. Si los datos incluyen recorridos
   simulados aparece el aviso «incluye N SIMULADOS» (nada simulado se presenta como real).
1. **Registro del vehículo:** SGM-TB Transporte ▸ Operaciones ▸ Buses ▸ bus con dispositivo GPS asociado.
2. **Rutas y paradas:** Rutas y horarios ▸ Rutas: origen, destino, distancia y tiempo estimados,
   secuencia de ≥ 4 paradas con minutos desde el origen; pestaña *Corredor de referencia*. Calidad ▸
   **Mapa de rutas**: el trazado contra el que se detectan desvíos, el radio de cada parada y el % de cumplimiento y
   puntualidad histórico de cada ruta.
3. **Asignación:** Operaciones ▸ Recorridos ▸ nuevo (ruta + bus + hora de salida; la llegada se estima sola y el conductor es opcional) ▸ *Programar* (se congelan
   las horas de cada parada) ▸ *Iniciar recorrido*. Mostrar que el mismo bus tiene otros viajes en otras rutas.
4. **Recorrido con el teléfono** (datos móviles): Buses en vivo (refresca cada 15 s) y
   Log de sincronización (nuevas / duplicados = 0).
5. En el viaje: paradas pasando a *Atendida (GPS)* con su hora real y retraso; pestaña *Evaluación de calidad*
   con el retraso acumulado en vivo.
6. **Finalización:** al llegar el teléfono a la **última parada**, el recorrido se finaliza solo (campo
   *Finalización* = «Automática (GPS…)», llegada real = hora GPS; mensaje en el historial del viaje). El conductor no
   toca Odoo. Si hace falta, el administrador pulsa *Finalizar recorrido* (hora del servidor). En ambos casos →
   **Cumple / Incumple** e incidencias automáticas; botón *Informe PDF*.
6b. **En vivo** (menú *En vivo* o botón en Inicio): elegir una línea → recorrido tipo metro con el bus en su tramo,
   próxima parada con cuenta regresiva y punto de confianza (verde = GPS en vivo). Pantalla interna de Odoo.
6c. **Consulta pública sin cuenta:** abrir `http://<servidor>:8070/transporte/consulta` en una ventana privada (sin
   iniciar sesión): rutas, próximas salidas, buses en recorrido, próxima parada, llegada estimada y aviso si el GPS
   está desactualizado. Mostrar que `/web` sigue pidiendo login. Solo en la red local del servidor (publicarla por
   Internet es una mejora futura).
7. **Dashboard** (Calidad ▸ Dashboard de calidad), organizado en pestañas:
   *Resumen* (8 KPIs con semáforo, Pareto y comparación por ruta; botón **Fórmulas** para mostrar cómo se calcula
   cada uno), *Flota en vivo* (tabla de buses + mapa), *Rutas y períodos*, *Historial* y *Calidad del software*.
   Registrar un viaje nuevo y mostrar que los indicadores cambian.

## 2. Caso de cumplimiento y caso de incumplimiento
| Caso | Dónde mostrarlo | Regla que explica el resultado |
| :--- | :--- | :--- |
| Cumple | Viaje real a tiempo, o simulado «puntual» | Todas las paradas en [−2, +5] min, destino alcanzado, ninguna posición > 150 m del corredor |
| Incumple – retraso | Simulado «atrasado» | Salida +10 min → retraso de salida, de cada parada y de llegada > 5 min |
| Incumple – parada omitida | Simulado «parada omitida» | El bus pasa a 110 m de una parada de radio 35 m: ni la muestra ni el tramo entran al radio |
| Incumple – desvío | Simulado «desviación» (mapa del viaje) | ≥ 3 posiciones seguidas a más de 150 m del trazado (máx. ~450 m) |
| Incumple – incompleto | Simulado «incompleto» | Destino no alcanzado → recorrido incompleto + 3 paradas omitidas |
| Incumple – real (GPS, 29/11) | **`VJ/2026/00083`** (`prueba-erick`, `Bus - Erick`) | 20 posiciones GPS reales; detecta Presidencial, Av. Cervantes y Estadio de Huachi; omite Río Cutuchi-UTA; finaliza automáticamente por GPS (`metodo_finalizacion = gps`) con 4 incidencias (`perdida_senal`, `adelanto_parada`, `parada_omitida`, `diferencia_tiempo`) |
| Ejemplo del enunciado | Prueba `test_cp05` / explicación | 08:15 programada, tolerancia 5, llegada 08:23 → retraso de 8 min |

## 3. Respuestas a las preguntas del enunciado
| Pregunta | Dónde se responde |
| :--- | :--- |
| ¿Dónde se encuentra actualmente el vehículo? | Público: `/transporte/consulta` (estado, próxima parada, última actualización). Personal: Inicio ▸ panel «Buses»; **Buses en vivo** (mapa: GPS reciente, última ubicación conocida o sin GPS); Dashboard ▸ pestaña *Flota en vivo* |
| ¿Qué ruta está realizando? | Inicio ▸ «En ruta ahora»; Dashboard ▸ *Flota en vivo*, columna «Recorrido en curso» |
| ¿Qué paradas ha visitado? | Inicio ▸ barra de avance (n/m); Dashboard ▸ *Flota en vivo*, columna «Paradas» (barra n de m; nombres al pasar el ratón); viaje ▸ Control de paradas |
| ¿Está cumpliendo los horarios? | Dashboard ▸ *Flota en vivo*, columna «Estado» (A tiempo / Con retraso / Desviado); viaje ▸ puntualidad por parada |
| ¿Cuánto retraso ha acumulado? | Dashboard ▸ *Flota en vivo*, columna «Retraso» (última parada visitada) |
| ¿Se ha desviado de su ruta? | Dashboard ▸ *Flota en vivo*, estado «Desviado»; viaje ▸ alejamiento máximo y % fuera del corredor |
| ¿Cuántos recorridos ha realizado? | Dashboard ▸ columna «Recorridos» por bus y KPI de recorridos evaluados |
| ¿Qué porcentaje se ha cumplido correctamente? | Inicio y Dashboard ▸ KPI «Cumplimiento de rutas»; por ruta en el Mapa de rutas y en la lista de rutas |
| ¿Cuáles son las incidencias más frecuentes? | Gráfico de Pareto de incidencias |
| ¿Qué tan confiable es el sistema? | KPIs de calidad del software: integridad GPS, exactitud Traccar ↔ Odoo, tiempo de respuesta, detección correcta |
| ¿Qué mejoras se realizaron? | `docs/MEJORA_CONTINUA.md`: geocerca por tramo (detección correcta 90 % → 100 %), estándar de 30 s, pruebas de interfaz que ya no se saltan, mapas sin CDN y refactor de las reglas (complejidad 46 → ≤ 15) |

## 4. Pruebas y calidad (para la exposición)
`bash scripts/ejecutar_pruebas.sh` → 175 pytest + 165 pruebas Odoo + rendimiento + 7 de interfaz (navegador real)
+ 3 de integración en vivo con Traccar; matriz en `docs/PLAN_PRUEBAS.md`; ISO 25010 y SonarQube (Quality Gate
aprobado, 0 bugs, 0 vulnerabilidades, análisis del 28/11) en `docs/CALIDAD_SOFTWARE.md`.
