import pytest
from app import create_app
from services.auth_service import AuthService


@pytest.fixture
def test_client():
    app = create_app("testing")
    with app.test_client() as client:
        yield client


def test_student_registration_success():
    """Verify regular student registration succeeds."""
    email = "test.student1@college.edu"
    success, res = AuthService.register_user(
        name="Test Student One",
        email=email,
        password="Password@123",
        role="student",
        student_id="STU-TEST-001"
    )
    assert success is True
    assert res["email"] == email
    assert res["role"] == "student"
    assert "password_hash" not in res


def test_admin_role_self_registration_prevented():
    """Verify regular users cannot register themselves as admin."""
    success, res = AuthService.register_user(
        name="Hacker Admin",
        email="hacker@college.edu",
        password="Password@123",
        role="admin",
        is_admin_creator=False
    )
    assert success is False
    assert "Unauthorized" in res


def test_authentication_valid_and_invalid():
    """Verify authentication with correct and incorrect credentials."""
    email = "auth.test@college.edu"
    AuthService.register_user(
        name="Auth Test",
        email=email,
        password="CorrectPassword123",
        role="student"
    )

    # Valid login
    success, user = AuthService.authenticate_user(email, "CorrectPassword123")
    assert success is True
    assert user["email"] == email

    # Invalid password
    success_bad, err = AuthService.authenticate_user(email, "WrongPassword")
    assert success_bad is False

    # Invalid email
    success_none, err_none = AuthService.authenticate_user("nonexistent@college.edu", "Pass123")
    assert success_none is False


def test_deactivated_user_login_blocked():
    """Verify deactivated users cannot sign in."""
    email = "deactivated@college.edu"
    success, user = AuthService.register_user(
        name="Inactive User",
        email=email,
        password="Password@123",
        role="student"
    )
    assert success is True

    # Toggle to deactivated
    AuthService.toggle_user_status(user["id"])

    # Attempt login
    login_success, err_msg = AuthService.authenticate_user(email, "Password@123")
    assert login_success is False
    assert "deactivated" in err_msg.lower()
