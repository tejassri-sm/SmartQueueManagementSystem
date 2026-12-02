# Cloud-Based Smart Queue Management and Waiting Time Prediction System

A production-ready, full-stack, cloud-powered queue intelligence system engineered for college service areas including Accounts/Fee Payment, Examination Section, Certificate Section, and College Administration Office.

Eliminates physical standing lines and overcrowding by empowering students to generate digital tokens, track their live queue position, receive wait-time predictions, and get automatic milestone notifications on their devices. Counter staff manage and process tokens via an intuitive dashboard, while administrators oversee queues, personnel, and analytics.

---

## 1. Key Features

### For Students
- **Digital Token Generation:** Instant sequential tokens (`A001`, `E001`, `C001`, `O001`) with service-level duplicate request prevention.
- **Real-Time Queue Tracking:** Live position in line, number of people ahead, and current serving token updated automatically without page reloads.
- **Waiting Time Prediction:** Deterministic wait-time estimation and approximate turn timestamp in Indian Standard Time (IST, e.g. `10:42 AM`) based on historical counter performance and active counter capacity.
- **Milestone Alerts:** In-app audio chime alerts and visual notifications when 3 people are ahead, 1 person is ahead, and when called to a counter.
- **Token Cancellation:** Option to cancel active tokens and release the queue position.
- **Personal History:** Complete log of past tokens, counters, and service durations.

### For Staff
- **Counter Dashboard:** Prominent display of the current serving token and summary KPIs (waiting count, completed count, average wait time, average service duration).
- **FIFO Queue Processing:** Call Next, Start Service, Complete Service, and Skip Token (for no-shows).
- **Audio/Visual Recall:** Re-alert called students who haven't reported to the counter.
- **Queue Flow Control:** Freeze and resume queues with status broadcast (`OPEN`, `PAUSED`, `CLOSED`).
- **Counter Multi-Tenancy:** Staff only see queues assigned to their respective counter.

### For Administrators
- **Executive Command Center:** Real-time KPI summaries across all campus departments.
- **User Management:** Search, filter, activate, and deactivate student, staff, and admin accounts.
- **Staff Management:** Register new staff and allocate counters and assigned services.
- **Configurable Services:** Add new department counters, change token prefixes, adjust capacities, and edit expected service times.
- **Audit Ledger:** Search and filter all tokens across campus by service, status, or student name.
- **Interactive Analytics:** Interactive Chart.js charts (daily volume, service distribution, peak hours, service wait vs service time) with dynamic date filtering (Today, This Week, This Month, All Time).

---

## 2. Technology Stack

- **Backend:** Python 3.10+, Flask 3.0, Werkzeug (PBKDF2 SHA-256 password hashing)
- **Database / Cloud:** Firebase Firestore (Google Cloud Firestore client & Firebase Admin SDK, with integrated local fallback storage engine for offline demos)
- **Real-Time Synchronization:** Server-Sent Events (SSE) and Firestore Snapshot Listeners
- **Frontend:** HTML5, CSS3, JavaScript (ES6+), Bootstrap 5.3, Bootstrap Icons, Chart.js 4.4
- **Testing:** Pytest (19 unit, integration, and HTTP route tests)

---

## 3. Project Structure

