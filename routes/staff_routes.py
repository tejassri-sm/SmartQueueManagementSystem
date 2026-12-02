from flask import Blueprint, render_template, request, redirect, url_for, session, flash, jsonify
from routes.auth_routes import login_required, role_required
from firebase.firebase_config import get_firestore_client
from services.queue_service import QueueService
from services.auth_service import AuthService

staff_bp = Blueprint("staff", __name__, url_prefix="/staff")


def get_staff_services(staff_user):
    """Retrieves list of services assigned to the staff member."""
    db = get_firestore_client()
    assigned_ids = staff_user.get("assigned_services", [])
    
    all_active = [d.to_dict() for d in db.collection("services").where("is_active", "==", True).get()]
    if not assigned_ids:
        # If no specific assignment, grant access to all active services
        return all_active
    
    assigned_services = [s for s in all_active if s.get("id") in assigned_ids]
    return assigned_services if assigned_services else all_active


@staff_bp.route("/dashboard")
@login_required
@role_required("staff", "admin")
def dashboard():
    """Staff dashboard showing assigned service queues and processing counter."""
    user_id = session.get("user_id")
    staff_user = AuthService.get_user_by_id(user_id)
    if not staff_user:
        flash("Staff profile not found.", "danger")
        return redirect(url_for("auth.login"))

    services = get_staff_services(staff_user)
    if not services:
        flash("No active services assigned to your staff profile.", "warning")
        return render_template("staff/dashboard.html", services=[], selected_service=None, data=None)

    # Selected service: from query parameter or first assigned service
    selected_service_id = request.args.get("service_id")
    if not selected_service_id or not any(s["id"] == selected_service_id for s in services):
        selected_service_id = services[0]["id"]

    selected_service = next((s for s in services if s["id"] == selected_service_id), services[0])
    data = QueueService.get_staff_dashboard_data(selected_service_id)

    # Counter assigned to staff or service counter
    counter_name = staff_user.get("counter") or selected_service.get("counter", "Counter 1")

    return render_template(
        "staff/dashboard.html",
        services=services,
        selected_service=selected_service,
        data=data,
        counter_name=counter_name
    )


@staff_bp.route("/queue/<service_id>")
@login_required
@role_required("staff", "admin")
def view_queue(service_id):
    """Direct link to specific queue management board."""
    return redirect(url_for("staff.dashboard", service_id=service_id))


@staff_bp.route("/call-next", methods=["POST"])
@login_required
@role_required("staff", "admin")
def call_next():
    """Pulls next waiting student from FIFO queue."""
    service_id = request.form.get("service_id")
    counter = request.form.get("counter")
    staff_id = session.get("user_id")
    staff_name = session.get("user_name")

    success, message, token = QueueService.call_next(service_id, staff_id, staff_name, counter)
    if success:
        flash(message, "success")
    else:
        flash(message, "warning")

    return redirect(url_for("staff.dashboard", service_id=service_id))


@staff_bp.route("/recall", methods=["POST"])
@login_required
@role_required("staff", "admin")
def recall():
    """Re-summons the currently called student."""
    service_id = request.form.get("service_id")
    token_id = request.form.get("token_id")
    counter = request.form.get("counter")

    success, message = QueueService.recall(service_id, token_id, counter)
    if success:
        flash(message, "info")
    else:
        flash(message, "warning")

    return redirect(url_for("staff.dashboard", service_id=service_id))


@staff_bp.route("/start-service", methods=["POST"])
@login_required
@role_required("staff", "admin")
def start_service():
    """Marks student's service started."""
    service_id = request.form.get("service_id")
    token_id = request.form.get("token_id")

    success, message = QueueService.start_service(service_id, token_id)
    if success:
        flash(message, "success")
    else:
        flash(message, "danger")

    return redirect(url_for("staff.dashboard", service_id=service_id))


@staff_bp.route("/complete-service", methods=["POST"])
@login_required
@role_required("staff", "admin")
def complete_service():
    """Finalizes token processing and updates analytics."""
    service_id = request.form.get("service_id")
    token_id = request.form.get("token_id")

    success, message = QueueService.complete_service(service_id, token_id)
    if success:
        flash(message, "success")
    else:
        flash(message, "danger")

    return redirect(url_for("staff.dashboard", service_id=service_id))


@staff_bp.route("/skip-token", methods=["POST"])
@login_required
@role_required("staff", "admin")
def skip_token():
    """Skips an absent student from the active queue."""
    service_id = request.form.get("service_id")
    token_id = request.form.get("token_id")

    success, message = QueueService.skip_token(service_id, token_id)
    if success:
        flash(message, "warning")
    else:
        flash(message, "danger")

    return redirect(url_for("staff.dashboard", service_id=service_id))


@staff_bp.route("/pause-queue", methods=["POST"])
@login_required
@role_required("staff", "admin")
def pause_queue():
    """Freezes token calling on this queue."""
    service_id = request.form.get("service_id")
    success, message = QueueService.pause_queue(service_id)
    flash(message, "warning")
    return redirect(url_for("staff.dashboard", service_id=service_id))


@staff_bp.route("/resume-queue", methods=["POST"])
@login_required
@role_required("staff", "admin")
def resume_queue():
    """Unfreezes token calling on this queue."""
    service_id = request.form.get("service_id")
    success, message = QueueService.resume_queue(service_id)
    flash(message, "success")
    return redirect(url_for("staff.dashboard", service_id=service_id))
