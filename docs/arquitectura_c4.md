# Arquitectura de BioRescate AI (modelo C4)

## Nivel 1 · Contexto

El centro de mando (Administrador, Coordinador y Analista ambiental) y el personal de campo y la comunidad (Brigadista, Rescatista y Ciudadano) usan BioRescate AI por HTTPS con TLS 1.3. La red de sensores ambientales envía lecturas periódicas; en este sprint la reemplaza el simulador. El mapa base viene de OpenStreetMap.

![Contexto](c4/c4_contexto.png)

## Nivel 2 · Contenedores

| Contenedor | Tecnología | Responsabilidad |
|---|---|---|
| Aplicación web | React 19, Vite, Leaflet | Pantallas por rol: panel, mapa, alertas, reporte, sensores, incidentes, umbrales, usuarios y auditoría |
| API REST | Python 3.14, FastAPI, uvicorn | Autenticación, reglas de negocio, validación, riesgo y alertas; solo HTTPS con TLS 1.3 |
| Base de datos | PostgreSQL 18 | Datos del dominio; auditoría protegida por trigger; fotos cifradas con AES-256-GCM |
| Simulador | Python | Lecturas de prueba con escenarios normal, anómalo e incendio |

![Contenedores](c4/c4_contenedores.png)

## Nivel 3 · Componentes de la API

Una lectura recorre Ingesta (HU-02) → Validación (HU-05) → Riesgo (HU-06) → Alertas (HU-07) → Incidentes (HU-26). Alrededor están la seguridad (HU-28, HU-37, HU-45), la auditoría (HU-29), los umbrales (HU-30), los sensores (HU-01) y el mapa (HU-13).

![Componentes](c4/c4_componentes.png)
