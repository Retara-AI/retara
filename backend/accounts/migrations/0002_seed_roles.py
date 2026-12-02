from django.db import migrations


ROLES = (
    ("super_admin", "Super Admin"),
    ("clinic_admin", "Clinic Administrator"),
    ("doctor", "Doctor"),
    ("pharmacy_user", "Pharmacy User"),
    ("patient", "Patient"),
)


def seed_roles(apps, schema_editor):
    Role = apps.get_model("accounts", "Role")
    for code, name in ROLES:
        Role.objects.get_or_create(code=code, defaults={"name": name})


def unseed_roles(apps, schema_editor):
    Role = apps.get_model("accounts", "Role")
    Role.objects.filter(code__in=[code for code, _ in ROLES]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_roles, reverse_code=unseed_roles),
    ]
