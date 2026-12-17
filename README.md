# BioRescate AI

Sistema web de vigilancia temprana de incendios en páramos (Caldas y Risaralda). Recibe lecturas de sensores ambientales, valida su calidad, detecta posibles focos, genera alertas que el centro de mando confirma o descarta, abre incidentes con bitácora y muestra todo en un mapa por capas.

**Sprint 1 – Incremento funcional** · Ingeniería de Software 1 · Universidad Nacional de Colombia, sede Manizales.

| Integrante | Responsabilidad |
|---|---|
| Wilmer Steeven Acosta Mier | Backend (API, base de datos, detección, pruebas), simulador, ingreso y panel principal del frontend |
| Santiago Felipe Quitiaquez Guacas | Frontend: mapa, alertas, reporte de incendio, sensores, incidentes, usuarios y auditoría |

- Jira: _[pegar enlace del proyecto]_
- Video: _[pegar enlace]_

## Tecnologías

| Capa | Tecnología |
|---|---|
| API REST | Python 3.12+ · FastAPI · SQLAlchemy 2 · Pydantic 2 |
| Base de datos | PostgreSQL 14+ |
| Seguridad | JWT (HS256), contraseñas con bcrypt, control de acceso por 6 roles, sesiones con cierre por inactividad |
| Frontend | React 19 · Vite · React Router · Leaflet + OpenStreetMap |
| Pruebas | pytest (29 pruebas de API y de reglas de negocio) |
| Simulador IoT | Python sin dependencias externas |

```
BioRescate_AI/
├── backend/        API FastAPI (app/), pruebas (tests/), requirements.txt
├── frontend/       Aplicación web React
├── simulator/      Simulador de sensores (normal, anómalo, incendio)
└── docs/           Cierre del sprint
```

## Puesta en marcha

### 1. Base de datos

Crear un usuario y dos bases en PostgreSQL (una para trabajar y otra para las pruebas):

```sql
CREATE ROLE biorescate_ai LOGIN PASSWORD 'una-clave';
CREATE DATABASE biorescate_ai_db OWNER biorescate_ai;
CREATE DATABASE biorescate_ai_test OWNER biorescate_ai;
```

