import pytest
from app import create_app
from services.token_service import TokenService
from services.queue_service import QueueService


@pytest.fixture
def app_instance():
    app = create_app("testing")
    return app


def test_queue_fifo_processing(app_instance):
    """Verify queue processes waiting tokens in strict First-In, First-Out order."""
    service_id = "srv_office"

    # Generate tokens for two distinct students
    s1, m1, t1 = TokenService.generate_token("student_fifo_1", "Student One", service_id)
    s2, m2, t2 = TokenService.generate_token("student_fifo_2", "Student Two", service_id)

    assert s1 and s2

    # Staff calls next token -> Must be t1 (Student One)
    call_success, call_msg, called_token = QueueService.call_next(service_id, counter="Counter 4")
    assert call_success is True
    assert called_token["token_id"] == t1["token_id"]
    assert called_token["status"] == "CALLED"

    # Start service
    start_success, start_msg = QueueService.start_service(service_id, t1["token_id"])
    assert start_success is True
    assert TokenService.get_token_by_id(t1["token_id"])["status"] == "SERVING"

    # Complete service
    comp_success, comp_msg = QueueService.complete_service(service_id, t1["token_id"])
    assert comp_success is True
    assert TokenService.get_token_by_id(t1["token_id"])["status"] == "COMPLETED"

    # Next call must now yield t2 (Student Two)
    call2_success, call2_msg, called2 = QueueService.call_next(service_id, counter="Counter 4")
    assert call2_success is True
    assert called2["token_id"] == t2["token_id"]


def test_queue_pause_and_resume(app_instance):
    """Verify pausing a queue prevents calling next token until resumed."""
    service_id = "srv_accounts"

    TokenService.generate_token("pause_test_student", "Pause Student", service_id)

    # Pause queue
    QueueService.pause_queue(service_id)
    state = QueueService.get_queue_state(service_id)
    assert state["status"] == "PAUSED"

    # Calling next while paused must fail
    success, msg, _ = QueueService.call_next(service_id)
    assert success is False
    assert "paused" in msg.lower()

    # Resume queue
    QueueService.resume_queue(service_id)
    state_resumed = QueueService.get_queue_state(service_id)
    assert state_resumed["status"] == "OPEN"

    # Now calling next succeeds
    success_after, _, called = QueueService.call_next(service_id)
    assert success_after is True


def test_skip_token(app_instance):
    """Verify skipping an absent student marks them as SKIPPED."""
    service_id = "srv_exam"
    s, m, t = TokenService.generate_token("skip_student", "Skip Student", service_id)
    assert s is True

    # Call token
    QueueService.call_next(service_id)

    # Skip
    skip_success, skip_msg = QueueService.skip_token(service_id, t["token_id"])
    assert skip_success is True

    token_data = TokenService.get_token_by_id(t["token_id"])
    assert token_data["status"] == "SKIPPED"
