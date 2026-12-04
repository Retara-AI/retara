"""SQLite settings for running migrations and tests without PostgreSQL.

Usage:
    python manage.py makemigrations --settings=config.test_settings
    python manage.py test accounts.tests.RegistrationApiTests \
        accounts.tests.RoleAccessTests --settings=config.test_settings
"""

from .settings import *  # noqa: F401,F403

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "test_db.sqlite3",
    }
}

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]

EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