```text
smart_queue_system/
│
├── app.py                      # Flask Application Factory & Server Entry Point
├── config.py                   # Environment-specific configuration classes
├── firestore.rules             # Production Firebase Firestore Security Rules
├── requirements.txt            # Python dependencies
├── README.md                   # Complete system documentation
├── .env.example                # Environment variables template
├── .env                        # Active local environment variables
├── .gitignore                  # Git ignore rules
│
├── services/                   # Modular Business Logic Layer
│   ├── auth_service.py         # Registration, authentication, user management
│   ├── token_service.py        # Token issuance, sequencing, duplicate prevention
│   ├── queue_service.py        # FIFO queue logic, staff actions, pause/resume
│   ├── prediction_service.py   # Deterministic wait-time prediction engine
│   ├── notification_service.py # In-app notifications & milestone triggers
│   └── analytics_service.py    # Metric aggregations for Chart.js
│
├── routes/                     # Blueprint Route Controllers
│   ├── auth_routes.py          # /login, /register, /logout, access decorators
│   ├── student_routes.py       # /student/dashboard, services, token, history
│   ├── staff_routes.py         # /staff/dashboard, call-next, complete, skip
│   ├── admin_routes.py         # /admin/dashboard, users, staff, services, analytics
│   └── api_routes.py           # /api/queue/stream, /api/token/stream, /api/notifications
│
├── firebase/                   # Cloud Database Integration
│   ├── firebase_config.py      # Firebase Admin SDK & client initialization
│   └── firestore_service.py    # Firestore queries, filters & persistent engine
│
├── templates/                  # Jinja2 HTML Templates
│   ├── base.html               # Core layout, navbar, notification bell, audio chime
│   ├── index.html              # Modern landing page
│   ├── login.html              # Sign in with quick-fill demo buttons
│   ├── register.html           # Student self-registration
│   ├── 404.html, 403.html, 500.html # Error pages
│   ├── student/                # Student portal templates
│   │   ├── dashboard.html      # Active ticket hero & service cards
│   │   ├── services.html       # Service catalog with wait metrics
│   │   ├── token.html          # High-contrast live token ticket
│   │   ├── queue_status.html   # College-wide queue overview
│   │   └── history.html        # Student token history
│   ├── staff/                  # Staff portal templates
│   │   └── dashboard.html      # Counter control board & FIFO queue table
│   └── admin/                  # Administrator portal templates
│       ├── dashboard.html      # Executive overview
│       ├── users.html          # User directory & status toggles
│       ├── staff.html          # Staff allocations & registration
│       ├── services.html       # Department service configuration
│       ├── tokens.html         # Audit ledger
│       └── analytics.html      # Chart.js visualizations
│
├── static/                     # Static Assets
│   ├── css/style.css           # Glassmorphism design system & ticket styles
│   └── js/
│       ├── main.js             # Global utilities & Bootstrap tooltips
│       ├── notifications.js    # Web Audio chime alert & badge sync
│       ├── queue.js            # Real-time SSE / polling queue sync
│       ├── student.js          # Student portal filters & modal controls
│       ├── staff.js            # Staff queue activity listener
│       └── admin.js            # Chart.js analytics controller
│
└── tests/                      # Automated Test Suite
    ├── conftest.py             # Pytest database isolation fixture
    ├── test_auth.py            # Authentication & role security tests
    ├── test_token.py           # Token sequencing & duplicate prevention
    ├── test_queue.py           # FIFO processing, pause/resume, skip
    ├── test_prediction.py      # Deterministic prediction tests
    ├── test_integration_flow.py# Full 4-student end-to-end lifecycle test
    └── test_routes.py          # HTTP endpoints & access control tests
```

---

## 4. Default Campus Services & Seed Data

The application pre-populates standard services upon first launch:

| Service Code | Service Name | Counter | Baseline Service Time |
| :---: | :--- | :---: | :---: |
| **A** | Accounts / Fee Payment | Counter 1 | 5.0 mins |
| **E** | Examination Section | Counter 2 | 6.0 mins |
| **C** | Certificate Section | Counter 3 | 4.0 mins |
| **O** | College Office | Counter 4 | 5.5 mins |

### Pre-Configured Accounts (for Academic Testing)

| Role | Email Address | Password | Permissions |
| :--- | :--- | :--- | :--- |
| **Student** | `student@college.edu` | `Student@123` | Generate tokens, view live queue, cancel token |
| **Staff** | `staff.accounts@college.edu` | `Staff@123` | Manage Accounts counter, call next, complete |
| **Staff** | `staff.exam@college.edu` | `Staff@123` | Manage Exam counter, call next, complete |
| **Admin** | `admin@college.edu` | `Admin@123` | Full system command, user management, analytics |

*(Quick-fill buttons are provided on the login page for convenience during evaluation).*

---

## 5. Waiting Time Prediction Engine

The wait-time estimation engine uses empirical, deterministic calculations rather than arbitrary timers:

$$\text{Estimated Waiting Time (mins)} = \frac{\text{People Ahead in Queue} \times \text{Average Service Duration}}{\text{Active Service Counters}}$$

$$\text{Approximate Turn Timestamp (IST)} = \text{Current Time (IST)} + \text{Estimated Waiting Time}$$

1. **Dynamic Historical Learning:** Whenever staff completes a token, the duration between `service_started_at` and `completed_at` is recorded in Firestore. The service's average duration adapts dynamically.
2. **Current Token Progress Adjustment:** If a token is actively being served, elapsed time is deducted from the first waiting person's wait estimate.
3. **Counter Scaling:** Multiple open counters divide the waiting load proportionally.
4. **Machine Learning Extensibility:** The prediction engine is encapsulated in `services/prediction_service.py` with clean input/output signatures, allowing future drop-in replacement with Random Forest or XGBoost models without altering route controllers.

