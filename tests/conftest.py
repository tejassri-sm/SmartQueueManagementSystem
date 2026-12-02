import pytest
from config import TestingConfig
from firebase.firebase_config import reset_firestore_client
from app import create_app


@pytest.fixture(autouse=True)
def isolated_test_db():
    """Ensures each test runs with a pristine, isolated test database."""
    reset_firestore_client(TestingConfig)
    yield
    reset_firestore_client(TestingConfig)
