import re
import uuid
from datetime import datetime, timezone
from werkzeug.security import generate_password_hash, check_password_hash
from firebase.firebase_config import get_firestore_client
from services.time_utils import now_ist_iso


class AuthService:
    """Handles user registration, authentication, authorization, and profile management."""

    @staticmethod
    def get_db():
        return get_firestore_client()

    @staticmethod
    def register_user(name, email, password, role="student", student_id=None, staff_id=None, is_admin_creator=False):
        """
        Registers a new user in Firestore.
        Enforces security rule: regular users cannot register as 'admin'.
        """
        db = AuthService.get_db()
        email = email.strip().lower() if email else ""
        name = name.strip() if name else ""

        # Validations
        if not name:
            return False, "Full name is required."
        if not email or not re.match(r"^[^@]+@[^@]+\.[^@]+$", email):
            return False, "A valid email address is required."
        if not password or len(password) < 6:
            return False, "Password must be at least 6 characters long."

        # Role sanitization
        valid_roles = ["student", "staff", "admin"]
        role = role.lower() if role else "student"
        if role not in valid_roles:
            role = "student"

        # Security check: Disallow self-registration as admin
        if role == "admin" and not is_admin_creator:
            return False, "Unauthorized: Administrator accounts cannot be self-registered."

        # Check for existing email in Firestore
        existing = db.collection("users").where("email", "==", email).get()
        if existing:
            return False, "An account with this email address already exists."

        user_id = f"usr_{uuid.uuid4().hex[:12]}"
        user_data = {
            "id": user_id,
            "name": name,
            "email": email,
            "password_hash": generate_password_hash(password),
            "role": role,
            "student_id": student_id.strip() if student_id else None,
            "staff_id": staff_id.strip() if staff_id else None,
            "assigned_services": [],
            "counter": None,
            "is_active": True,
            "created_at": now_ist_iso(),
            "updated_at": now_ist_iso()
        }

        db.collection("users").document(user_id).set(user_data)
        # Remove password hash before returning
        safe_user = dict(user_data)
        del safe_user["password_hash"]
        return True, safe_user

    @staticmethod
    def authenticate_user(email, password):
        """Authenticates user credentials and checks active status."""
        db = AuthService.get_db()
        if not email or not password:
            return False, "Email and password are required."

        email = email.strip().lower()
        users = db.collection("users").where("email", "==", email).get()
        if not users:
            return False, "Invalid email or password."

        user_doc = users[0]
        user_data = user_doc.to_dict()

        if not user_data.get("is_active", True):
            return False, "Your account has been deactivated. Please contact the administrator."

        if not check_password_hash(user_data.get("password_hash", ""), password):
            return False, "Invalid email or password."

        safe_user = dict(user_data)
        safe_user.pop("password_hash", None)
        return True, safe_user

    @staticmethod
    def get_user_by_id(user_id):
        """Retrieves user details without password hash."""
        db = AuthService.get_db()
        doc = db.collection("users").document(user_id).get()
        if not doc.exists:
            return None
        data = doc.to_dict()
        data.pop("password_hash", None)
        return data

    @staticmethod
    def get_all_users(role=None):
        """Retrieves list of users with optional role filtering."""
        db = AuthService.get_db()
        query = db.collection("users")
        if role:
            docs = query.where("role", "==", role).get()
        else:
            docs = query.get()

        users = []
        for doc in docs:
            d = doc.to_dict()
            d.pop("password_hash", None)
            users.append(d)
        users.sort(key=lambda u: u.get("created_at", ""), reverse=True)
        return users

    @staticmethod
    def toggle_user_status(user_id):
        """Toggles a user's active/deactivated state."""
        db = AuthService.get_db()
        doc_ref = db.collection("users").document(user_id)
        doc = doc_ref.get()
        if not doc.exists:
            return False, "User not found."

        current_status = doc.to_dict().get("is_active", True)
        new_status = not current_status
        doc_ref.update({"is_active": new_status})
        return True, f"User status updated to {'Active' if new_status else 'Deactivated'}."

    @staticmethod
    def update_staff_assignment(user_id, assigned_services, counter=None):
        """Updates staff assigned services and counter designation."""
        db = AuthService.get_db()
        doc_ref = db.collection("users").document(user_id)
        doc = doc_ref.get()
        if not doc.exists:
            return False, "User not found."

        user_data = doc.to_dict()
        if user_data.get("role") != "staff":
            return False, "User is not a staff member."

        update_payload = {
            "assigned_services": assigned_services if isinstance(assigned_services, list) else [assigned_services],
            "counter": counter
        }
        doc_ref.update(update_payload)
        return True, "Staff assignment updated successfully."
