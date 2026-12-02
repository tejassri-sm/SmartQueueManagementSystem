from functools import wraps
from flask import Blueprint, render_template, request, redirect, url_for, session, flash, jsonify
from services.auth_service import AuthService

auth_bp = Blueprint("auth", __name__)


def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            flash("Please sign in to access this page.", "warning")
            return redirect(url_for("auth.login", next=request.url))
        return f(*args, **kwargs)
    return decorated_function


def role_required(*allowed_roles):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if "user_id" not in session:
                flash("Please sign in to access this page.", "warning")
                return redirect(url_for("auth.login", next=request.url))
            
            user_role = session.get("user_role", "").lower()
            if user_role not in [r.lower() for r in allowed_roles]:
                flash("Unauthorized access: You do not have permission for this section.", "danger")
                if user_role == "student":
                    return redirect(url_for("student.dashboard"))
                elif user_role == "staff":
                    return redirect(url_for("staff.dashboard"))
                elif user_role == "admin":
                    return redirect(url_for("admin.dashboard"))
                return redirect(url_for("auth.login"))
            return f(*args, **kwargs)
        return decorated_function
    return decorator


@auth_bp.route("/")
def index():
    """Landing page or direct redirect for authenticated users."""
    if "user_id" in session:
        role = session.get("user_role")
        if role == "student":
            return redirect(url_for("student.dashboard"))
        elif role == "staff":
            return redirect(url_for("staff.dashboard"))
        elif role == "admin":
            return redirect(url_for("admin.dashboard"))
            
    # Retrieve current active services for landing page showcase
    from firebase.firebase_config import get_firestore_client
    db = get_firestore_client()
    services_docs = db.collection("services").where("is_active", "==", True).get()
    services = [d.to_dict() for d in services_docs]
    return render_template("index.html", services=services)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """User login endpoint supporting Student, Staff, and Admin credentials."""
    if "user_id" in session:
        role = session.get("user_role")
        if role == "student":
            return redirect(url_for("student.dashboard"))
        elif role == "staff":
            return redirect(url_for("staff.dashboard"))
        elif role == "admin":
            return redirect(url_for("admin.dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        success, result = AuthService.authenticate_user(email, password)
        if success:
            session.clear()
            session["user_id"] = result["id"]
            session["user_name"] = result["name"]
            session["user_email"] = result["email"]
            session["user_role"] = result["role"]
            session.permanent = True

            flash(f"Welcome back, {result['name']}!", "success")
            
            next_url = request.args.get("next")
            if next_url and next_url.startswith("/"):
                return redirect(next_url)

            if result["role"] == "student":
                return redirect(url_for("student.dashboard"))
            elif result["role"] == "staff":
                return redirect(url_for("staff.dashboard"))
            elif result["role"] == "admin":
                return redirect(url_for("admin.dashboard"))
            return redirect(url_for("auth.index"))
        else:
            flash(result, "danger")

    return render_template("login.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """Self-registration endpoint for students (security enforced)."""
    if "user_id" in session:
        return redirect(url_for("auth.index"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        student_id = request.form.get("student_id", "").strip()

        # Enforce student role for self-registration
        success, result = AuthService.register_user(
            name=name,
            email=email,
            password=password,
            role="student",
            student_id=student_id,
            is_admin_creator=False
        )

        if success:
            flash("Registration successful! Please log in with your credentials.", "success")
            return redirect(url_for("auth.login"))
        else:
            flash(result, "danger")

    return render_template("register.html")


@auth_bp.route("/logout")
def logout():
    """Terminates user session safely."""
    session.clear()
    flash("You have been signed out successfully.", "info")
    return redirect(url_for("auth.login"))
