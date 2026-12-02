import pytest
from app import create_app


@pytest.fixture
def client():
    app = create_app("testing")
    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False
    with app.test_client() as client:
        yield client


def test_landing_page(client):
    """Verify landing page renders successfully."""
    response = client.get("/")
    assert response.status_code == 200
    assert b"SmartQueue" in response.data
    assert b"Campus Service" in response.data


def test_login_and_student_flow(client):
    """Verify student login, dashboard access, and token generation."""
    # 1. Login with demo student
    res = client.post("/login", data={
        "email": "student@college.edu",
        "password": "Student@123"
    }, follow_redirects=True)
    assert res.status_code == 200
    assert b"Student Dashboard" in res.data or b"Alex Student" in res.data

    # 2. Access services directory
    res_services = client.get("/student/services")
    assert res_services.status_code == 200
    assert b"Campus Services Directory" in res_services.data

    # 3. Access queue monitor
    res_monitor = client.get("/student/queue-status")
    assert res_monitor.status_code == 200
    assert b"Live Campus Queue Monitor" in res_monitor.data

    # 4. Access history
    res_hist = client.get("/student/history")
    assert res_hist.status_code == 200
    assert b"My Token History" in res_hist.data


def test_staff_dashboard_flow(client):
    """Verify staff login and counter dashboard access."""
    res = client.post("/login", data={
        "email": "staff.accounts@college.edu",
        "password": "Staff@123"
    }, follow_redirects=True)
    assert res.status_code == 200
    assert b"Counter Dashboard" in res.data or b"Accounts Officer" in res.data

    # Test API state
    res_api = client.get("/api/queue/state/srv_accounts")
    assert res_api.status_code == 200
    json_data = res_api.get_json()
    assert json_data["success"] is True
    assert "waiting_count" in json_data


def test_admin_dashboard_flow(client):
    """Verify admin login and management consoles."""
    # Login as Admin
    res = client.post("/login", data={
        "email": "admin@college.edu",
        "password": "Admin@123"
    }, follow_redirects=True)
    assert res.status_code == 200
    assert b"Administrator Command Center" in res.data

    # Check users view
    res_users = client.get("/admin/users")
    assert res_users.status_code == 200
    assert b"User Directory" in res_users.data

    # Check staff management
    res_staff = client.get("/admin/staff")
    assert res_staff.status_code == 200
    assert b"Staff Management" in res_staff.data

    # Check services management
    res_services = client.get("/admin/services")
    assert res_services.status_code == 200
    assert b"Campus Services" in res_services.data

    # Check tokens ledger
    res_tokens = client.get("/admin/tokens")
    assert res_tokens.status_code == 200
    assert b"Campus Token Ledger" in res_tokens.data

    # Check analytics
    res_analytics = client.get("/admin/analytics")
    assert res_analytics.status_code == 200
    assert b"Queue Intelligence" in res_analytics.data

    # Check analytics JSON API
    res_api_data = client.get("/api/analytics/data?filter=all")
    assert res_api_data.status_code == 200
    assert res_api_data.get_json()["success"] is True


def test_unauthorized_access_protection(client):
    """Verify unauthenticated requests cannot access protected dashboards."""
    res_student = client.get("/student/dashboard", follow_redirects=False)
    assert res_student.status_code == 302
    assert "/login" in res_student.headers["Location"]

    res_staff = client.get("/staff/dashboard", follow_redirects=False)
    assert res_staff.status_code == 302
    assert "/login" in res_staff.headers["Location"]

    res_admin = client.get("/admin/dashboard", follow_redirects=False)
    assert res_admin.status_code == 302
    assert "/login" in res_admin.headers["Location"]