---

## 6. Real-Time Architecture

The system features dual-channel real-time synchronization:
1. **Server-Sent Events (SSE):** Long-lived HTTP stream endpoints (`/api/token/<token_id>/stream` and `/api/queue/stream/<service_id>`) powered by an internal event bus. Changes committed by counter staff propagate to waiting students in under 200ms.
2. **Fallback Polling:** Automatic fallback polling ensures zero disconnections across various firewall and proxy configurations.
3. **Web Audio Chime Alerts:** Synthesizes a melodic chime alert via the browser Web Audio API when a student's token is called.

---

## 7. Local Installation & Setup

### Prerequisites
- Python 3.10 or higher
- Git

### Step 1: Clone the Repository
```bash
git clone <repository_url>
cd "CCV Project"
```

### Step 2: Install Dependencies
```bash
pip install -r requirements.txt
```

### Step 3: Configure Environment
Copy `.env.example` to `.env`:
```bash
cp .env.example .env
```
The default `.env` includes local storage mode enabled (`USE_LOCAL_FIRESTORE_STORAGE=true`), allowing complete execution without external cloud keys.

### Step 4: Run the Application
```bash
python app.py
```
Open [http://localhost:5000](http://localhost:5000) in your web browser.

---

## 8. Connecting to Google Cloud Firebase (Optional Production Setup)

To connect directly to a live Google Cloud Firebase project:
1. Go to the [Firebase Console](https://console.firebase.google.com/) and create a project.
2. Under **Project Settings > Service accounts**, click **Generate new private key**.
3. Save the JSON file in the project root as `serviceAccountKey.json`.
4. Update `.env`:
   ```ini
   USE_LOCAL_FIRESTORE_STORAGE=false
   FIREBASE_SERVICE_ACCOUNT_KEY=serviceAccountKey.json
   FIREBASE_PROJECT_ID=your-project-id
   ```
5. Deploy `firestore.rules` via the Firebase CLI:
   ```bash
   firebase deploy --only firestore:rules
   ```

---

## 9. Running Automated Tests

Run the complete test suite:
```bash
python -m pytest tests/ -v
```

All 19 tests will execute and validate:
- Student self-registration and administrator privilege protection
- Password hashing and deactivated account rejection
- Sequential token numbering (`A001`, `A002`) and duplicate token prevention
- FIFO queue transitions (`WAITING` $\rightarrow$ `CALLED` $\rightarrow$ `SERVING` $\rightarrow$ `COMPLETED`)
- Queue pause/resume and skip handling
- Deterministic wait time estimation
- 4-student end-to-end integration workflow
- Protected route authentication decorators and API responses

---

## 10. Demonstration Walkthrough (Two-Browser Evaluation)

To observe real-time queue synchronization:

1. **Window 1 (Student):**
   - Open an incognito browser window at `http://localhost:5000/login`.
   - Click **Quick-fill Student** (`student@college.edu`) and sign in.
   - Go to **Services** and click **Generate Token** under *Accounts / Fee Payment*.
   - You will see your token screen with token `A001` (or next in line), with real-time status `WAITING`.

2. **Window 2 (Staff):**
   - In a normal browser window, go to `http://localhost:5000/login`.
   - Click **Quick-fill Staff** (`staff.accounts@college.edu`) and sign in.
   - The staff dashboard will display the waiting token in the FIFO queue table.
   - Click **Call Next Token**.

3. **Verify Synchronization:**
   - **Instantly and without refreshing**, Window 1 (Student) will play an audio chime, display the yellow banner *YOUR TOKEN HAS BEEN CALLED! PLEASE PROCEED TO COUNTER 1!*, and update the status badge to `CALLED`.
   - In Window 2, click **Start Service**, then **Complete Service**.
   - Window 1 automatically updates to `COMPLETED` and prompts the student.

---

## 11. Production Deployment

This Flask application is WSGI-compliant and deployment-ready for Gunicorn, Docker, Google Cloud Run, AWS Elastic Beanstalk, or Heroku.

### Running with Gunicorn:
```bash
pip install gunicorn
gunicorn -w 4 -b 0.0.0.0:5000 "app:create_app('production')"
```

---

## 12. License & Academic Submission

Developed for academic demonstration and campus deployment as an integrated Cloud-Based Smart Queue Management and Waiting Time Prediction System.
#   S m a r t Q u e u e M a n a g e m e n t S y s t e m  
 