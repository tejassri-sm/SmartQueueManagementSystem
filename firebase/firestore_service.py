import os
import json
import uuid
import threading
import copy
from datetime import datetime, timezone
from services.time_utils import now_ist_iso
import logging

logger = logging.getLogger(__name__)


class RealtimeEventBus:
    """Pub/Sub event bus for live updates across queues, tokens, and notifications."""
    def __init__(self):
        self._subscribers = []
        self._lock = threading.Lock()

    def subscribe(self, listener):
        with self._lock:
            self._subscribers.append(listener)

    def unsubscribe(self, listener):
        with self._lock:
            if listener in self._subscribers:
                self._subscribers.remove(listener)

    def publish(self, event_type, collection_name, doc_id, data):
        event = {
            "type": event_type,
            "collection": collection_name,
            "id": doc_id,
            "data": data,
            "timestamp": now_ist_iso()
        }
        with self._lock:
            subs = list(self._subscribers)
        for sub in subs:
            try:
                sub(event)
            except Exception as e:
                logger.debug(f"Event bus subscriber error: {e}")


# Global event bus
event_bus = RealtimeEventBus()


class LocalDocumentSnapshot:
    """Emulates google.cloud.firestore.DocumentSnapshot."""
    def __init__(self, doc_id, data, exists=True):
        self.id = str(doc_id)
        self._data = copy.deepcopy(data) if data is not None else {}
        self.exists = exists

    def to_dict(self):
        if not self.exists:
            return None
        return copy.deepcopy(self._data)

    def get(self, field_path):
        return self._data.get(field_path)


class LocalQuery:
    """Emulates google.cloud.firestore.Query with chainable filters."""
    def __init__(self, collection_ref, filters=None, orders=None, limit_val=None):
        self.collection_ref = collection_ref
        self.filters = list(filters) if filters else []
        self.orders = list(orders) if orders else []
        self.limit_val = limit_val

    def where(self, field_path, op_string, value):
        new_filters = list(self.filters)
        new_filters.append((field_path, op_string, value))
        return LocalQuery(self.collection_ref, new_filters, self.orders, self.limit_val)

    def order_by(self, field_path, direction="ASCENDING"):
        new_orders = list(self.orders)
        new_orders.append((field_path, direction.upper()))
        return LocalQuery(self.collection_ref, self.filters, new_orders, self.limit_val)

    def limit(self, count):
        return LocalQuery(self.collection_ref, self.filters, self.orders, count)

    def stream(self):
        docs = self.collection_ref._get_all_docs()
        filtered = []

        for doc_id, data in docs.items():
            match = True
            for field, op, val in self.filters:
                doc_val = data.get(field)
                if op == "==":
                    if doc_val != val:
                        match = False
                        break
                elif op == "!=":
                    if doc_val == val:
                        match = False
                        break
                elif op == "<":
                    if doc_val is None or not (doc_val < val):
                        match = False
                        break
                elif op == "<=":
                    if doc_val is None or not (doc_val <= val):
                        match = False
                        break
                elif op == ">":
                    if doc_val is None or not (doc_val > val):
                        match = False
                        break
                elif op == ">=":
                    if doc_val is None or not (doc_val >= val):
                        match = False
                        break
                elif op in ("in", "IN"):
                    if doc_val not in val:
                        match = False
                        break
                elif op in ("array_contains", "array-contains"):
                    if not isinstance(doc_val, list) or val not in doc_val:
                        match = False
                        break
            if match:
                filtered.append((doc_id, data))

        # Sorting
        for field, direction in reversed(self.orders):
            reverse = (direction == "DESCENDING")
            filtered.sort(
                key=lambda item: (item[1].get(field) is None, item[1].get(field) if item[1].get(field) is not None else ""),
                reverse=reverse
            )

        # Limit
        if self.limit_val is not None:
            filtered = filtered[:self.limit_val]

        for doc_id, data in filtered:
            yield LocalDocumentSnapshot(doc_id, data, exists=True)

    def get(self):
        return list(self.stream())


class LocalDocumentReference:
    """Emulates google.cloud.firestore.DocumentReference."""
    def __init__(self, collection_ref, doc_id):
        self.collection_ref = collection_ref
        self.id = str(doc_id)

    def get(self):
        return self.collection_ref._get_document(self.id)

    def set(self, data, merge=False):
        return self.collection_ref._set_document(self.id, data, merge=merge)

    def update(self, data):
        return self.collection_ref._update_document(self.id, data)

    def delete(self):
        return self.collection_ref._delete_document(self.id)


