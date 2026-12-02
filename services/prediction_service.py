import math
from datetime import datetime, timezone, timedelta
from firebase.firebase_config import get_firestore_client
from services.time_utils import IST, now_ist, to_ist


class PredictionService:
    """
    Intelligent Waiting Time Prediction Engine.
    Uses historical service durations, active counter capacity, and queue position
    to calculate deterministic, non-random waiting times and approximate turn times.
    Designed to easily interface with machine learning models in future phases.
    """

    DEFAULT_SERVICE_TIMES = {
        "srv_accounts": 5.0,  # 5 minutes
        "srv_exam": 6.0,      # 6 minutes
        "srv_cert": 4.0,      # 4 minutes
        "srv_office": 5.5,    # 5.5 minutes
        "DEFAULT": 5.0
    }

    @staticmethod
    def get_db():
        return get_firestore_client()

    @classmethod
    def get_service_average_time(cls, service_id):
        """
        Calculates the real average service time (in minutes) based on historical completed tokens.
        Falls back to service baseline if insufficient history.
        """
        db = cls.get_db()
        
        # Check service configuration first
        service_doc = db.collection("services").document(service_id).get()
        fallback_time = cls.DEFAULT_SERVICE_TIMES.get(service_id, cls.DEFAULT_SERVICE_TIMES["DEFAULT"])
        
        if service_doc.exists:
            srv_data = service_doc.to_dict()
            configured_avg = srv_data.get("avg_service_time")
            if configured_avg and configured_avg > 0:
                fallback_time = float(configured_avg)

        # Query completed tokens for this service
        completed_tokens = db.collection("tokens") \
            .where("service_id", "==", service_id) \
            .where("status", "==", "COMPLETED") \
            .get()

        durations = []
        for t in completed_tokens:
            td = t.to_dict()
            duration_sec = td.get("service_duration_seconds")
            if duration_sec is not None and duration_sec > 10:
                durations.append(duration_sec / 60.0)
            elif td.get("service_started_at") and td.get("completed_at"):
                try:
                    start_dt = to_ist(td["service_started_at"])
                    end_dt = to_ist(td["completed_at"])
                    if start_dt and end_dt:
                        sec = (end_dt - start_dt).total_seconds()
                        if sec > 10:
                            durations.append(sec / 60.0)
                except Exception:
                    pass

        if len(durations) >= 3:
            # Calculate dynamic average with outlier trimming
            durations.sort()
            trimmed = durations[1:-1] if len(durations) > 4 else durations
            calculated_avg = sum(trimmed) / len(trimmed)
            return round(calculated_avg, 1)

        return fallback_time

    @classmethod
    def calculate_wait_time(cls, service_id, people_ahead):
        """
        Calculates waiting time in minutes and estimated turn timestamp.
        
        Formula:
            Wait Time = (People Ahead * Avg Service Time) / Active Counters
            Turn Time = Current Time + Wait Time
        """
        db = cls.get_db()
        
        # Lookup active counters and queue state
        service_doc = db.collection("services").document(service_id).get()
        active_counters = 1
        if service_doc.exists:
            active_counters = max(1, int(service_doc.to_dict().get("active_counters", 1)))

        queue_doc = db.collection("queue_states").document(service_id).get()
        is_paused = False
        remaining_current_service = 0.0

        if queue_doc.exists:
            q_data = queue_doc.to_dict()
            if q_data.get("status") == "PAUSED":
                is_paused = True
            
            # Check if there is an actively serving token to adjust remaining time
            current_token_id = q_data.get("current_token_id")
            if current_token_id:
                curr_token = db.collection("tokens").document(current_token_id).get()
                if curr_token.exists:
                    ct_data = curr_token.to_dict()
                    started_at = ct_data.get("service_started_at")
                    if started_at:
                        try:
                            start_dt = to_ist(started_at)
                            if start_dt:
                                elapsed_min = (now_ist() - start_dt).total_seconds() / 60.0
                                avg_min = cls.get_service_average_time(service_id)
                                remaining_current_service = max(0.5, avg_min - elapsed_min)
                        except Exception:
                            pass

        avg_time = cls.get_service_average_time(service_id)

        if people_ahead <= 0:
            estimated_minutes = 0
        else:
            # Total minutes needed for people ahead divided by active serving counters
            raw_minutes = (people_ahead * avg_time) / active_counters
            if remaining_current_service > 0 and raw_minutes > remaining_current_service:
                raw_minutes = raw_minutes - (avg_time - remaining_current_service) / active_counters
            estimated_minutes = max(1, int(math.ceil(raw_minutes)))

        # Approximate turn time in Indian Standard Time (IST)
        now = now_ist()
        turn_dt = now + timedelta(minutes=estimated_minutes)
        approximate_turn_str = turn_dt.strftime("%I:%M %p")

        return {
            "estimated_minutes": estimated_minutes,
            "approximate_turn": approximate_turn_str,
            "avg_service_time": avg_time,
            "active_counters": active_counters,
            "is_paused": is_paused
        }

    @classmethod
    def record_completed_service_duration(cls, service_id, duration_seconds):
        """
        Updates the running average service time in the services collection
        after a token is completed.
        """
        if duration_seconds < 10:
            return
        db = cls.get_db()
        service_ref = db.collection("services").document(service_id)
        service_doc = service_ref.get()
        if service_doc.exists:
            new_avg = cls.get_service_average_time(service_id)
            service_ref.update({"avg_service_time": new_avg})
