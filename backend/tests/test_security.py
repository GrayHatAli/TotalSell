import pytest
from pydantic import ValidationError

from app.config import Settings
from app.security import hash_password, verify_password


def test_password_hash_roundtrip():
    hashed = hash_password("s3cret-password")
    assert hashed != "s3cret-password"
    assert verify_password("s3cret-password", hashed) is True
    assert verify_password("wrong-password", hashed) is False


def test_production_rejects_default_secrets():
    with pytest.raises(ValidationError):
        Settings(
            environment="production",
            jwt_secret_key="change-this-development-secret",
            admin_password="a-real-admin-password",
        )
    with pytest.raises(ValidationError):
        Settings(
            environment="production",
            jwt_secret_key="a-long-enough-random-secret",
            admin_password="ChangeMe123!",
        )

    # Real values are accepted.
    Settings(
        environment="production",
        jwt_secret_key="a-long-enough-random-secret",
        admin_password="a-real-admin-password",
    )
