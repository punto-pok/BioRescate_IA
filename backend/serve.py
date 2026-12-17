"""HU-37: arranca la API solo por HTTPS y exige TLS 1.3.

Uso:  python serve.py              (https://127.0.0.1:8000)
      python serve.py --port 8443
"""
import argparse
import ssl
import sys

import uvicorn

from app.config import BASE_DIR, get_settings


def main() -> None:
    parser = argparse.ArgumentParser(description="API de BioRescate AI por HTTPS")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    settings = get_settings()
    cert, key = BASE_DIR / settings.ssl_certfile, BASE_DIR / settings.ssl_keyfile
    if not cert.exists() or not key.exists():
        sys.exit("No hay certificado TLS. Créelo con:  python scripts/generar_certificado.py")

    config = uvicorn.Config("app.main:app", host="127.0.0.1", port=args.port,
                            ssl_certfile=str(cert), ssl_keyfile=str(key))
    config.load()
    config.ssl.minimum_version = ssl.TLSVersion.TLSv1_3  # rechaza TLS 1.0, 1.1 y 1.2
    print(f"API de BioRescate AI en https://127.0.0.1:{args.port} (solo TLS 1.3)")
    uvicorn.Server(config).run()


if __name__ == "__main__":
    main()
