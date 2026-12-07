from typing import Any

from rest_framework import serializers

from .models import User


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


def serialize_user(user: User) -> dict[str, Any]:
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "role": user.role.code,
        "must_change_password": user.must_change_password,
    }
