from flask import Blueprint, render_template, request, redirect, url_for, session, flash, jsonify
from routes.auth_routes import login_required, role_required
from firebase.firebase_config import get_firestore_client
from services.token_service import TokenService
from services.queue_service import QueueService
from services.prediction_service import PredictionService
from services.notification_service import NotificationService

student_bp = Blueprint("student", __name__, url_prefix="/student")


@student_bp.route("/dashboard")
@login_required
@role_required("student")
def dashboard():
    """Main student portal displaying active token, service cards, and real-time queues."""
    db = get_firestore_client()
    user_id = session.get("user_id")

    # Get user's active token if any
    active_token = TokenService.get_user_active_token(user_id)
    
    # Get active services with live queue stats
    services_docs = db.collection("services").where("is_active", "==", True).get()
    services_data = []

    for s_doc in services_docs:
        s = s_doc.to_dict()
        s_id = s.get("id")
        q_state = QueueService.get_queue_state(s_id)
        waiting = QueueService.get_waiting_tokens(s_id)
        
        # Calculate expected wait for someone joining now
        pred = PredictionService.calculate_wait_time(s_id, len(waiting))
        
        services_data.append({
            "service": s,
            "queue_state": q_state,
            "waiting_count": len(waiting),
            "current_token": q_state.get("current_token_number") or "None",
            "estimated_wait": pred["estimated_minutes"],
            "is_paused": q_state.get("status") == "PAUSED"
        })

    # Recent notifications
    notifications = NotificationService.get_user_notifications(user_id, limit=5)
    
    # Recent history
    all_tokens = TokenService.get_user_tokens(user_id)
    recent_history = all_tokens[:5]

    return render_template(
        "student/dashboard.html",
        active_token=active_token,
        services=services_data,
        notifications=notifications,
        recent_history=recent_history
    )


@student_bp.route("/services")
@login_required
@role_required("student")
def services():
    """Dedicated service catalog with detailed wait metrics and token actions."""
    db = get_firestore_client()
    services_docs = db.collection("services").where("is_active", "==", True).get()
    services_list = []

    for doc in services_docs:
        s = doc.to_dict()
        s_id = s.get("id")
        q_state = QueueService.get_queue_state(s_id)
        waiting = QueueService.get_waiting_tokens(s_id)
        pred = PredictionService.calculate_wait_time(s_id, len(waiting))

        services_list.append({
            "service": s,
            "queue_state": q_state,
            "waiting_count": len(waiting),
            "estimated_wait": pred["estimated_minutes"],
            "approximate_turn": pred["approximate_turn"]
        })

    return render_template("student/services.html", services=services_list)


@student_bp.route("/token/generate", methods=["POST"])
@login_required
@role_required("student")
def generate_token():
    """Generates a sequential digital token for the selected service."""
    service_id = request.form.get("service_id")
    user_id = session.get("user_id")
    user_name = session.get("user_name")

    if not service_id:
        flash("Please select a service.", "warning")
        return redirect(url_for("student.services"))

    success, message, token_data = TokenService.generate_token(user_id, user_name, service_id)

    if success:
        flash(f"Token {token_data['token_number']} issued successfully!", "success")
        return redirect(url_for("student.view_token", token_id=token_data["token_id"]))
    else:
        flash(message, "danger")
        if token_data and "token_id" in token_data:
            return redirect(url_for("student.view_token", token_id=token_data["token_id"]))
        return redirect(url_for("student.dashboard"))


@student_bp.route("/token/<token_id>")
@login_required
@role_required("student")
def view_token(token_id):
    """Live token display card showing real-time position, wait time, and counter."""
    token = TokenService.get_token_by_id(token_id)
    if not token:
        flash("Token not found.", "warning")
        return redirect(url_for("student.dashboard"))

    # Security check: User can only view their own token
    if token.get("user_id") != session.get("user_id"):
        flash("Unauthorized to view this token.", "danger")
        return redirect(url_for("student.dashboard"))

    # Fetch latest queue state
    service_id = token.get("service_id")
    q_state = QueueService.get_queue_state(service_id)

    return render_template("student/token.html", token=token, queue_state=q_state)


@student_bp.route("/token/<token_id>/cancel", methods=["POST"])
@login_required
@role_required("student")
def cancel_token(token_id):
    """Allows student to cancel their active token."""
    user_id = session.get("user_id")
    success, message = TokenService.cancel_token(token_id, user_id)
    
    if success:
        flash(message, "info")
    else:
        flash(message, "danger")

    return redirect(url_for("student.dashboard"))


@student_bp.route("/history")
@login_required
@role_required("student")
def history():
    """Historical record of all tokens requested by the student."""
    user_id = session.get("user_id")
    tokens = TokenService.get_user_tokens(user_id)
    return render_template("student/history.html", tokens=tokens)


@student_bp.route("/queue-status")
@login_required
@role_required("student")
def queue_status():
    """Live college-wide monitor showing all service queues in real time."""
    db = get_firestore_client()
    services_docs = db.collection("services").where("is_active", "==", True).get()
    overview = []

    for s_doc in services_docs:
        s = s_doc.to_dict()
        s_id = s.get("id")
        q_state = QueueService.get_queue_state(s_id)
        waiting = QueueService.get_waiting_tokens(s_id)
        pred = PredictionService.calculate_wait_time(s_id, len(waiting))

        overview.append({
            "service": s,
            "queue_state": q_state,
            "waiting_tokens": waiting,
            "waiting_count": len(waiting),
            "estimated_wait": pred["estimated_minutes"]
        })

    return render_template("student/queue_status.html", overview=overview)
