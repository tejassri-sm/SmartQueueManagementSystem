/**
 * Notifications Management & Web Audio Chime Alerts
 */

class NotificationManager {
    constructor() {
        this.badgeEl = document.getElementById("notif-badge-count");
        this.listEl = document.getElementById("notif-items-container");
        this.readAllBtn = document.getElementById("notif-mark-all-btn");
        this.unreadCount = 0;
        this.pollInterval = 6000; // 6s poll
        this.audioCtx = null;

        this.init();
    }

    init() {
        if (!this.badgeEl || !this.listEl) return;

        this.fetchNotifications();
        setInterval(() => this.fetchNotifications(), this.pollInterval);

        if (this.readAllBtn) {
            this.readAllBtn.addEventListener("click", (e) => {
                e.preventDefault();
                this.markAllAsRead();
            });
        }

        // Request browser notification permission if available
        if ("Notification" in window && Notification.permission === "default") {
            window.addEventListener("click", () => {
                Notification.requestPermission();
            }, { once: true });
        }
    }

    playChime() {
        try {
            const AudioContext = window.AudioContext || window.webkitAudioContext;
            if (!AudioContext) return;
            if (!this.audioCtx) this.audioCtx = new AudioContext();

            if (this.audioCtx.state === "suspended") {
                this.audioCtx.resume();
            }

            const now = this.audioCtx.currentTime;
            const osc = this.audioCtx.createOscillator();
            const gain = this.audioCtx.createGain();

            osc.type = "sine";
            // Melodic two-tone chime
            osc.frequency.setValueAtTime(587.33, now); // D5
            osc.frequency.setValueAtTime(880.00, now + 0.15); // A5

            gain.gain.setValueAtTime(0, now);
            gain.gain.linearRampToValueAtTime(0.3, now + 0.05);
            gain.gain.exponentialRampToValueAtTime(0.001, now + 0.7);

            osc.connect(gain);
            gain.connect(this.audioCtx.destination);

            osc.start(now);
            osc.stop(now + 0.7);
        } catch (e) {
            console.debug("Audio playback error:", e);
        }
    }

    async fetchNotifications() {
        try {
            const res = await fetch("/api/notifications");
            if (!res.ok) return;
            const data = await res.json();

            if (data.success) {
                // If unread count increased, play chime & show browser notification
                if (data.unread_count > this.unreadCount) {
                    this.playChime();
                    const latest = data.notifications && data.notifications[0];
                    if (latest && "Notification" in window && Notification.permission === "granted") {
                        new Notification("Queue Alert", {
                            body: latest.message,
                            icon: "/static/images/logo.png"
                        });
                    }
                }

                this.unreadCount = data.unread_count;
                this.updateUI(data.notifications, data.unread_count);
            }
        } catch (err) {
            console.debug("Notification sync error:", err);
        }
    }

    updateUI(notifications, unreadCount) {
        if (!this.badgeEl || !this.listEl) return;

        if (unreadCount > 0) {
            this.badgeEl.textContent = unreadCount > 9 ? "9+" : unreadCount;
            this.badgeEl.classList.remove("d-none");
        } else {
            this.badgeEl.classList.add("d-none");
        }

        if (!notifications || notifications.length === 0) {
            this.listEl.innerHTML = `
                <div class="p-3 text-center text-muted small">
                    <i class="bi bi-bell-slash me-1"></i> No notifications yet.
                </div>
            `;
            return;
        }

        let html = "";
        notifications.forEach((n) => {
            const isUnread = !n.is_read;
            const timeAgo = this.formatTimeAgo(n.created_at);
            const icon = this.getNotifIcon(n.type);

            html += `
                <div class="notification-item ${isUnread ? 'unread' : ''}" onclick="window.notificationManager.markSingleRead('${n.id}', '${n.link || '#'}')">
                    <div class="d-flex align-items-start gap-2">
                        <div class="mt-1">${icon}</div>
                        <div class="flex-grow-1">
                            <div class="small ${isUnread ? 'fw-bold text-dark' : 'text-secondary'}">${n.message}</div>
                            <div class="text-muted" style="font-size: 0.75rem;">${timeAgo}</div>
                        </div>
                    </div>
                </div>
            `;
        });

        this.listEl.innerHTML = html;
    }

    getNotifIcon(type) {
        switch (type) {
            case "CALLED":
            case "RECALL":
                return '<span class="text-warning"><i class="bi bi-megaphone-fill"></i></span>';
            case "SERVING":
            case "COMPLETED":
                return '<span class="text-success"><i class="bi bi-check-circle-fill"></i></span>';
            case "PAUSED":
            case "SKIPPED":
            case "CANCELLED":
                return '<span class="text-danger"><i class="bi bi-exclamation-triangle-fill"></i></span>';
            case "APPROACHING_3":
            case "APPROACHING_1":
                return '<span class="text-primary"><i class="bi bi-bell-fill"></i></span>';
            default:
                return '<span class="text-info"><i class="bi bi-info-circle-fill"></i></span>';
        }
    }

    formatTimeAgo(isoString) {
        if (!isoString) return "";
        try {
            const date = new Date(isoString);
            const sec = Math.floor((new Date() - date) / 1000);
            if (sec < 60) return "Just now";
            if (sec < 3600) return `${Math.floor(sec / 60)}m ago`;
            if (sec < 86400) return `${Math.floor(sec / 3600)}h ago`;
            return date.toLocaleDateString();
        } catch (e) {
            return "";
        }
    }

    async markSingleRead(notifId, link) {
        try {
            await fetch(`/api/notifications/${notifId}/read`, { method: "POST" });
        } catch (e) {}
        if (link && link !== "#") {
            window.location.href = link;
        } else {
            this.fetchNotifications();
        }
    }

    async markAllAsRead() {
        try {
            const res = await fetch("/api/notifications/read-all", { method: "POST" });
            if (res.ok) {
                this.fetchNotifications();
            }
        } catch (e) {
            console.debug("Failed to mark all read:", e);
        }
    }
}

document.addEventListener("DOMContentLoaded", () => {
    window.notificationManager = new NotificationManager();
});
