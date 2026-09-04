from pathlib import Path

from flask import current_app


class GuestCheckinJsonAdapter:
    """Infra adapter around the local JSON storage used by ACT_rec.py."""

    def __init__(self, db_path=None):
        self._db_path = db_path

    @property
    def db_path(self):
        configured = self._db_path or current_app.config.get("GUEST_CHECKIN_DB_PATH")
        return Path(configured)


def guest_checkin_adapter():
    return GuestCheckinJsonAdapter()

