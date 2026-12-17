# Cierre del Sprint 1 – Incremento funcional

**Proyecto:** BioRescate AI
**Equipo:** Wilmer Steeven Acosta Mier (backend) · Santiago Felipe Quitiaquez Guacas (frontend)

## Objetivo del sprint

Entregar una primera versión operativa y verificable que permita autenticar usuarios según su rol, monitorear sensores ambientales en un mapa dinámico, detectar y validar alertas tempranas de incendios (automáticas y manuales) y gestionar incidentes con trazabilidad en bitácora y auditoría.

## Resultado

| Indicador | Comprometido | Terminado |
|---|---|---|
| Historias de usuario | 15 (33 % del backlog) | 15 |
| Puntos de historia | 97 de 308 (31,5 %) | 97 |
| Pruebas automáticas | — | 29 en verde (pytest) |

Historias: HU-01, HU-02, HU-05, HU-06, HU-07, HU-08, HU-09, HU-12, HU-13, HU-14, HU-26, HU-28, HU-29, HU-32 y HU-45.

## Flujo demostrable de punta a punta

1. El Coordinador ingresa y ve en el panel el estado de las tres zonas.
2. El simulador envía lecturas: las fuera de rango se descartan y los saltos bruscos se marcan como inconsistentes, sin generar alertas.
3. En el escenario de incendio, el sensor de la Laguna del Otún genera una alerta Media que se agrupa y escala a Crítica; suena el aviso en el centro de alertas.
4. Un ciudadano reporta humo con foto desde el mapa público.
5. El Coordinador confirma la alerta con su motivo y se abre el incidente con su bitácora; el mapa muestra el perímetro estimado y la zona en riesgo Extremo.
6. El incidente pasa a En atención, luego a Controlado y se cierra con su resumen.
7. El Administrador revisa en la auditoría cada una de esas acciones.

## Principales dificultades

- El equipo original se dividió durante el sprint. Se decidió construir una implementación propia (Python/FastAPI y una interfaz nueva) en lugar de reutilizar código del otro integrante.
- El poco tiempo disponible obligó a priorizar historias pequeñas y bien acotadas que juntas formaran un flujo completo.
- La detección con IA no era viable sin datos históricos; se reemplazó por un índice explicable.

## Retrospectiva

- **Seguir haciendo:** pruebas automáticas desde el inicio de cada historia; usar el simulador para probar escenarios repetibles.
- **Dejar de hacer:** dejar la integración entre módulos para los últimos días.
- **Empezar a hacer:** actualizar Jira a diario, con la evidencia de cada commit; abordar la predicción de propagación (HU-10 a HU-12) y la edición de umbrales (HU-30) en el siguiente sprint.
