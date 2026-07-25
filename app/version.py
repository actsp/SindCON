import os
from pathlib import Path


def get_version():
    env_version = os.getenv("APP_VERSION", "").strip()
    if env_version:
        return env_version

    version_file = Path(__file__).resolve().parent.parent / "VERSION"
    try:
        return version_file.read_text(encoding="utf-8").strip()
    except OSError:
        return "0.0.0"
