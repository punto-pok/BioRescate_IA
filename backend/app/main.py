"""BioRescate AI — API REST (FastAPI)."""
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from starlette.exceptions import HTTPException as StarletteHTTPException

from .config import get_settings
from .db import engine
from .routers import alerts, audit, auth, dashboard, incidents, ingest, map, sensors, users, zones

app = FastAPI(
    title="BioRescate AI",
    description="API de monitoreo y alerta temprana de incendios en páramos (Sprint 1).",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.middleware("http")
async def https_only(request: Request, call_next):
    """HU-37: solo se atiende tráfico cifrado (el servidor exige TLS 1.3, ver serve.py)."""
    settings = get_settings()
    scheme = request.headers.get("x-forwarded-proto", request.url.scheme)
    if settings.https_only and scheme != "https":
        return JSONResponse(status_code=403, content={
            "error": "Conexión sin cifrar rechazada. Use HTTPS.", "code": "HTTPS_REQUIRED"})
    response = await call_next(request)
    if scheme == "https":
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    return response


VALIDATION_MESSAGES = {
    "missing": "es obligatorio",
    "string_too_short": "debe tener al menos {min_length} caracteres",
    "string_too_long": "debe tener como máximo {max_length} caracteres",
    "less_than_equal": "debe ser menor o igual a {le}",
    "greater_than_equal": "debe ser mayor o igual a {ge}",
    "float_parsing": "debe ser numérico",
    "int_parsing": "debe ser un número entero",
    "literal_error": "valor no permitido (opciones: {expected})",
    "bool_parsing": "debe ser verdadero o falso",
    "datetime_from_date_parsing": "debe ser una fecha ISO-8601",
    "datetime_parsing": "debe ser una fecha ISO-8601",
}


def _translate(err: dict) -> str:
    field = ".".join(str(p) for p in err.get("loc", []) if p not in ("body", "query", "path"))
    template = VALIDATION_MESSAGES.get(err.get("type"))
    if template:
        try:
            msg = template.format(**(err.get("ctx") or {}))
        except (KeyError, IndexError):
            msg = template
    else:
        msg = str(err.get("msg", "valor inválido")).removeprefix("Value error, ")
    return f"El campo '{field}' {msg}." if field else f"{msg}."


@app.exception_handler(RequestValidationError)
async def validation_handler(_: Request, exc: RequestValidationError):
    errors = [_translate(e) for e in exc.errors()]
    return JSONResponse(status_code=400, content={"error": errors[0], "errors": errors})


@app.exception_handler(StarletteHTTPException)
async def http_handler(_: Request, exc: StarletteHTTPException):
    detail = exc.detail
    if isinstance(detail, dict):
        return JSONResponse(status_code=exc.status_code, content=detail)
    message = {404: "Recurso no encontrado.", 405: "Método no permitido."}.get(exc.status_code, str(detail))
    return JSONResponse(status_code=exc.status_code, content={"error": message})


@app.get("/api/health", tags=["Sistema"])
def health():
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok", "service": "biorescate-ai"}


for module in (auth, users, audit, sensors, zones, ingest, alerts, incidents, map, dashboard):
    app.include_router(module.router)
