from datetime import datetime, timezone
import logging
from firebase.firebase_config import get_firestore_client
from services.prediction_service import PredictionService
from services.notification_service import NotificationService
from services.time_utils import IST, now_ist, now_ist_iso, to_ist

logger = logging.getLogger(__name__)


class QueueService:
    """Core Queue Management Engine enforcing FIFO order, state transitions, and real-time updates."""

    @staticmethod
    def get_db():
        return get_firestore_client()

    @classmethod
    def get_queue_state(cls, service_id):
        """Retrieves or creates the queue state document for a service."""
        db = cls.get_db()
        q_ref = db.collection("queue_states").document(service_id)
        doc = q_ref.get()

        if doc.exists:
            return doc.to_dict()

        # Initialize queue state if missing
        srv_doc = db.collection("services").document(service_id).get()
        srv_data = srv_doc.to_dict() if srv_doc.exists else {}

        initial_state = {
            "service_id": service_id,
            "service_code": srv_data.get("code", "S"),
            "service_name": srv_data.get("name", "Service"),
            "status": "OPEN",
            "current_token_id": None,
            "current_token_number": None,
            "current_counter": srv_data.get("counter", "Counter 1"),
            "waiting_count": 0,
            "completed_count": 0,
            "active_counters": srv_data.get("active_counters", 1),
            "updated_at": now_ist_iso()
        }
        q_ref.set(initial_state)
        return initial_state

    @classmethod
    def get_waiting_tokens(cls, service_id):
        """Returns all tokens with WAITING status in strict FIFO (created_at ASC) order."""
        db = cls.get_db()
        docs = db.collection("tokens") \
            .where("service_id", "==", service_id) \
            .where("status", "==", "WAITING") \
            .get()

        tokens = [d.to_dict() for d in docs]
        tokens.sort(key=lambda t: t.get("created_at", ""))
        return tokens

    @classmethod
    def call_next(cls, service_id, staff_id=None, staff_name=None, counter=None):
        """
        Pulls the next waiting token in FIFO order, transitions it to CALLED,
        notifies the student, updates queue state, and recalibrates queue positions.
        """
        db = cls.get_db()
        q_state = cls.get_queue_state(service_id)

        if q_state.get("status") == "PAUSED":
            return False, "Cannot call next token while the queue is paused. Please resume the queue first.", None

        waiting = cls.get_waiting_tokens(service_id)
        if not waiting:
            return False, "The waiting queue is currently empty.", None

        next_token = waiting[0]
        token_id = next_token["token_id"]
        token_number = next_token["token_number"]
        counter_assigned = counter or next_token.get("counter") or q_state.get("current_counter") or "Counter 1"

        now_iso = now_ist_iso()
        token_ref = db.collection("tokens").document(token_id)
        token_ref.update({
            "status": "CALLED",
            "counter": counter_assigned,
            "called_at": now_iso,
            "queue_position": 0,
            "people_ahead": 0,
            "estimated_wait": 0
        })

        # Update Queue State
        db.collection("queue_states").document(service_id).update({
            "current_token_id": token_id,
            "current_token_number": token_number,
            "current_counter": counter_assigned,
            "waiting_count": max(0, len(waiting) - 1),
            "updated_at": now_iso
        })

        # Alert the student
        NotificationService.create_notification(
            user_id=next_token["user_id"],
            message=f"Your token {token_number} has been called! Please proceed immediately to {counter_assigned}.",
            notif_type="CALLED",
            token_id=token_id
        )

        # Recalculate remaining waiting queue
        cls.refresh_service_queue(service_id)

        updated_doc = token_ref.get().to_dict()
        return True, f"Token {token_number} called to {counter_assigned}.", updated_doc

    @classmethod
    def recall(cls, service_id, token_id, counter=None):
        """Re-alerts the currently called student."""
        db = cls.get_db()
        token_ref = db.collection("tokens").document(token_id)
        doc = token_ref.get()

        if not doc.exists:
            return False, "Token not found."

        data = doc.to_dict()
        if data.get("status") not in ["CALLED", "SERVING"]:
            return False, f"Cannot recall token because its status is {data.get('status')}."

        counter_assigned = counter or data.get("counter", "Counter 1")
        NotificationService.create_notification(
            user_id=data["user_id"],
            message=f"RECALL ALERT: Token {data['token_number']} please report to {counter_assigned} immediately!",
            notif_type="RECALL",
            token_id=token_id
        )

        return True, f"Recalled token {data['token_number']}."

    @classmethod
    def start_service(cls, service_id, token_id):
        """Transitions token from CALLED to SERVING."""
        db = cls.get_db()
        token_ref = db.collection("tokens").document(token_id)
        doc = token_ref.get()

        if not doc.exists:
            return False, "Token not found."

        data = doc.to_dict()
        if data.get("status") != "CALLED":
            return False, f"Cannot start service. Token status is {data.get('status')} (must be CALLED)."

        now_iso = now_ist_iso()
        token_ref.update({
            "status": "SERVING",
            "service_started_at": now_iso
        })

        NotificationService.create_notification(
            user_id=data["user_id"],
            message=f"Service has started for token {data['token_number']} at {data.get('counter', 'Counter 1')}.",
            notif_type="SERVING",
            token_id=token_id
        )

        cls.refresh_service_queue(service_id)
        return True, f"Service started for token {data['token_number']}."

    @classmethod
    def complete_service(cls, service_id, token_id):
        """Transitions token to COMPLETED, records actual duration, and advances queue state."""
        db = cls.get_db()
        token_ref = db.collection("tokens").document(token_id)
        doc = token_ref.get()

        if not doc.exists:
            return False, "Token not found."

        data = doc.to_dict()
        if data.get("status") not in ["CALLED", "SERVING"]:
            return False, f"Cannot complete token. Current status is {data.get('status')}."

        now = now_ist()
        now_iso = now.isoformat()

        # Calculate service duration
        start_time_str = data.get("service_started_at") or data.get("called_at")
        duration_sec = 0
        if start_time_str:
            try:
                start_dt = to_ist(start_time_str)
                if start_dt:
                    duration_sec = max(30, int((now - start_dt).total_seconds()))
                else:
                    duration_sec = 180
            except Exception:
                duration_sec = 180  # Default 3 min if parsing fails

        token_ref.update({
            "status": "COMPLETED",
            "completed_at": now_iso,
            "service_duration_seconds": duration_sec
        })

        # Update historical statistics in PredictionService
        PredictionService.record_completed_service_duration(service_id, duration_sec)

        # Update queue state
        q_ref = db.collection("queue_states").document(service_id)
        q_doc = q_ref.get()
        completed_count = 1
        if q_doc.exists:
            completed_count = q_doc.to_dict().get("completed_count", 0) + 1
            
        q_ref.update({
            "current_token_id": None,
            "current_token_number": None,
            "completed_count": completed_count,
            "updated_at": now_iso
        })

        NotificationService.create_notification(
            user_id=data["user_id"],
            message=f"Service completed for token {data['token_number']}. Thank you!",
            notif_type="COMPLETED",
            token_id=token_id
        )

        cls.refresh_service_queue(service_id)
        return True, f"Token {data['token_number']} marked COMPLETED."

    @classmethod
    def skip_token(cls, service_id, token_id):
        """Marks a no-show token as SKIPPED and clears it from active service."""
        db = cls.get_db()
        token_ref = db.collection("tokens").document(token_id)
        doc = token_ref.get()

        if not doc.exists:
            return False, "Token not found."

        data = doc.to_dict()
        if data.get("status") not in ["WAITING", "CALLED"]:
            return False, f"Cannot skip token. Current status is {data.get('status')}."

        now_iso = now_ist_iso()
        token_ref.update({
            "status": "SKIPPED",
            "skipped_at": now_iso,
            "queue_position": 0,
            "people_ahead": 0
        })

        # Clear from queue state if it was the currently called token
        q_ref = db.collection("queue_states").document(service_id)
        q_doc = q_ref.get()
        if q_doc.exists and q_doc.to_dict().get("current_token_id") == token_id:
            q_ref.update({
                "current_token_id": None,
                "current_token_number": None,
                "updated_at": now_iso
            })

        NotificationService.create_notification(
            user_id=data["user_id"],
            message=f"Your token {data['token_number']} was skipped by the counter staff.",
            notif_type="SKIPPED",
            token_id=token_id
        )

        cls.refresh_service_queue(service_id)
        return True, f"Token {data['token_number']} skipped."

    @classmethod
    def pause_queue(cls, service_id):
        """Pauses token calling and notifies students in line."""
        db = cls.get_db()
        q_ref = db.collection("queue_states").document(service_id)
        now_iso = now_ist_iso()
        q_ref.update({
            "status": "PAUSED",
            "updated_at": now_iso
        })

        waiting = cls.get_waiting_tokens(service_id)
        for t in waiting:
            NotificationService.create_notification(
                user_id=t["user_id"],
                message=f"Queue for {t['service_name']} has been temporarily paused. Please stand by.",
                notif_type="PAUSED",
                token_id=t["token_id"]
            )
        return True, "Queue has been paused."

    @classmethod
    def resume_queue(cls, service_id):
        """Resumes an open queue and notifies waiting students."""
        db = cls.get_db()
        q_ref = db.collection("queue_states").document(service_id)
        now_iso = now_ist_iso()
        q_ref.update({
            "status": "OPEN",
            "updated_at": now_iso
        })

        waiting = cls.get_waiting_tokens(service_id)
        for t in waiting:
            NotificationService.create_notification(
                user_id=t["user_id"],
                message=f"Queue for {t['service_name']} has resumed.",
                notif_type="RESUMED",
                token_id=t["token_id"]
            )
        return True, "Queue has resumed."

    @classmethod
    def refresh_service_queue(cls, service_id):
        """
        Recalculates FIFO position, people ahead, and waiting-time predictions
        for all active WAITING tokens. Triggers milestone alert notifications (3 ahead, 1 ahead).
        """
        db = cls.get_db()
        waiting = cls.get_waiting_tokens(service_id)

        # Update waiting count in queue_states
        db.collection("queue_states").document(service_id).update({
            "waiting_count": len(waiting),
            "updated_at": now_ist_iso()
        })

        for index, t in enumerate(waiting):
            people_ahead = index
            queue_position = index + 1
            pred = PredictionService.calculate_wait_time(service_id, people_ahead)

            token_id = t["token_id"]
            token_ref = db.collection("tokens").document(token_id)
            token_ref.update({
                "queue_position": queue_position,
                "people_ahead": people_ahead,
                "estimated_wait": pred["estimated_minutes"],
                "approximate_turn": pred["approximate_turn"]
            })

            # Milestone alerts
            if people_ahead == 3:
                NotificationService.create_notification(
                    user_id=t["user_id"],
                    message=f"Your token {t['token_number']} is approaching! 3 people are ahead of you.",
                    notif_type="APPROACHING_3",
                    token_id=token_id
                )
            elif people_ahead == 1:
                NotificationService.create_notification(
                    user_id=t["user_id"],
                    message=f"Please be ready! Only 1 person ahead for token {t['token_number']}.",
                    notif_type="APPROACHING_1",
                    token_id=token_id
                )

    @classmethod
    def get_staff_dashboard_data(cls, service_id):
        """Calculates key staff summary KPIs and active queue listing."""
        db = cls.get_db()
        q_state = cls.get_queue_state(service_id)
        waiting_tokens = cls.get_waiting_tokens(service_id)

        # Retrieve completed tokens today for KPIs
        completed_tokens = db.collection("tokens") \
            .where("service_id", "==", service_id) \
            .where("status", "==", "COMPLETED") \
            .get()

        durations = []
        for doc in completed_tokens:
            td = doc.to_dict()
            dur = td.get("service_duration_seconds")
            if dur and dur > 10:
                durations.append(dur / 60.0)

        avg_service_time = round(sum(durations) / len(durations), 1) if durations else PredictionService.get_service_average_time(service_id)

        # Average wait time of completed tokens
        wait_times = []
        for doc in completed_tokens:
            td = doc.to_dict()
            if td.get("created_at") and td.get("called_at"):
                try:
                    c_dt = datetime.fromisoformat(td["created_at"])
                    cal_dt = datetime.fromisoformat(td["called_at"])
                    diff_min = max(0, (cal_dt - c_dt).total_seconds() / 60.0)
                    wait_times.append(diff_min)
                except Exception:
                    pass
        avg_wait_time = round(sum(wait_times) / len(wait_times), 1) if wait_times else round(len(waiting_tokens) * avg_service_time, 1)

        current_token = None
        if q_state.get("current_token_id"):
            ct_doc = db.collection("tokens").document(q_state["current_token_id"]).get()
            if ct_doc.exists:
                current_token = ct_doc.to_dict()

        return {
            "queue_state": q_state,
            "current_token": current_token,
            "waiting_tokens": waiting_tokens,
            "waiting_count": len(waiting_tokens),
            "completed_count": len(completed_tokens),
            "avg_service_time": avg_service_time,
            "avg_wait_time": avg_wait_time
        }
