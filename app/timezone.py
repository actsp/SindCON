import os
from datetime import datetime
from zoneinfo import ZoneInfo

DEFAULT_TIMEZONE = os.getenv("APP_TIMEZONE", "America/Sao_Paulo")


def app_timezone():
    return ZoneInfo(os.getenv("APP_TIMEZONE", DEFAULT_TIMEZONE))


def local_now():
    return datetime.now(app_timezone()).replace(tzinfo=None)
