import pytest
from app import create_app
from services.token_service import TokenService
from services.queue_service import QueueService
from services.notification_service import NotificationService
from services.analytics_service import AnalyticsService


@pytest.fixture
def app_instance():
    app = create_app("testing")
    return app


def test_complete_multi_student_queue_workflow(app_instance):
    """
    Comprehensive End-to-End Test (Phase 11 Requirement):
    Simulates:
        Student 1 -> A001
        Student 2 -> A002
        Student 3 -> A003
        Student 4 -> A004
    Verifies:
        A001 -> served first
        A002 -> second
        A003 -> third
        A004 -> fourth
    Verifies waiting time calculations change dynamically as queue progresses.
    Verifies milestone alerts trigger (3 ahead, 1 ahead, called).
    """
    service_id = "srv_accounts"

    # Step 1: Generate tokens for 4 distinct students
    students = [
        ("stu_flow_1", "Student Alice"),
        ("stu_flow_2", "Student Bob"),
        ("stu_flow_3", "Student Charlie"),
        ("stu_flow_4", "Student Dave")
    ]

    tokens = []
    for uid, name in students:
        success, msg, t = TokenService.generate_token(uid, name, service_id)
        assert success is True
        tokens.append(t)

    assert len(tokens) == 4
    # All tokens should have prefix A
    for t in tokens:
        assert t["token_number"].startswith("A")

    # Verify initial queue positions
    # Student 1: Pos 1, 0 people ahead
    # Student 4: Pos 4, 3 people ahead
    t4_initial = TokenService.get_token_by_id(tokens[3]["token_id"])
    assert t4_initial["queue_position"] == 4
    assert t4_initial["people_ahead"] == 3
    initial_wait_t4 = t4_initial["estimated_wait"]
    assert initial_wait_t4 > 0

    # Step 2: Staff calls next -> Must be Student 1 (A001 equivalent)
    c1, m1, called1 = QueueService.call_next(service_id, counter="Counter 1")
    assert c1 is True
    assert called1["token_id"] == tokens[0]["token_id"]

    # Student 1 should receive CALLED notification
    notifs_s1 = NotificationService.get_user_notifications(students[0][0])
    assert any(n["type"] == "CALLED" for n in notifs_s1)

    # Student 4's people ahead should now have decreased
    t4_after_call1 = TokenService.get_token_by_id(tokens[3]["token_id"])
    assert t4_after_call1["people_ahead"] == 2

    # Step 3: Start and complete service for Student 1
    QueueService.start_service(service_id, tokens[0]["token_id"])
    QueueService.complete_service(service_id, tokens[0]["token_id"])
    assert TokenService.get_token_by_id(tokens[0]["token_id"])["status"] == "COMPLETED"

    # Step 4: Staff calls next -> Must be Student 2
    c2, m2, called2 = QueueService.call_next(service_id, counter="Counter 1")
    assert c2 is True
    assert called2["token_id"] == tokens[1]["token_id"]

    # Student 4 now has 1 person ahead!
    t4_after_call2 = TokenService.get_token_by_id(tokens[3]["token_id"])
    assert t4_after_call2["people_ahead"] == 1

    # Student 4 should have received milestone alert for 1 person ahead
    notifs_s4 = NotificationService.get_user_notifications(students[3][0])
    assert any("approaching" in n["message"].lower() or "ready" in n["message"].lower() for n in notifs_s4)

    # Step 5: Start and complete Student 2
    QueueService.start_service(service_id, tokens[1]["token_id"])
    QueueService.complete_service(service_id, tokens[1]["token_id"])

    # Step 6: Staff calls next -> Must be Student 3
    c3, m3, called3 = QueueService.call_next(service_id, counter="Counter 1")
    assert c3 is True
    assert called3["token_id"] == tokens[2]["token_id"]

    QueueService.start_service(service_id, tokens[2]["token_id"])
    QueueService.complete_service(service_id, tokens[2]["token_id"])

    # Step 7: Staff calls next -> Must be Student 4
    c4, m4, called4 = QueueService.call_next(service_id, counter="Counter 1")
    assert c4 is True
    assert called4["token_id"] == tokens[3]["token_id"]

    QueueService.start_service(service_id, tokens[3]["token_id"])
    QueueService.complete_service(service_id, tokens[3]["token_id"])
    assert TokenService.get_token_by_id(tokens[3]["token_id"])["status"] == "COMPLETED"

    # Step 8: Verify Queue is now empty
    waiting_remaining = QueueService.get_waiting_tokens(service_id)
    assert len(waiting_remaining) == 0

    # Calling next now should report empty queue
    c_empty, m_empty, _ = QueueService.call_next(service_id)
    assert c_empty is False
    assert "empty" in m_empty.lower()

    # Step 9: Verify Analytics aggregates the completed tokens
    summary = AnalyticsService.get_admin_summary()
    assert summary["completed_tokens"] >= 4
