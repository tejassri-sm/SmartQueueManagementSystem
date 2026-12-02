import uuid
from datetime import datetime, timezone
from firebase.firebase_config import get_firestore_client
from services.time_utils import now_ist_iso


class NotificationService:
    """Manages in-app notifications, queue alerts, and unread badges."""

    @staticmethod
    def get_db():
        return get_firestore_client()

    @staticmethod
    def create_notification(user_id, message, notif_type="INFO", token_id=None, link=None):
        """Creates and stores a notification document in Firestore."""
        db = NotificationService.get_db()
        if not user_id:
            return None

        # Check for duplicate recent notification for the same user, token, and type
        if token_id:
            existing = db.collection("notifications") \
                .where("user_id", "==", user_id) \
                .where("token_id", "==", token_id) \
                .where("type", "==", notif_type) \
                .get()
            if existing:
                # Already notified for this milestone
                return existing[0].to_dict()

        notif_id = f"notif_{uuid.uuid4().hex[:12]}"
        now_iso = now_ist_iso()
        data = {
            "id": notif_id,
            "user_id": user_id,
            "message": message,
            "type": notif_type,
            "token_id": token_id,
            "link": link or (f"/student/token/{token_id}" if token_id else "/student/dashboard"),
            "is_read": False,
            "created_at": now_iso
        }
        db.collection("notifications").document(notif_id).set(data)
        return data

    @staticmethod
    def get_user_notifications(user_id, limit=30):
        """Retrieves recent notifications for a user sorted by creation time."""
        db = NotificationService.get_db()
        docs = db.collection("notifications").where("user_id", "==", user_id).get()
        notifications = [d.to_dict() for d in docs]
        notifications.sort(key=lambda n: n.get("created_at", ""), reverse=True)
        return notifications[:limit]

    @staticmethod
    def get_unread_count(user_id):
        """Returns the number of unread notifications for a user."""
        db = NotificationService.get_db()
        docs = db.collection("notifications") \
            .where("user_id", "==", user_id) \
            .where("is_read", "==", False) \
            .get()
        return len(docs)

    @staticmethod
    def mark_as_read(notif_id, user_id=None):
        """Marks a specific notification as read."""
        db = NotificationService.get_db()
        doc_ref = db.collection("notifications").document(notif_id)
        doc = doc_ref.get()
        if not doc.exists:
            return False
        data = doc.to_dict()
        if user_id and data.get("user_id") != user_id:
            return False
        doc_ref.update({"is_read": True})
        return True

    @staticmethod
    def mark_all_as_read(user_id):
        """Marks all notifications for a given user as read."""
        db = NotificationService.get_db()
        docs = db.collection("notifications") \
            .where("user_id", "==", user_id) \
            .where("is_read", "==", False) \
            .get()
        for d in docs:
            db.collection("notifications").document(d.id).update({"is_read": True})
        return True
