from typing import Any

from django.contrib.auth.validators import UnicodeUsernameValidator
from rest_framework import serializers

from .models import Clinic, DoctorProfile, User


class LoginSerializer(serializers.Serializer):
    identifier = serializers.CharField(
        max_length=254,
        trim_whitespace=True,
        allow_blank=False,
    )
    password = serializers.CharField(
        max_length=128,
        trim_whitespace=False,
        allow_blank=False,
        write_only=True,
    )


class DoctorSearchSerializer(serializers.ModelSerializer):
    clinic_name = serializers.CharField(source="clinic.name", read_only=True)
    city = serializers.CharField(source="clinic.city", read_only=True)

    class Meta:
        model = DoctorProfile
        fields = [
            "id",
            "first_name",
            "last_name",
            "full_name",
            "specialty",
            "clinic_name",
            "city",
        ]


class ClinicSearchSerializer(serializers.ModelSerializer):
    class Meta:
        model = Clinic
        fields = ["id", "name", "city"]


class ClinicDoctorSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)
    email = serializers.CharField(source="user.email", read_only=True)
    clinic_name = serializers.CharField(source="clinic.name", read_only=True)
    city = serializers.CharField(source="clinic.city", read_only=True)

    class Meta:
        model = DoctorProfile
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "specialty",
            "clinic_name",
            "city",
        ]


class CreateDoctorSerializer(serializers.Serializer):
    username = serializers.CharField(
        max_length=150,
        trim_whitespace=True,
        allow_blank=False,
        validators=[UnicodeUsernameValidator()],
    )
    email = serializers.EmailField(
        max_length=254,
        trim_whitespace=True,
        allow_blank=False,
    )
    first_name = serializers.CharField(
        max_length=100,
        trim_whitespace=True,
        allow_blank=False,
    )
    last_name = serializers.CharField(
        max_length=100,
        trim_whitespace=True,
        allow_blank=False,
    )
    specialty = serializers.CharField(
        max_length=100,
        trim_whitespace=True,
        allow_blank=False,
    )


def serialize_user(user: User) -> dict[str, Any]:
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "role": user.role.code,
        "must_change_password": user.must_change_password,
    }
