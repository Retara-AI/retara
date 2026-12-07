"""Test-only settings: in-memory SQLite so the suite can run without PostgreSQL.

Usage:
    python manage.py test --settings=config.settings_test

Production and development keep using PostgreSQL (see config/settings.py).
"""

from .settings import *  # noqa: F401,F403

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}
