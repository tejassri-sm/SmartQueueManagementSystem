import pytest
from app import create_app
from services.token_service import TokenService
from services.auth_service import AuthService


@pytest.fixture
def app_instance():
    app = create_app("testing")
    return app


def test_token_generation_and_sequencing(app_instance):
    """Verify sequential token generation with correct service prefix."""
    user_id = "test_user_tok_1"
    user_name = "Token Student"
    service_id = "srv_accounts"

    success, msg, token = TokenService.generate_token(user_id, user_name, service_id)
    assert success is True
    assert token["token_number"].startswith("A")
    assert token["status"] == "WAITING"
    assert token["service_id"] == service_id


def test_duplicate_active_token_prevention(app_instance):
    """Verify student cannot generate multiple active tokens for the same service."""
    user_id = "test_duplicate_student"
    user_name = "Duplicate Check Student"
    service_id = "srv_exam"

    # First token should succeed
    success1, msg1, token1 = TokenService.generate_token(user_id, user_name, service_id)
    assert success1 is True

    # Immediate second request on the same service must be rejected
    success2, msg2, token2 = TokenService.generate_token(user_id, user_name, service_id)
    assert success2 is False
    assert "already have an active token" in msg2.lower()


def test_token_cancellation(app_instance):
    """Verify student can cancel active token and free their position."""
    user_id = "test_cancelling_student"
    user_name = "Cancel Student"
    service_id = "srv_cert"

    success, msg, token = TokenService.generate_token(user_id, user_name, service_id)
    assert success is True

    token_id = token["token_id"]
    cancel_success, cancel_msg = TokenService.cancel_token(token_id, user_id)
    assert cancel_success is True

    # Check updated token status
    updated_token = TokenService.get_token_by_id(token_id)
    assert updated_token["status"] == "CANCELLED"
    assert updated_token["queue_position"] == 0

    # Now the student can generate a new token since the previous one is cancelled
    new_success, new_msg, new_token = TokenService.generate_token(user_id, user_name, service_id)
    assert new_success is True
