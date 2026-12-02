import os
from datetime import datetime, timezone
from flask import Flask, render_template, session, jsonify
from config import config_by_name, Config
from firebase.firebase_config import init_firebase, get_firestore_client
from services.notification_service import NotificationService
from services.time_utils import IST, now_ist, format_ist_time, format_ist_datetime


def create_app(config_name=None):
    """Application Factory for Cloud-Based Smart Queue Management System."""
    if config_name is None:
        config_name = os.getenv("FLASK_ENV", "development").lower()

    app = Flask(__name__)
    cfg = config_by_name.get(config_name, config_by_name["default"])
    app.config.from_object(cfg)

    # Initialize Firebase/Firestore Client
    init_firebase(cfg)

    # Register Blueprints
    from routes.auth_routes import auth_bp
    from routes.student_routes import student_bp
    from routes.staff_routes import staff_bp
    from routes.admin_routes import admin_bp
    from routes.api_routes import api_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(staff_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(api_bp)

    # Context Processors & Template Helpers
    @app.context_processor
    def inject_global_template_vars():
        user_id = session.get("user_id")
        unread_count = 0
        if user_id:
            try:
                unread_count = NotificationService.get_unread_count(user_id)
            except Exception:
                unread_count = 0

        return {
            "current_user": {
                "id": session.get("user_id"),
                "name": session.get("user_name"),
                "email": session.get("user_email"),
                "role": session.get("user_role")
            } if user_id else None,
            "unread_count": unread_count,
            "firebase_config": cfg.FIREBASE_CLIENT_CONFIG,
            "now_year": now_ist().year
        }

    # Template Filters
    @app.template_filter("status_badge")
    def status_badge_filter(status):
        badges = {
            "WAITING": "badge-status-waiting",
            "CALLED": "badge-status-called",
            "SERVING": "badge-status-serving",
            "COMPLETED": "badge-status-completed",
            "SKIPPED": "badge-status-skipped",
            "CANCELLED": "badge-status-cancelled",
            "OPEN": "badge-status-open",
            "PAUSED": "badge-status-paused",
            "CLOSED": "badge-status-closed"
        }
        return badges.get(str(status).upper(), "bg-secondary text-white")

    @app.template_filter("format_dt")
    def format_datetime_filter(iso_str):
        return format_ist_datetime(iso_str)

    @app.template_filter("format_time")
    def format_time_filter(iso_str):
        return format_ist_time(iso_str)

    # Error Handlers
    @app.errorhandler(404)
    def page_not_found(e):
        return render_template("404.html"), 404

    @app.errorhandler(403)
    def forbidden(e):
        return render_template("403.html"), 403

    @app.errorhandler(500)
    def internal_server_error(e):
        return render_template("500.html"), 500

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
