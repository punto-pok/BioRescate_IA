"""HU-37: genera un certificado TLS autofirmado para desarrollo (localhost y 127.0.0.1).

Uso:  python scripts/generar_certificado.py
Crea backend/certs/biorescate-cert.pem y biorescate-key.pem (no se suben al repositorio).
En producción se usa un certificado emitido por una autoridad (por ejemplo Let's Encrypt).
"""
import ipaddress
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

CERTS = Path(__file__).resolve().parent.parent / "certs"


def main() -> None:
    CERTS.mkdir(exist_ok=True)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([
        x509.NameAttribute(NameOID.COMMON_NAME, "localhost"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "BioRescate AI (desarrollo)"),
    ])
    now = datetime.now(timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=365))
        .add_extension(x509.SubjectAlternativeName([
            x509.DNSName("localhost"),
            x509.IPAddress(ipaddress.ip_address("127.0.0.1")),
        ]), critical=False)
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )
    (CERTS / "biorescate-key.pem").write_bytes(key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL, serialization.NoEncryption()))
    (CERTS / "biorescate-cert.pem").write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    print(f"Certificado creado en {CERTS} (válido por 1 año).")


if __name__ == "__main__":
    main()
