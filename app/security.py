from __future__ import annotations

import base64
import os


def protect_text(value: str) -> str:
    key = os.getenv("FACIAL_DATA_KEY")
    if key:
        try:
            from cryptography.fernet import Fernet

            return "fernet:" + Fernet(key.encode("utf-8")).encrypt(value.encode("utf-8")).decode("utf-8")
        except Exception as exc:
            raise RuntimeError("FACIAL_DATA_KEY invalida ou biblioteca cryptography indisponivel.") from exc
    return "plain:" + base64.b64encode(value.encode("utf-8")).decode("ascii")


def unprotect_text(value: str) -> str:
    value = value or ""
    if value.startswith("fernet:"):
        key = os.getenv("FACIAL_DATA_KEY")
        if not key:
            raise RuntimeError("FACIAL_DATA_KEY ausente para ler dado facial protegido.")
        from cryptography.fernet import Fernet

        return Fernet(key.encode("utf-8")).decrypt(value.removeprefix("fernet:").encode("utf-8")).decode("utf-8")
    if value.startswith("plain:"):
        return base64.b64decode(value.removeprefix("plain:").encode("ascii")).decode("utf-8")
    return value
