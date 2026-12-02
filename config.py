import os
from pathlib import Path
from dotenv import load_dotenv

# Base directory of the project
BASE_DIR = Path(__file__).resolve().parent

# Load .env file
load_dotenv(BASE_DIR / ".env")


class Config:
    """Base configuration."""
    SECRET_KEY = os.getenv("SECRET_KEY", "smart-queue-default-secret-key-change-me")
    FLASK_APP = os.getenv("FLASK_APP", "app.py")
    
    # Session Configuration
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = 86400  # 24 hours in seconds
    
    # Firebase Admin SDK Configuration
    FIREBASE_SERVICE_ACCOUNT_KEY = os.getenv("FIREBASE_SERVICE_ACCOUNT_KEY", "")
    FIREBASE_PROJECT_ID = os.getenv("FIREBASE_PROJECT_ID", "smart-queue-system")
    
    # Firebase Client Config (for web frontends)
    FIREBASE_CLIENT_CONFIG = {
        "apiKey": os.getenv("FIREBASE_API_KEY", "dummy-api-key"),
        "authDomain": os.getenv("FIREBASE_AUTH_DOMAIN", "smart-queue-system.firebaseapp.com"),
        "projectId": os.getenv("FIREBASE_PROJECT_ID", "smart-queue-system"),
        "storageBucket": os.getenv("FIREBASE_STORAGE_BUCKET", "smart-queue-system.appspot.com"),
        "messagingSenderId": os.getenv("FIREBASE_MESSAGING_SENDER_ID", "123456789"),
        "appId": os.getenv("FIREBASE_APP_ID", "1:123456789:web:abcdef")
    }
    
    # Local fallback / Mock Firestore Storage for offline/development resilience
    USE_LOCAL_FIRESTORE_STORAGE = os.getenv("USE_LOCAL_FIRESTORE_STORAGE", "true").lower() in ("true", "1", "yes")
    DATA_STORAGE_DIR = os.getenv("DATA_STORAGE_DIR", str(BASE_DIR / "data"))


class DevelopmentConfig(Config):
    """Development environment configuration."""
    DEBUG = True
    TESTING = False


class TestingConfig(Config):
    """Testing configuration."""
    DEBUG = False
    TESTING = True
    USE_LOCAL_FIRESTORE_STORAGE = True
    DATA_STORAGE_DIR = str(BASE_DIR / "data_test")
    SECRET_KEY = "test-secret-key-for-unit-testing"


class ProductionConfig(Config):
    """Production configuration."""
    DEBUG = False
    TESTING = False
    # In production, require a strong secret key
    SECRET_KEY = os.getenv("SECRET_KEY", os.urandom(32).hex())


config_by_name = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
    "default": DevelopmentConfig
}
