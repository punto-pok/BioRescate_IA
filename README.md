# BioRescate AI

Sistema web de vigilancia temprana de incendios en páramos (Caldas y Risaralda). Recibe lecturas de sensores ambientales, valida su calidad, detecta posibles focos, genera alertas que el centro de mando confirma o descarta, abre incidentes con bitácora y muestra todo en un mapa por capas. Toda la comunicación va cifrada con TLS 1.3 y las fotos de los reportes se guardan cifradas con AES-256.

**Sprint 1 – Incremento funcional** · Ingeniería de Software 1 · Universidad Nacional de Colombia, sede Manizales.

| Integrante | Responsabilidad |
|---|---|
| Wilmer Steeven Acosta Mier | Backend de las 14 historias (API, base de datos, detección, seguridad TLS, pruebas), simulador, sistema de diseño, ingreso y panel principal |
| Santiago Felipe Quitiaquez Guacas | Pantallas del frontend: mapa, alertas, reporte de incendio, sensores, incidentes, usuarios, auditoría y umbrales |

- Jira: https://bio-rescate-ai.atlassian.net/jira/software/projects/BIO/boards/67 (proyecto BIO, Sprint 1)
- Video: _[pendiente: enlace de YouTube o Drive]_

## Tecnologías

| Capa | Tecnología |
|---|---|
| API REST | Python 3.12+ · FastAPI · SQLAlchemy 2 · Pydantic 2 |
| Base de datos | PostgreSQL 14+ |
| Seguridad | HTTPS con TLS 1.3 y HSTS, cifrado AES-256-GCM en reposo, JWT (HS256), contraseñas con bcrypt, control de acceso por 6 roles, cierre de sesión por inactividad |
| Frontend | React 19 · Vite · React Router · Leaflet + OpenStreetMap |
| Pruebas | pytest (36 pruebas de API, reglas de negocio y seguridad) |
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
python -m app.crypto            # genera la llave AES-256: péguela en DATA_KEY del .env
python -m app.init_db           # crea tablas, trigger de auditoría y datos de prueba
python scripts/generar_certificado.py   # certificado TLS de desarrollo (backend/certs, no se sube)
python serve.py                 # API en https://127.0.0.1:8000, solo TLS 1.3
```

Documentación interactiva de la API (Swagger): https://127.0.0.1:8000/docs

El certificado de desarrollo es autofirmado: la primera vez el navegador pide confirmar la excepción de seguridad. Las peticiones por HTTP sin cifrar se rechazan (`403 HTTPS_REQUIRED`), igual que los clientes que intenten TLS 1.0 o 1.1.

### 3. Frontend

```powershell
cd frontend
npm install
npm run dev                     # https://localhost:5173 (usa el mismo certificado)
```

### 4. Simulador de sensores

Con la API corriendo, en otra terminal (envía por HTTPS):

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
| Coordinador | coordinador@biorescate.co | Confirmar o descartar alertas y gestionar incidentes |
| Analista | analista@biorescate.co | Configurar umbrales; consultar panel, mapa, sensores, alertas e incidentes |
| Brigadista | brigadista@biorescate.co | Reportar incendios y anotar en la bitácora de incidentes |
| Rescatista | rescatista@biorescate.co | Igual que el Brigadista |
| Ciudadano | ciudadano@biorescate.co | Ver el mapa público y reportar incendios |

## Historias del Sprint 1 (14 de 45 · 99 de 308 puntos · 31,1 %)

Son 14 historias del backlog del proyecto en Jira, con sus identificadores, títulos y puntos de Planning Poker.

| Historia | Pts | Qué se entregó | Dónde |
|---|---|---|---|
| HU-28 Gestionar usuarios, roles y permisos del sistema | 8 | Ingreso con JWT; crear, editar y desactivar cuentas; 6 roles con acceso restringido por módulo y botón | `routers/auth.py`, `routers/users.py`, Ingreso, Usuarios |
| HU-37 Garantizar el cifrado de datos en tránsito y en reposo | 3 | Solo HTTPS con TLS 1.3 y HSTS; rechazo de HTTP; fotos de reportes cifradas con AES-256-GCM; contraseñas con bcrypt | `serve.py`, `main.py`, `crypto.py` |
| HU-29 Consultar la bitácora inmutable de auditoría | 3 | Usuario, rol, IP, fecha y acción; filtros por fechas, usuario y acción; trigger de PostgreSQL que bloquea UPDATE y DELETE | `audit.py`, `routers/audit.py`, Auditoría |
| HU-30 Configurar umbrales de alerta e intervalo de predicción | 13 | Umbrales de temperatura, humedad y humo por zona, aplicados de inmediato; intervalo de reporte, agrupación y alertas automáticas activables | `routers/zones.py`, Umbrales |
| HU-26 Administrar el ciclo de vida de un incidente y registrar su bitácora | 3 | Confirmado → En atención → Controlado → Liquidado → Cerrado, sin saltar pasos; notas y cambios en la bitácora con fecha y responsable | `routers/incidents.py`, Incidentes |
| HU-01 Registrar, editar y desactivar sensores ambientales | 13 | Alta con validación de coordenadas, edición, desactivación con motivo sin borrar historial, clave de ingesta | `routers/sensors.py`, Sensores |
| HU-02 Recibir lecturas periódicas de sensores ambientales | 21 | `POST /api/ingest/readings` por HTTPS con clave por sensor, lotes de hasta 100, última lectura y aviso de retraso | `routers/ingest.py`, simulador |
| HU-05 Validar las lecturas recibidas y descartar o marcar las inconsistentes | 2 | Válida / Inconsistente / Descartada; solo las válidas llegan a la detección; aviso al administrador tras 3 anomalías | `services/validation.py` |
| HU-06 Detectar posibles focos de incendio comparando datos con umbrales e IA | 8 | Índice de riesgo ponderado contra los umbrales configurables de cada zona | `services/risk.py` |
| HU-07 Generar una alerta automática con ubicación, hora y nivel de severidad | 8 | Alerta con ubicación, hora, severidad y estado pendiente; agrupación de lecturas repetidas; aviso visual y sonoro | `services/alerts.py`, Alertas |
| HU-08 Reportar un incendio con ubicación y fotografía opcional | 8 | Ubicación GPS, descripción y foto opcional (2 MB); cola local si no hay conexión | `routers/alerts.py`, Reportar incendio |
| HU-09 Confirmar o descartar una alerta registrando el motivo | 2 | Motivo obligatorio, registro en auditoría; al confirmar se abre el incidente | `routers/alerts.py`, Alertas |
| HU-13 Mostrar mapa dinámico con perímetro y zonas | 5 | Zonas por nivel de riesgo, sensores, alertas, incidentes y perímetro estimado, con capas; datos en GeoJSON | `routers/map.py`, Mapa, franja superior |
| HU-45 Desconectar sesiones por inactividad prolongada | 2 | Aviso con temporizador a los 25 minutos y cierre a los 30; las consultas automáticas no cuentan como actividad | `security.py`, `IdleGuard.jsx` |

Además se construyó un panel principal con el resumen del monitoreo (alertas pendientes, incidentes, sensores, calidad de las lecturas y riesgo por zona), que reúne en una pantalla los datos de HU-07, HU-13 y HU-26.

## Decisiones de alcance

- **Detección sin IA entrenada (HU-06).** No hay datos históricos para entrenar un modelo, así que se usa un índice ponderado (humo 45 %, temperatura 30 %, humedad 25 %, agravante por viento) que explica por qué se generó cada alerta. Está aislado en `services/risk.py` para reemplazarlo por un modelo más adelante.
- **Perímetro estimado (HU-13).** El perímetro real depende de la predicción de propagación (HU-10), que no entra en este sprint. Se dibuja un círculo cuyo radio crece con la severidad y se marca como estimado.
- **Un rol por usuario (HU-28).** Cada cuenta tiene un rol; asignar varios roles a una misma cuenta queda para un sprint posterior.
- **Intervalo de predicción (HU-30).** La predicción de propagación (HU-10 y HU-11) no entra en este sprint; por ahora se configura el intervalo de reporte de los sensores de cada zona.
- **Cifrado en reposo (HU-37).** Se cifran con AES-256-GCM las fotografías de los reportes, que pueden identificar personas y lugares. Cifrar el disco completo de la base corresponde a la infraestructura de producción.
- **Aplicación web en lugar de móvil (HU-08, HU-13).** El reporte y el mapa funcionan en el navegador del celular; la aplicación móvil nativa queda para otro sprint.
- **Actualización cada 10 segundos.** El mapa y las alertas consultan la API periódicamente en lugar de usar WebSocket.
- **Certificado autofirmado en desarrollo (HU-37).** En local se genera con `scripts/generar_certificado.py`; en producción se usa uno emitido por una autoridad (por ejemplo, Let's Encrypt). Detrás de un proxy que termina TLS, la API acepta la petición si el encabezado `X-Forwarded-Proto` es `https`.

## Flujo de trabajo en Git

- `main` tiene la versión estable. Cada integrante trabaja en su rama (`feat/...`) y la integra con un Pull Request.
- Los mensajes de commit siguen el formato `tipo(HU-xx): [BIO-xx] descripción`, donde `BIO-xx` es la historia en Jira.
