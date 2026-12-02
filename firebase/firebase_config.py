import os
import json
import logging
from pathlib import Path
from config import Config

logger = logging.getLogger(__name__)

# Global instances
_firebase_app = None
_firestore_db = None


def init_firebase(app_config=None):
    """
    Initializes Firebase Admin SDK if credentials exist and configuration permits.
    Returns the firestore database client or the mock/local firestore client.
    """
    global _firebase_app, _firestore_db
    
    if _firestore_db is not None:
        return _firestore_db
        
    cfg = app_config or Config
    service_key_path = cfg.FIREBASE_SERVICE_ACCOUNT_KEY
    use_local = getattr(cfg, "USE_LOCAL_FIRESTORE_STORAGE", True)
    
    # Check if a valid service account key exists on disk
    has_valid_key = False
    if service_key_path and os.path.exists(service_key_path):
        try:
            with open(service_key_path, "r", encoding="utf-8") as f:
                key_data = json.load(f)
                if "project_id" in key_data and "private_key" in key_data:
                    has_valid_key = True
        except Exception as e:
            logger.warning(f"Error checking service account key: {e}")
            has_valid_key = False
            
    if not use_local and has_valid_key:
        try:
            import firebase_admin
            from firebase_admin import credentials, firestore
            
            if not firebase_admin._apps:
                cred = credentials.Certificate(service_key_path)
                _firebase_app = firebase_admin.initialize_app(cred, {
                    'projectId': cfg.FIREBASE_PROJECT_ID,
                })
                logger.info(f"Connected to live Firebase project: {cfg.FIREBASE_PROJECT_ID}")
            _firestore_db = firestore.client()
            return _firestore_db
        except Exception as e:
            logger.error(f"Failed to initialize live Firebase Admin SDK: {e}. Falling back to local storage engine.")

    # Fallback / Local persistent Firestore implementation
    from firebase.firestore_service import LocalFirestoreClient
    storage_dir = getattr(cfg, "DATA_STORAGE_DIR", "./data")
    _firestore_db = LocalFirestoreClient(storage_dir=storage_dir)
    logger.info(f"Using persistent Local Firestore engine at: {storage_dir}")
    return _firestore_db


def get_firestore_client():
    """Returns the active Firestore client instance."""
    global _firestore_db
    if _firestore_db is None:
        return init_firebase()
    return _firestore_db


def reset_firestore_client(app_config=None):
    """Resets client database to clean state, especially useful for test suites."""
    global _firestore_db
    _firestore_db = None
    client = init_firebase(app_config)
    if hasattr(client, "reset_database"):
        client.reset_database()
    return client

