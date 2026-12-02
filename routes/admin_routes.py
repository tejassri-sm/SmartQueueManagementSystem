import uuid
from datetime import datetime, timezone
from flask import Blueprint, render_template, request, redirect, url_for, session, flash, jsonify
from routes.auth_routes import login_required, role_required
from firebase.firebase_config import get_firestore_client
from services.auth_service import AuthService
from services.analytics_service import AnalyticsService
from services.time_utils import now_ist_iso

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/dashboard")
@login_required
@role_required("admin")
def dashboard():
    """Admin central command overview."""
    db = get_firestore_client()
    summary = AnalyticsService.get_admin_summary()

    # Active services with queue states
    services_docs = db.collection("services").get()
    services = []
    for s_doc in services_docs:
        s = s_doc.to_dict()
        q_doc = db.collection("queue_states").document(s["id"]).get()
        q_state = q_doc.to_dict() if q_doc.exists else {}
        services.append({
            "service": s,
            "queue_state": q_state
        })

    # Recent tokens
    all_tokens = [d.to_dict() for d in db.collection("tokens").get()]
    all_tokens.sort(key=lambda t: t.get("created_at", ""), reverse=True)
    recent_tokens = all_tokens[:8]

    return render_template(
        "admin/dashboard.html",
        summary=summary,
        services=services,
        recent_tokens=recent_tokens
    )


@admin_bp.route("/users")
@login_required
@role_required("admin")
def users():
    """User directory with role filtering and status toggling."""
    role_filter = request.args.get("role")
    search_query = request.args.get("q", "").strip().lower()

    users_list = AuthService.get_all_users(role=role_filter)
    if search_query:
        users_list = [
            u for u in users_list 
            if search_query in u.get("name", "").lower() 
            or search_query in u.get("email", "").lower()
            or search_query in (u.get("student_id") or "").lower()
            or search_query in (u.get("staff_id") or "").lower()
        ]

    return render_template("admin/users.html", users=users_list, role_filter=role_filter, search_query=search_query)


@admin_bp.route("/users/<user_id>/toggle", methods=["POST"])
@login_required
@role_required("admin")
def toggle_user(user_id):
    """Activates or deactivates user account."""
    if user_id == session.get("user_id"):
        flash("You cannot deactivate your own administrator account.", "danger")
        return redirect(url_for("admin.users"))

    success, message = AuthService.toggle_user_status(user_id)
    flash(message, "success" if success else "danger")
    return redirect(url_for("admin.users"))


@admin_bp.route("/staff", methods=["GET", "POST"])
@login_required
@role_required("admin")
def staff():
    """Staff directory and registration portal."""
    db = get_firestore_client()

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        staff_id = request.form.get("staff_id", "").strip()
        counter = request.form.get("counter", "").strip()
        assigned_services = request.form.getlist("assigned_services")

        success, result = AuthService.register_user(
            name=name,
            email=email,
            password=password,
            role="staff",
            staff_id=staff_id,
            is_admin_creator=True
        )

        if success:
            # Update assignments and counter
            AuthService.update_staff_assignment(result["id"], assigned_services, counter)
            flash(f"Staff member {name} created and assigned successfully.", "success")
            return redirect(url_for("admin.staff"))
        else:
            flash(result, "danger")

    staff_members = AuthService.get_all_users(role="staff")
    all_services = [d.to_dict() for d in db.collection("services").get()]

    return render_template("admin/staff.html", staff_members=staff_members, services=all_services)


@admin_bp.route("/staff/<staff_user_id>/assign", methods=["POST"])
@login_required
@role_required("admin")
def assign_staff(staff_user_id):
    """Updates service and counter assignments for existing staff."""
    counter = request.form.get("counter", "").strip()
    assigned_services = request.form.getlist("assigned_services")

    success, message = AuthService.update_staff_assignment(staff_user_id, assigned_services, counter)
    flash(message, "success" if success else "danger")
    return redirect(url_for("admin.staff"))


