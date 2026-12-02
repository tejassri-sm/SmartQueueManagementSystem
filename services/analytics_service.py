from datetime import datetime, timezone, timedelta
from firebase.firebase_config import get_firestore_client
from services.time_utils import IST, now_ist, to_ist


class AnalyticsService:
    """Computes real-time system metrics and aggregations for Admin dashboards and Chart.js."""

    @staticmethod
    def get_db():
        return get_firestore_client()

    @classmethod
    def get_admin_summary(cls):
        """Calculates top-level KPI metrics across the entire college queue system."""
        db = cls.get_db()

        users = [d.to_dict() for d in db.collection("users").get()]
        total_students = sum(1 for u in users if u.get("role") == "student")
        total_staff = sum(1 for u in users if u.get("role") == "staff")

        services = [d.to_dict() for d in db.collection("services").get()]
        active_services = sum(1 for s in services if s.get("is_active", True))

        all_tokens = [d.to_dict() for d in db.collection("tokens").get()]
        now = now_ist()
        today_date_str = now.strftime("%Y-%m-%d")

        tokens_today = []
        waiting_tokens = 0
        completed_tokens = 0
        serving_tokens = 0
        cancelled_tokens = 0
        skipped_tokens = 0

        for t in all_tokens:
            created_at = t.get("created_at", "")
            try:
                c_dt = to_ist(created_at)
                if c_dt and c_dt.date() == now.date():
                    tokens_today.append(t)
            except Exception:
                if created_at.startswith(today_date_str):
                    tokens_today.append(t)
            
            st = t.get("status")
            if st == "WAITING":
                waiting_tokens += 1
            elif st == "COMPLETED":
                completed_tokens += 1
            elif st in ["SERVING", "CALLED"]:
                serving_tokens += 1
            elif st == "CANCELLED":
                cancelled_tokens += 1
            elif st == "SKIPPED":
                skipped_tokens += 1

        # Calculate average waiting and service times from completed tokens
        service_durations = []
        wait_durations = []

        for t in all_tokens:
            if t.get("status") == "COMPLETED":
                dur = t.get("service_duration_seconds")
                if dur and dur > 10:
                    service_durations.append(dur / 60.0)

                created = t.get("created_at")
                called = t.get("called_at")
                if created and called:
                    try:
                        c_dt = datetime.fromisoformat(created)
                        cal_dt = datetime.fromisoformat(called)
                        wait_min = max(0, (cal_dt - c_dt).total_seconds() / 60.0)
                        wait_durations.append(wait_min)
                    except Exception:
                        pass

        avg_service_time = round(sum(service_durations) / len(service_durations), 1) if service_durations else 5.2
        avg_wait_time = round(sum(wait_durations) / len(wait_durations), 1) if wait_durations else 12.5

        return {
            "total_students": total_students,
            "total_staff": total_staff,
            "active_queues": active_services,
            "tokens_today": len(tokens_today),
            "total_tokens_all_time": len(all_tokens),
            "waiting_tokens": waiting_tokens,
            "serving_tokens": serving_tokens,
            "completed_tokens": completed_tokens,
            "cancelled_tokens": cancelled_tokens,
            "skipped_tokens": skipped_tokens,
            "avg_service_time": avg_service_time,
            "avg_wait_time": avg_wait_time
        }

    @classmethod
    def get_chart_data(cls, date_filter="all"):
        """
        Generates structured datasets for Chart.js based on actual database records.
        Filter can be: 'today', 'week', 'month', or 'all'.
        """
        db = cls.get_db()
        all_tokens = [d.to_dict() for d in db.collection("tokens").get()]
        services = [d.to_dict() for d in db.collection("services").get()]

        now = now_ist()
        filtered_tokens = []

        for t in all_tokens:
            created_str = t.get("created_at")
            if not created_str:
                continue
            try:
                c_dt = to_ist(created_str)
                if not c_dt:
                    filtered_tokens.append(t)
                    continue
                if date_filter == "today":
                    if c_dt.date() == now.date():
                        filtered_tokens.append(t)
                elif date_filter == "week":
                    if now - c_dt <= timedelta(days=7):
                        filtered_tokens.append(t)
                elif date_filter == "month":
                    if now - c_dt <= timedelta(days=30):
                        filtered_tokens.append(t)
                else:
                    filtered_tokens.append(t)
            except Exception:
                filtered_tokens.append(t)

        # 1. Service-wise token distribution
        service_counts = {}
        for s in services:
            service_counts[s.get("name", "Other")] = 0

        for t in filtered_tokens:
            s_name = t.get("service_name", "Other")
            service_counts[s_name] = service_counts.get(s_name, 0) + 1

        # 2. Token Status Distribution (Completed vs Cancelled vs Skipped vs Waiting vs Serving)
        status_counts = {
            "Completed": 0,
            "Waiting": 0,
            "In Service / Called": 0,
            "Cancelled": 0,
            "Skipped": 0
        }
        for t in filtered_tokens:
            st = t.get("status")
            if st == "COMPLETED":
                status_counts["Completed"] += 1
            elif st == "WAITING":
                status_counts["Waiting"] += 1
            elif st in ["SERVING", "CALLED"]:
                status_counts["In Service / Called"] += 1
            elif st == "CANCELLED":
                status_counts["Cancelled"] += 1
            elif st == "SKIPPED":
                status_counts["Skipped"] += 1

        # 3. Peak Queue Hours (08:00 - 18:00)
        hour_labels = [f"{h:02d}:00" for h in range(8, 19)]
        hour_counts = [0] * len(hour_labels)

        for t in filtered_tokens:
            c_str = t.get("created_at")
            if c_str:
                try:
                    c_dt = to_ist(c_str)
                    if c_dt:
                        hour = c_dt.hour
                        if 8 <= hour <= 18:
                            hour_counts[hour - 8] += 1
                except Exception:
                    pass

        # 4. Service-wise average wait and service times
        service_perf_labels = []
        service_avg_waits = []
        service_avg_services = []

        for s in services:
            s_id = s.get("id")
            s_name = s.get("name", s_id)
            service_perf_labels.append(s_name)

            s_tokens = [t for t in filtered_tokens if t.get("service_id") == s_id]
            completed_s = [t for t in s_tokens if t.get("status") == "COMPLETED"]

            # Service durations
            durations = [t.get("service_duration_seconds", 0) / 60.0 for t in completed_s if t.get("service_duration_seconds")]
            avg_serv = round(sum(durations) / len(durations), 1) if durations else float(s.get("avg_service_time", 5.0))
            service_avg_services.append(avg_serv)

            # Wait durations
            waits = []
            for t in completed_s:
                if t.get("created_at") and t.get("called_at"):
                    try:
                        c_dt = datetime.fromisoformat(t["created_at"])
                        cal_dt = datetime.fromisoformat(t["called_at"])
                        waits.append(max(0, (cal_dt - c_dt).total_seconds() / 60.0))
                    except Exception:
                        pass
            avg_wait = round(sum(waits) / len(waits), 1) if waits else round(avg_serv * 1.5, 1)
            service_avg_waits.append(avg_wait)

        return {
            "service_distribution": {
                "labels": list(service_counts.keys()),
                "data": list(service_counts.values())
            },
            "status_distribution": {
                "labels": list(status_counts.keys()),
                "data": list(status_counts.values())
            },
            "peak_hours": {
                "labels": hour_labels,
                "data": hour_counts
            },
            "service_performance": {
                "labels": service_perf_labels,
                "avg_waits": service_avg_waits,
                "avg_services": service_avg_services
            }
        }
