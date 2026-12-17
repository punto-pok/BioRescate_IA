# Cierre del Sprint 1 – Incremento funcional

**Proyecto:** BioRescate AI
**Equipo:** Wilmer Steeven Acosta Mier (backend) · Santiago Felipe Quitiaquez Guacas (frontend)

## Objetivo del sprint

Entregar una primera versión operativa y verificable que permita autenticar usuarios según su rol, monitorear sensores ambientales en un mapa dinámico, detectar y validar alertas tempranas de incendios (automáticas y manuales) y gestionar incidentes con trazabilidad en bitácora y auditoría.

## Resultado

| Indicador | Comprometido | Terminado |
|---|---|---|
| Historias de usuario | 14 de 45 (31,1 % del backlog) | 14 |
| Puntos de historia | 99 de 308 | 99 |
| Pruebas automáticas | — | 36 en verde (pytest) |

Historias: HU-01, HU-02, HU-05, HU-06, HU-07, HU-08, HU-09, HU-13, HU-26, HU-28, HU-29, HU-30, HU-37 y HU-45, con los títulos y puntos del backlog en Jira.

## Flujo demostrable de punta a punta

1. El Coordinador ingresa por HTTPS (TLS 1.3) y ve en el panel el estado de las tres zonas.
2. La Analista ajusta los umbrales de la Laguna del Otún en la pantalla de umbrales; el cambio queda en la auditoría.
3. El simulador envía lecturas: las fuera de rango se descartan y los saltos bruscos se marcan como inconsistentes, sin generar alertas.
4. En el escenario de incendio, el sensor de la Laguna del Otún genera una alerta Media que se agrupa y escala a Crítica; suena el aviso en el centro de alertas.
5. Un ciudadano reporta humo con foto desde el mapa público; la foto se guarda cifrada.
6. El Coordinador confirma la alerta con su motivo y se abre el incidente con su bitácora; el mapa muestra el perímetro estimado y la zona en riesgo Extremo.
7. El incidente pasa a En atención, Controlado y Liquidado, y se cierra con su resumen.
8. Tras 25 minutos sin uso aparece el aviso de inactividad; a los 30 la sesión se cierra.
9. El Administrador revisa en la auditoría cada una de esas acciones.

## Principales dificultades

- El equipo de tres integrantes se dividió durante el sprint. Se mantuvo la planeación común (backlog, historias, épicas y Planning Poker) y se construyó una implementación propia (Python/FastAPI y una interfaz nueva), redistribuyendo entre dos personas las historias que tenía asignadas el tercer integrante (HU-28, HU-37, HU-29, HU-30 y HU-26).
- El poco tiempo disponible obligó a priorizar historias pequeñas y bien acotadas que juntas formaran un flujo completo.
- La detección con IA no era viable sin datos históricos; se reemplazó por un índice explicable.
- Al revisar el backlog en Jira se encontró que dos historias estaban mal identificadas en la planeación (el cifrado aparecía como HU-36, que en Jira es el modo sin conexión, y la API REST como HU-45, que en Jira es el cierre por inactividad). Se corrigió siguiendo Jira: el cifrado es HU-37 y se entregó el cierre por inactividad como HU-45.

## Retrospectiva

- **Seguir haciendo:** pruebas automáticas desde el inicio de cada historia; usar el simulador para probar escenarios repetibles.
- **Dejar de hacer:** dejar la integración entre módulos para los últimos días.
- **Empezar a hacer:** actualizar Jira a diario, con la evidencia de cada commit; abordar la predicción de propagación (HU-10 a HU-12) en el siguiente sprint.
