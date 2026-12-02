import json
import time
import queue
from flask import Blueprint, Response, request, session, jsonify
from firebase.firebase_config import get_firestore_client
from firebase.firestore_service import event_bus
from services.queue_service import QueueService
from services.token_service import TokenService
from services.notification_service import NotificationService
from services.analytics_service import AnalyticsService
from services.prediction_service import PredictionService

api_bp = Blueprint("api", __name__, url_prefix="/api")


@api_bp.route("/queue/state/<service_id>")
def get_queue_state(service_id):
    """Returns JSON representation of live queue state and metrics."""
    q_state = QueueService.get_queue_state(service_id)
    waiting = QueueService.get_waiting_tokens(service_id)
    pred = PredictionService.calculate_wait_time(service_id, len(waiting))

    return jsonify({
        "success": True,
        "queue_state": q_state,
        "waiting_count": len(waiting),
        "estimated_wait": pred["estimated_minutes"],
        "approximate_turn": pred["approximate_turn"],
        "is_paused": q_state.get("status") == "PAUSED"
    })


@api_bp.route("/token/<token_id>")
def get_token_status(token_id):
    """Returns updated status, position, and prediction for a single token."""
    token = TokenService.get_token_by_id(token_id)
    if not token:
        return jsonify({"success": False, "message": "Token not found"}), 404

    service_id = token.get("service_id")
    q_state = QueueService.get_queue_state(service_id)

    return jsonify({
        "success": True,
        "token": token,
        "current_token_number": q_state.get("current_token_number"),
        "queue_status": q_state.get("status")
    })


@api_bp.route("/notifications")
def get_notifications():
    """Returns notifications and unread count for current user."""
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"success": False, "notifications": [], "unread_count": 0})

    notifications = NotificationService.get_user_notifications(user_id, limit=15)
    unread_count = NotificationService.get_unread_count(user_id)

    return jsonify({
        "success": True,
        "notifications": notifications,
        "unread_count": unread_count
    })


@api_bp.route("/notifications/<notif_id>/read", methods=["POST"])
def mark_notification_read(notif_id):
    """Marks single notification as read."""
    user_id = session.get("user_id")
    success = NotificationService.mark_as_read(notif_id, user_id)
    return jsonify({"success": success})


@api_bp.route("/notifications/read-all", methods=["POST"])
def mark_all_notifications_read():
    """Marks all user notifications as read."""
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"success": False}), 401
    success = NotificationService.mark_all_as_read(user_id)
    return jsonify({"success": success})


@api_bp.route("/analytics/data")
def get_analytics_data():
    """Returns filtered analytics datasets for Chart.js."""
    date_filter = request.args.get("filter", "all")
    chart_data = AnalyticsService.get_chart_data(date_filter=date_filter)
    return jsonify({"success": True, "data": chart_data})


@api_bp.route("/queue/stream/<service_id>")
def queue_event_stream(service_id):
    """
    Server-Sent Events (SSE) endpoint providing real-time queue synchronization.
    Whenever staff calls, starts, completes, or skips a token, an instant SSE update is pushed.
    """
    def event_generator():
        client_queue = queue.Queue(maxsize=50)

        def on_event(event):
            # Check if event pertains to this service or its tokens
            col = event.get("collection")
            data = event.get("data") or {}
            
            if col == "queue_states" and event.get("id") == service_id:
                try:
                    client_queue.put_nowait(event)
                except queue.Full:
                    pass
            elif col == "tokens" and data.get("service_id") == service_id:
                try:
                    client_queue.put_nowait(event)
                except queue.Full:
                    pass

        event_bus.subscribe(on_event)

        # Initial handshake ping with current state
        initial_state = QueueService.get_queue_state(service_id)
        waiting = QueueService.get_waiting_tokens(service_id)
        yield f"event: init\ndata: {json.dumps({'state': initial_state, 'waiting_count': len(waiting)})}\n\n"

        try:
            while True:
                try:
                    event = client_queue.get(timeout=15.0)
                    yield f"event: update\ndata: {json.dumps(event)}\n\n"
                except queue.Empty:
                    # Keep-alive heartbeat comment
                    yield ": keepalive\n\n"
        finally:
            event_bus.unsubscribe(on_event)

    return Response(event_generator(), mimetype="text/event-stream", headers={
        "Cache-Control": "no-cache",
        "X-Accel-Buffering": "no",
        "Connection": "keep-alive"
    })


@api_bp.route("/token/<token_id>/stream")
def token_event_stream(token_id):
    """
    Server-Sent Events (SSE) endpoint for single token tracking.
    Pushes instantaneous updates directly to the student's browser.
    """
    def event_generator():
        client_queue = queue.Queue(maxsize=50)

        def on_event(event):
            col = event.get("collection")
            if col == "tokens" and event.get("id") == token_id:
                try:
                    client_queue.put_nowait(event)
                except queue.Full:
                    pass
            elif col == "queue_states":
                # Queue state might change current token
                try:
                    client_queue.put_nowait(event)
                except queue.Full:
                    pass

        event_bus.subscribe(on_event)

        # Initial state
        curr_token = TokenService.get_token_by_id(token_id)
        yield f"event: init\ndata: {json.dumps({'token': curr_token})}\n\n"

        try:
            while True:
                try:
                    event = client_queue.get(timeout=15.0)
                    latest = TokenService.get_token_by_id(token_id)
                    yield f"event: update\ndata: {json.dumps({'event': event, 'token': latest})}\n\n"
                except queue.Empty:
                    yield ": keepalive\n\n"
        finally:
            event_bus.unsubscribe(on_event)

    return Response(event_generator(), mimetype="text/event-stream", headers={
        "Cache-Control": "no-cache",
        "X-Accel-Buffering": "no",
        "Connection": "keep-alive"
    })
