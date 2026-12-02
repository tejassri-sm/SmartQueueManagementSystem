# Smart Queue Management System

A web-based application designed to simplify college service management through digital tokens and queue tracking, reducing waiting time and improving service efficiency.

## 🎯 Objectives

- Minimize long queues in college service areas.
- Provide digital token generation.
- Enable students to track their queue status.
- Simplify queue management for staff and administrators.

## ✨ Key Features

- **Student Module:** Register, log in, request tokens and track queue status.
- **Staff Module:** Manage queues and update token status.
- **Admin Module:** Manage users, services and monitor queue activities.
- **Queue Management:** Digital tokens and queue status tracking.

## 🛠️ Technologies Used

- **Backend:** Python, Flask
- **Frontend:** HTML, CSS, JavaScript
- **Database:** Firebase Firestore
- **Tools:** Antigravity IDE, Git, GitHub

## 📁 Project Structure

```text
SmartQueueManagementSystem/
├── data_test/
├── firebase/
├── routes/
├── services/
├── static/
├── templates/
├── tests/
├── app.py
├── config.py
├── firestore.rules
├── requirements.txt
└── README.md
```

## ⚙️ Installation & Setup

1. Clone the repository:

```bash
git clone https://github.com/tejassri-sm/SmartQueueManagementSystem.git
```

2. Navigate to the project directory:

```bash
cd SmartQueueManagementSystem
```

3. Create and activate a virtual environment:

```bash
python -m venv venv
venv\Scripts\activate
```

4. Install dependencies:

```bash
pip install -r requirements.txt
```

5. Configure the required Firebase credentials and environment variables using `.env.example`.

6. Run the application:

```bash
python app.py
```

7. Open `http://127.0.0.1:5000/` in your browser.

## 🚀 Future Enhancements

- QR-code-based token generation.
- Queue analytics and reporting.
- Automated notifications.
- Improved waiting-time prediction.

## 👩‍💻 Developer

**Tejas Sri S M**

B.Tech – Information Technology

[GitHub Profile](https://github.com/tejassri-sm)

---

*Building smarter solutions for better campus experiences.*
