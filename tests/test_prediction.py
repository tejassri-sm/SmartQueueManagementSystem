import pytest
from app import create_app
from services.prediction_service import PredictionService


@pytest.fixture
def app_instance():
    app = create_app("testing")
    return app


def test_wait_time_calculation_deterministic(app_instance):
    """Verify waiting time prediction is deterministic and not random."""
    service_id = "srv_accounts"
    
    # People ahead = 0 -> estimated wait = 0
    pred0 = PredictionService.calculate_wait_time(service_id, 0)
    assert pred0["estimated_minutes"] == 0

    # People ahead = 4 with 1 counter and avg time = 5.0
    pred4_a = PredictionService.calculate_wait_time(service_id, 4)
    pred4_b = PredictionService.calculate_wait_time(service_id, 4)

    # Must be strictly deterministic (equal values, not random)
    assert pred4_a["estimated_minutes"] == pred4_b["estimated_minutes"]
    assert pred4_a["estimated_minutes"] > 0
    assert "approximate_turn" in pred4_a


def test_wait_time_scales_with_queue_depth(app_instance):
    """Verify wait time increases monotonically as more people are ahead."""
    service_id = "srv_exam"

    pred_2 = PredictionService.calculate_wait_time(service_id, 2)
    pred_5 = PredictionService.calculate_wait_time(service_id, 5)

    assert pred_5["estimated_minutes"] > pred_2["estimated_minutes"]


def test_historical_duration_recording(app_instance):
    """Verify completed durations update running service average."""
    service_id = "srv_cert"

    # Record 3 completions of 180 seconds (3.0 mins) each
    PredictionService.record_completed_service_duration(service_id, 180)
    PredictionService.record_completed_service_duration(service_id, 180)
    PredictionService.record_completed_service_duration(service_id, 180)

    avg_time = PredictionService.get_service_average_time(service_id)
    assert avg_time > 0


def test_approximate_turn_timing_in_ist(app_instance):
    """Verify approximate turn timing uses Indian Standard Time (IST, UTC+05:30)."""
    from datetime import timedelta
    from services.time_utils import now_ist, format_ist_time, format_ist_datetime

    service_id = "srv_accounts"
    pred = PredictionService.calculate_wait_time(service_id, 2)
    est_min = pred["estimated_minutes"]

    expected_turn_dt = now_ist() + timedelta(minutes=est_min)
    expected_turn_str = expected_turn_dt.strftime("%I:%M %p")

    # approximate_turn should match current IST turn time (within 1 minute boundary window)
    assert pred["approximate_turn"] == expected_turn_str

    # Test UTC conversion to IST in template filters
    utc_iso = "2026-11-17T12:00:00+00:00"
    # In IST (UTC+05:30), 12:00 UTC is 17:30 (05:30 PM)
    assert format_ist_time(utc_iso) == "05:30 PM"
    assert "05:30 PM" in format_ist_datetime(utc_iso)