@admin_bp.route("/services", methods=["GET", "POST"])
@login_required
@role_required("admin")
def services():
    """Service catalog management."""
    db = get_firestore_client()

    if request.method == "POST":
        code = request.form.get("code", "").strip().upper()
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()
        counter = request.form.get("counter", "Counter 1").strip()
        active_counters = int(request.form.get("active_counters", 1))
        avg_service_time = float(request.form.get("avg_service_time", 5.0))

        if not code or not name:
            flash("Service code and name are required.", "danger")
            return redirect(url_for("admin.services"))

        # Check for existing service with same code
        existing = db.collection("services").where("code", "==", code).get()
        if existing:
            flash(f"A service with code '{code}' already exists.", "danger")
            return redirect(url_for("admin.services"))

        service_id = f"srv_{uuid.uuid4().hex[:8]}"
        now_iso = now_ist_iso()
        srv_data = {
            "id": service_id,
            "code": code,
            "name": name,
            "description": description,
            "counter": counter,
            "active_counters": active_counters,
            "avg_service_time": avg_service_time,
            "is_active": True,
            "created_at": now_iso
        }
        db.collection("services").document(service_id).set(srv_data)

        # Initialize queue state
        from services.queue_service import QueueService
        QueueService.get_queue_state(service_id)

        flash(f"Service '{name}' ({code}) created successfully.", "success")
        return redirect(url_for("admin.services"))

    all_services = [d.to_dict() for d in db.collection("services").get()]
    all_services.sort(key=lambda s: s.get("code", ""))
    return render_template("admin/services.html", services=all_services)


@admin_bp.route("/services/<service_id>/toggle", methods=["POST"])
@login_required
@role_required("admin")
def toggle_service(service_id):
    """Enables or disables service availability."""
    db = get_firestore_client()
    doc_ref = db.collection("services").document(service_id)
    doc = doc_ref.get()

    if not doc.exists:
        flash("Service not found.", "warning")
        return redirect(url_for("admin.services"))

    current_val = doc.to_dict().get("is_active", True)
    new_val = not current_val
    doc_ref.update({"is_active": new_val})

    flash(f"Service status changed to {'Active' if new_val else 'Inactive'}.", "success")
    return redirect(url_for("admin.services"))


@admin_bp.route("/services/<service_id>/edit", methods=["POST"])
@login_required
@role_required("admin")
def edit_service(service_id):
    """Edits service details."""
    db = get_firestore_client()
    doc_ref = db.collection("services").document(service_id)
    doc = doc_ref.get()

    if not doc.exists:
        flash("Service not found.", "warning")
        return redirect(url_for("admin.services"))

    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip()
    counter = request.form.get("counter", "Counter 1").strip()
    active_counters = int(request.form.get("active_counters", 1))
    avg_service_time = float(request.form.get("avg_service_time", 5.0))

    doc_ref.update({
        "name": name,
        "description": description,
        "counter": counter,
        "active_counters": active_counters,
        "avg_service_time": avg_service_time
    })

    flash("Service updated successfully.", "success")
    return redirect(url_for("admin.services"))


@admin_bp.route("/tokens")
@login_required
@role_required("admin")
def tokens():
    """All-token audit log with filtering and search."""
    db = get_firestore_client()
    service_filter = request.args.get("service")
    status_filter = request.args.get("status")
    search_query = request.args.get("q", "").strip().lower()

    tokens_query = db.collection("tokens")
    if service_filter:
        tokens_query = tokens_query.where("service_id", "==", service_filter)
    if status_filter:
        tokens_query = tokens_query.where("status", "==", status_filter)

    token_list = [d.to_dict() for d in tokens_query.get()]

    if search_query:
        token_list = [
            t for t in token_list
            if search_query in t.get("token_number", "").lower()
            or search_query in t.get("user_name", "").lower()
            or search_query in t.get("service_name", "").lower()
        ]

    token_list.sort(key=lambda t: t.get("created_at", ""), reverse=True)
    services = [d.to_dict() for d in db.collection("services").get()]

    return render_template(
        "admin/tokens.html",
        tokens=token_list,
        services=services,
        selected_service=service_filter,
        selected_status=status_filter,
        search_query=search_query
    )


@admin_bp.route("/analytics")
@login_required
@role_required("admin")
def analytics():
    """In-depth queue performance and predictive analytics."""
    date_filter = request.args.get("filter", "all")
    summary = AnalyticsService.get_admin_summary()
    chart_data = AnalyticsService.get_chart_data(date_filter=date_filter)

    return render_template(
        "admin/analytics.html",
        summary=summary,
        chart_data=chart_data,
        active_filter=date_filter
    )