class LocalCollectionReference(LocalQuery):
    """Emulates google.cloud.firestore.CollectionReference."""
    def __init__(self, client, name):
        self.client = client
        self.name = name
        super().__init__(self)

    def document(self, doc_id=None):
        if doc_id is None:
            doc_id = uuid.uuid4().hex
        return LocalDocumentReference(self, str(doc_id))

    def add(self, data):
        doc_id = uuid.uuid4().hex
        doc_ref = self.document(doc_id)
        doc_ref.set(data)
        now_iso = now_ist_iso()
        return now_iso, doc_ref

    def _get_all_docs(self):
        return self.client._get_collection_data(self.name)

    def _get_document(self, doc_id):
        data = self.client._get_doc_data(self.name, doc_id)
        if data is None:
            return LocalDocumentSnapshot(doc_id, None, exists=False)
        return LocalDocumentSnapshot(doc_id, data, exists=True)

    def _set_document(self, doc_id, data, merge=False):
        return self.client._set_doc_data(self.name, doc_id, data, merge=merge)

    def _update_document(self, doc_id, data):
        return self.client._update_doc_data(self.name, doc_id, data)

    def _delete_document(self, doc_id):
        return self.client._delete_doc_data(self.name, doc_id)


class LocalFirestoreClient:
    """
    A robust, thread-safe, JSON-persisted Firestore-compatible database.
    Supports atomic operations, full filtering, and real-time pub/sub notifications.
    """
    def __init__(self, storage_dir="./data"):
        self.storage_dir = os.path.abspath(storage_dir)
        os.makedirs(self.storage_dir, exist_ok=True)
        self._lock = threading.RLock()
        self._cache = {}
        self._load_all()
        self._seed_initial_data()

    def collection(self, name):
        return LocalCollectionReference(self, name)

    def _get_collection_file(self, name):
        return os.path.join(self.storage_dir, f"{name}.json")

    def _load_all(self):
        with self._lock:
            for fname in os.listdir(self.storage_dir):
                if fname.endswith(".json"):
                    col_name = fname[:-5]
                    file_path = os.path.join(self.storage_dir, fname)
                    try:
                        with open(file_path, "r", encoding="utf-8") as f:
                            self._cache[col_name] = json.load(f)
                    except Exception as e:
                        logger.warning(f"Could not load collection {col_name}: {e}")
                        self._cache[col_name] = {}

    def _save_collection(self, name):
        with self._lock:
            data = self._cache.get(name, {})
            file_path = self._get_collection_file(name)
            temp_path = file_path + ".tmp"
            try:
                with open(temp_path, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2, ensure_ascii=False)
                if os.path.exists(file_path):
                    os.replace(temp_path, file_path)
                else:
                    os.rename(temp_path, file_path)
            except Exception as e:
                logger.error(f"Error persisting collection {name}: {e}")
                if os.path.exists(temp_path):
                    try:
                        os.remove(temp_path)
                    except Exception:
                        pass

    def _get_collection_data(self, name):
        with self._lock:
            if name not in self._cache:
                self._cache[name] = {}
            return copy.deepcopy(self._cache[name])

    def _get_doc_data(self, col_name, doc_id):
        with self._lock:
            col = self._cache.get(col_name, {})
            doc = col.get(str(doc_id))
            return copy.deepcopy(doc) if doc is not None else None

    def _set_doc_data(self, col_name, doc_id, data, merge=False):
        with self._lock:
            if col_name not in self._cache:
                self._cache[col_name] = {}
            
            clean_data = copy.deepcopy(data)
            now_iso = now_ist_iso()
            
            if merge and str(doc_id) in self._cache[col_name]:
                merged = copy.deepcopy(self._cache[col_name][str(doc_id)])
                merged.update(clean_data)
                merged["updated_at"] = now_iso
                self._cache[col_name][str(doc_id)] = merged
            else:
                if "created_at" not in clean_data:
                    clean_data["created_at"] = now_iso
                clean_data["updated_at"] = now_iso
                self._cache[col_name][str(doc_id)] = clean_data
                
            self._save_collection(col_name)
            event_bus.publish("SET", col_name, str(doc_id), self._cache[col_name][str(doc_id)])
            return True

    def _update_doc_data(self, col_name, doc_id, data):
        with self._lock:
            if col_name not in self._cache or str(doc_id) not in self._cache[col_name]:
                raise KeyError(f"Document {doc_id} does not exist in collection {col_name}")
            
            doc = self._cache[col_name][str(doc_id)]
            doc.update(copy.deepcopy(data))
            doc["updated_at"] = now_ist_iso()
            self._save_collection(col_name)
            event_bus.publish("UPDATE", col_name, str(doc_id), doc)
            return True

    def _delete_doc_data(self, col_name, doc_id):
        with self._lock:
            if col_name in self._cache and str(doc_id) in self._cache[col_name]:
                del self._cache[col_name][str(doc_id)]
                self._save_collection(col_name)
                event_bus.publish("DELETE", col_name, str(doc_id), None)
                return True
            return False

    def _seed_initial_data(self):
        """Seeds standard default services, accounts, and queue states if empty."""
        from werkzeug.security import generate_password_hash
        
        with self._lock:
            # 1. Seed Services
            services_col = self._cache.setdefault("services", {})
            if not services_col:
                default_services = [
                    {
                        "id": "srv_accounts",
                        "code": "A",
                        "name": "Accounts / Fee Payment",
                        "description": "Fee payment, dues clearance, challan processing, receipts, and refund claims",
                        "counter": "Counter 1",
                        "active_counters": 1,
                        "avg_service_time": 5.0,  # minutes
                        "is_active": True,
                        "created_at": now_ist_iso()
                    },
                    {
                        "id": "srv_exam",
                        "code": "E",
                        "name": "Examination Section",
                        "description": "Hall tickets, revaluation forms, exam fee submission, grade card disputes",
                        "counter": "Counter 2",
                        "active_counters": 1,
                        "avg_service_time": 6.0,
                        "is_active": True,
                        "created_at": now_ist_iso()
                    },
                    {
                        "id": "srv_cert",
                        "code": "C",
                        "name": "Certificate Section",
                        "description": "Bonafide, transfer, migration certificates, transcript applications",
                        "counter": "Counter 3",
                        "active_counters": 1,
                        "avg_service_time": 4.0,
                        "is_active": True,
                        "created_at": now_ist_iso()
                    },
                    {
                        "id": "srv_office",
                        "code": "O",
                        "name": "College Office",
                        "description": "Admission verification, concession passes, general inquiries, ID card requests",
                        "counter": "Counter 4",
                        "active_counters": 1,
                        "avg_service_time": 5.5,
                        "is_active": True,
                        "created_at": now_ist_iso()
                    }
                ]
                for srv in default_services:
                    services_col[srv["id"]] = srv
                self._save_collection("services")
                logger.info("Default services seeded successfully.")

            # 2. Seed Users
            users_col = self._cache.setdefault("users", {})
            if not users_col:
                default_users = [
                    {
                        "id": "usr_admin",
                        "name": "System Administrator",
                        "email": "admin@college.edu",
                        "password_hash": generate_password_hash("Admin@123"),
                        "role": "admin",
                        "is_active": True,
                        "created_at": now_ist_iso()
                    },
                    {
                        "id": "usr_staff_accounts",
                        "name": "Accounts Officer Sarah",
                        "email": "staff.accounts@college.edu",
                        "password_hash": generate_password_hash("Staff@123"),
                        "role": "staff",
                        "staff_id": "STF-101",
                        "assigned_services": ["srv_accounts"],
                        "counter": "Counter 1",
                        "is_active": True,
                        "created_at": now_ist_iso()
                    },
                    {
                        "id": "usr_staff_exam",
                        "name": "Exam Controller Mark",
                        "email": "staff.exam@college.edu",
                        "password_hash": generate_password_hash("Staff@123"),
                        "role": "staff",
                        "staff_id": "STF-102",
                        "assigned_services": ["srv_exam"],
                        "counter": "Counter 2",
                        "is_active": True,
                        "created_at": now_ist_iso()
                    },
                    {
                        "id": "usr_student_demo",
                        "name": "Alex Student",
                        "email": "student@college.edu",
                        "password_hash": generate_password_hash("Student@123"),
                        "role": "student",
                        "student_id": "STU-2026-001",
                        "is_active": True,
                        "created_at": now_ist_iso()
                    }
                ]
                for usr in default_users:
                    users_col[usr["id"]] = usr
                self._save_collection("users")
                logger.info("Default users seeded successfully.")

            # 3. Seed Queue States for all services
            queue_states_col = self._cache.setdefault("queue_states", {})
            for srv_id, srv_data in services_col.items():
                if srv_id not in queue_states_col:
                    queue_states_col[srv_id] = {
                        "service_id": srv_id,
                        "service_code": srv_data["code"],
                        "service_name": srv_data["name"],
                        "status": "OPEN",  # OPEN, PAUSED, CLOSED
                        "current_token_id": None,
                        "current_token_number": None,
                        "current_counter": srv_data.get("counter", "Counter 1"),
                        "waiting_count": 0,
                        "completed_count": 0,
                        "active_counters": srv_data.get("active_counters", 1),
                        "updated_at": now_ist_iso()
                    }
            self._save_collection("queue_states")

    def reset_database(self):
        """Resets dynamic collections (tokens, notifications, dynamic users) back to pristine seeded state."""
        with self._lock:
            # Clear tokens and notifications
            self._cache["tokens"] = {}
            self._save_collection("tokens")

            self._cache["notifications"] = {}
            self._save_collection("notifications")

            # Retain only default seeded users
            seed_user_ids = {"usr_admin", "usr_staff_accounts", "usr_staff_exam", "usr_student_demo"}
            users_col = self._cache.get("users", {})
            self._cache["users"] = {k: v for k, v in users_col.items() if k in seed_user_ids}
            self._save_collection("users")

            # Reset queue states
            services_col = self._cache.get("services", {})
            self._cache["queue_states"] = {}
            queue_states_col = self._cache["queue_states"]
            for srv_id, srv_data in services_col.items():
                queue_states_col[srv_id] = {
                    "service_id": srv_id,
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
            self._save_collection("queue_states")