### 2. Backend

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate          # en Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env          # y poner la clave de la base y un JWT_SECRET largo
python -m app.init_db           # crea tablas, trigger de auditoría y datos de prueba
uvicorn app.main:app --port 8000 --reload
```

Documentación interactiva de la API (Swagger): http://127.0.0.1:8000/docs

### 3. Frontend

```powershell
cd frontend
npm install
npm run dev                     # http://localhost:5173
```

### 4. Simulador de sensores

Con la API corriendo, en otra terminal:

```powershell
cd simulator
python simulador.py normal   --intervalo 5 --cantidad 10
python simulador.py anomalo  --intervalo 2 --cantidad 4 --sensor BIO-LET-01
python simulador.py incendio --intervalo 2 --cantidad 8 --sensor BIO-OTU-01
```

- `normal`: lecturas dentro de rango en los 3 sensores.
- `anomalo`: alterna una lectura fuera de rango físico (Descartada) y un salto brusco (Inconsistente). Después de 3 anomalías seguidas el sensor queda marcado para revisión.
- `incendio`: el sensor elegido sube temperatura y humo y baja la humedad. La alerta nace como Media, agrupa las lecturas siguientes y escala a Crítica.

### 5. Pruebas

```powershell
cd backend
.venv\Scripts\python -m pytest -q
```

## Cuentas de prueba (solo desarrollo)

Contraseña de todas las cuentas semilla: `BioRescate2026!` (variable `SEED_PASSWORD`).

| Rol | Correo | Qué puede hacer |
|---|---|---|
| Administrador | admin@biorescate.co | Todo, incluidos usuarios, sensores y auditoría |
| Coordinador | coordinador@biorescate.co | Confirmar o descartar alertas, gestionar incidentes |
| Analista | analista@biorescate.co | Consultar panel, mapa, sensores, alertas e incidentes |
| Brigadista | brigadista@biorescate.co | Reportar incendios y anotar en la bitácora de incidentes |
| Operador de dron | dron@biorescate.co | Igual que el Brigadista |
| Ciudadano | ciudadano@biorescate.co | Ver el mapa público y reportar incendios |

## Historias del Sprint 1 (15 de 45 · 97 de 308 puntos · 31,5 %)

| Historia | Qué se entregó | Dónde |
|---|---|---|
| HU-28 Usuarios, roles y permisos | Ingreso con JWT, bcrypt, 6 roles, gestión de cuentas | `routers/auth.py`, `routers/users.py`, Ingreso, Usuarios |
| HU-29 Auditoría inmutable | Registro de acciones críticas con usuario, rol, IP y fecha; trigger de PostgreSQL que bloquea UPDATE y DELETE | `audit.py`, `init_db.py`, Auditoría |
| HU-45 Cierre por inactividad | Sesión de servidor que se cierra tras 15 min sin uso y queda auditada | `security.py`, Ingreso |
| HU-01 Sensores | Registrar, editar, desactivar (con motivo y sin borrar historial), mantenimiento, clave de ingesta | `routers/sensors.py`, Sensores |
| HU-02 Lecturas periódicas | `POST /api/ingest/readings` con clave por sensor, lotes de 100, aviso de retraso | `routers/ingest.py`, simulador |
| HU-05 Validación | Válida / Inconsistente / Descartada; solo las válidas llegan a la detección; aviso tras 3 anomalías | `services/validation.py` |
| HU-06 Detección de focos | Índice de riesgo ponderado contra los umbrales de cada zona | `services/risk.py` |
| HU-07 Alerta automática | Alerta con ubicación, hora y severidad; agrupación y escalamiento; aviso visual y sonoro | `services/alerts.py`, Alertas |
| HU-08 Reporte de incendio | Ubicación GPS, descripción y foto opcional (2 MB); cola sin conexión | `routers/alerts.py`, Reportar incendio |
| HU-09 Confirmar o descartar | Motivo obligatorio, revisión atómica, abre el incidente al confirmar | `routers/alerts.py`, Alertas |
| HU-26 Incidentes y bitácora | Abrir, cambiar estado, anotar y cerrar (solo desde Controlado) | `routers/incidents.py`, Incidentes |
| HU-12 Zonas por nivel de riesgo | Bajo, Moderado, Alto o Extremo según la lectura más reciente | `routers/map.py`, franja superior |
| HU-13 Mapa dinámico | GeoJSON con zonas, sensores, alertas, incidentes y perímetro | `routers/map.py`, Mapa |
| HU-14 Capas del mapa | Activar o desactivar cada capa (`?layers=`) | Mapa |
| HU-32 Tablero de control | Alertas pendientes, incidentes, sensores, calidad de lecturas, riesgo por zona | `routers/dashboard.py`, Panel |

## Decisiones de alcance

- **Detección sin IA entrenada (HU-06).** No hay datos históricos para entrenar un modelo, así que se usa un índice ponderado (humo 45 %, temperatura 30 %, humedad 25 %, agravante por viento) que explica por qué se generó cada alerta. Está aislado en `services/risk.py` para reemplazarlo por un modelo más adelante.
- **Perímetro estimado (HU-13).** El perímetro real depende de la predicción de propagación (HU-10), que no entra en este sprint. Se dibuja un círculo cuyo radio crece con la severidad y se marca como estimado.
- **Actualización cada 10 segundos.** El mapa y las alertas consultan la API periódicamente en lugar de usar WebSocket.
- **Umbrales por zona sin pantalla de edición.** Cada zona trae sus umbrales en la base de datos; la pantalla para editarlos (HU-30) queda para el siguiente sprint.
- **HTTPS en despliegue.** En desarrollo se usa HTTP local; en producción la API va detrás de un proxy con TLS.

## Flujo de trabajo en Git

- `main` tiene la versión estable. Cada integrante trabaja en su rama (`feat/...`) y la integra con un Pull Request.
- Los mensajes de commit siguen el formato `tipo(HU-xx): [SCRUM-nn] descripción`.
