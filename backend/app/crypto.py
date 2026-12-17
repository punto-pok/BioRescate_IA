"""HU-37: cifrado en reposo con AES-256-GCM para los datos sensibles que se guardan en la base.

Se usa para las fotografías de los reportes ciudadanos. La llave (32 bytes en base64) va en DATA_KEY
y nunca se guarda junto a los datos. Las contraseñas no se cifran: se guardan con hash bcrypt.
"""
import base64
import os
from functools import lru_cache

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .config import get_settings

PREFIX = "aes256gcm:"


@lru_cache
def _cipher() -> AESGCM:
    key = base64.urlsafe_b64decode(get_settings().data_key)
    if len(key) != 32:
        raise RuntimeError("DATA_KEY debe ser una llave de 32 bytes en base64 (AES-256).")
    return AESGCM(key)


def encrypt(text: str | None) -> str | None:
    if text is None:
        return None
    nonce = os.urandom(12)
    data = _cipher().encrypt(nonce, text.encode(), None)
    return PREFIX + base64.urlsafe_b64encode(nonce + data).decode()


def decrypt(value: str | None) -> str | None:
    if value is None or not value.startswith(PREFIX):
        return value
    raw = base64.urlsafe_b64decode(value[len(PREFIX):])
    return _cipher().decrypt(raw[:12], raw[12:], None).decode()


def new_key() -> str:
    return base64.urlsafe_b64encode(AESGCM.generate_key(bit_length=256)).decode()


if __name__ == "__main__":
    print(new_key())
