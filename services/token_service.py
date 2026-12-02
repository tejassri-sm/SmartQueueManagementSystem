import uuid
from datetime import datetime, timezone
from firebase.firebase_config import get_firestore_client
from services.prediction_service import PredictionService
from services.notification_service import NotificationService
from services.time_utils import now_ist_iso


class TokenService:
    """Manages digital token generation, sequencing, cancellation, and history."""

    ACTIVE_STATUSES = ["WAITING", "CALLED", "SERVING"]

    @staticmethod
    def get_db():
        return get_firestore_client()

    @classmethod
    def get_next_token_number(cls, service_code):
        """
        Safely generates the next sequential token number for the given service code.
        Example: A001, A002, etc. (resets or continues sequence based on daily/total counts).
        """
        db = cls.get_db()
        code = service_code.upper()

        # Query all tokens for this service code
        tokens = db.collection("tokens").where("service_code", "==", code).get()
        
        max_num = 0
        for t in tokens:
            td = t.to_dict()
            t_num_str = td.get("token_number", "")
            if t_num_str.startswith(code):
                try:
                    num_part = int(t_num_str[len(code):])
                    if num_part > max_num:
                        max_num = num_part
                except ValueError:
                    continue

        next_seq = max_num + 1
        return f"{code}{next_seq:03d}"

    @classmethod
    def generate_token(cls, user_id, user_name, service_id):
        """
        Generates a new token for a student after verifying duplicate prevention rules.
        """
        db = cls.get_db()

        # 1. Verify service exists and is active
        service_doc = db.collection("services").document(service_id).get()
        if not service_doc.exists:
            return False, "Service not found.", None

        srv_data = service_doc.to_dict()
        if not srv_data.get("is_active", True):
            return False, "This service is currently inactive.", None

        service_code = srv_data.get("code", "S")
        service_name = srv_data.get("name", "Service")
        service_counter = srv_data.get("counter", "Counter 1")

        # 2. Check for existing active token for this user on this service
        user_tokens = db.collection("tokens") \
            .where("user_id", "==", user_id) \
            .where("service_id", "==", service_id) \
            .get()

        for t in user_tokens:
            td = t.to_dict()
            if td.get("status") in cls.ACTIVE_STATUSES:
                return False, f"You already have an active token ({td.get('token_number')}) for {service_name}.", td

        # 3. Check queue pause state
        q_doc = db.collection("queue_states").document(service_id).get()
        is_paused = False
        if q_doc.exists:
            is_paused = q_doc.to_dict().get("status") == "PAUSED"

        # 4. Generate sequential token number
        token_number = cls.get_next_token_number(service_code)
        token_id = f"tok_{uuid.uuid4().hex[:12]}"

        # 5. Calculate initial queue position and people ahead
        waiting_tokens = db.collection("tokens") \
            .where("service_id", "==", service_id) \
            .where("status", "==", "WAITING") \
            .get()

        people_ahead = len(waiting_tokens)
        queue_position = people_ahead + 1

        # 6. Predict waiting time
        pred = PredictionService.calculate_wait_time(service_id, people_ahead)
        estimated_minutes = pred["estimated_minutes"]
        approx_turn = pred["approximate_turn"]

        now_iso = now_ist_iso()
        token_data = {
            "token_id": token_id,
            "token_number": token_number,
            "service_id": service_id,
            "service_name": service_name,
            "service_code": service_code,
            "user_id": user_id,
            "user_name": user_name,
            "status": "WAITING",
            "counter": service_counter,
            "queue_position": queue_position,
            "people_ahead": people_ahead,
            "estimated_wait": estimated_minutes,
            "approximate_turn": approx_turn,
            "created_at": now_iso,
            "called_at": None,
            "service_started_at": None,
            "completed_at": None,
            "cancelled_at": None,
            "skipped_at": None,
            "service_duration_seconds": None
        }

        db.collection("tokens").document(token_id).set(token_data)

        # 7. Update queue state waiting count
        if q_doc.exists:
            db.collection("queue_states").document(service_id).update({
                "waiting_count": people_ahead + 1,
                "updated_at": now_iso
            })

        # 8. Send welcome notification
        pause_note = " Note: The queue is currently paused." if is_paused else ""
        NotificationService.create_notification(
            user_id=user_id,
            message=f"Token {token_number} generated for {service_name}. You are #{queue_position} in line.{pause_note}",
            notif_type="CREATED",
            token_id=token_id
        )

        return True, "Token generated successfully.", token_data

    @classmethod
    def cancel_token(cls, token_id, user_id):
        """Allows a student or staff to cancel an active token."""
        db = cls.get_db()
        token_ref = db.collection("tokens").document(token_id)
        doc = token_ref.get()

        if not doc.exists:
            return False, "Token not found."

        data = doc.to_dict()
        if user_id and data.get("user_id") != user_id:
            return False, "Unauthorized: You do not own this token."

        if data.get("status") not in cls.ACTIVE_STATUSES:
            return False, f"Token cannot be cancelled because it is already {data.get('status')}."

        now_iso = now_ist_iso()
        token_ref.update({
            "status": "CANCELLED",
            "cancelled_at": now_iso,
            "queue_position": 0,
            "people_ahead": 0
        })

        NotificationService.create_notification(
            user_id=data.get("user_id"),
            message=f"Your token {data.get('token_number')} for {data.get('service_name')} was cancelled.",
            notif_type="CANCELLED",
            token_id=token_id
        )

        # Recalculate remaining waiting tokens
        from services.queue_service import QueueService
        QueueService.refresh_service_queue(data.get("service_id"))

        return True, "Token cancelled successfully."

    @classmethod
    def get_token_by_id(cls, token_id):
        """Retrieves single token details with dynamic prediction refresh for waiting tokens."""
        db = cls.get_db()
        doc = db.collection("tokens").document(token_id).get()
        if not doc.exists:
            return None
        data = doc.to_dict()
        if data.get("status") == "WAITING":
            service_id = data.get("service_id")
            if service_id:
                people_ahead = data.get("people_ahead", 0)
                pred = PredictionService.calculate_wait_time(service_id, people_ahead)
                data["estimated_wait"] = pred["estimated_minutes"]
                data["approximate_turn"] = pred["approximate_turn"]
        return data

    @classmethod
    def get_user_tokens(cls, user_id):
        """Returns all tokens generated by a user, newest first."""
        db = cls.get_db()
        docs = db.collection("tokens").where("user_id", "==", user_id).get()
        tokens = [d.to_dict() for d in docs]
        for t in tokens:
            if t.get("status") == "WAITING":
                s_id = t.get("service_id")
                if s_id:
                    people_ahead = t.get("people_ahead", 0)
                    pred = PredictionService.calculate_wait_time(s_id, people_ahead)
                    t["estimated_wait"] = pred["estimated_minutes"]
                    t["approximate_turn"] = pred["approximate_turn"]
        tokens.sort(key=lambda t: t.get("created_at", ""), reverse=True)
        return tokens

    @classmethod
    def get_user_active_token(cls, user_id, service_id=None):
        """Returns student's active token if any with updated IST predictions."""
        db = cls.get_db()
        query = db.collection("tokens").where("user_id", "==", user_id)
        if service_id:
            query = query.where("service_id", "==", service_id)
        
        docs = query.get()
        for d in docs:
            td = d.to_dict()
            if td.get("status") in cls.ACTIVE_STATUSES:
                if td.get("status") == "WAITING":
                    s_id = td.get("service_id")
                    if s_id:
                        people_ahead = td.get("people_ahead", 0)
                        pred = PredictionService.calculate_wait_time(s_id, people_ahead)
                        td["estimated_wait"] = pred["estimated_minutes"]
                        td["approximate_turn"] = pred["approximate_turn"]
                return td
        return None
