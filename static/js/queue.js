/**
 * Real-time Queue and Token Synchronization Engine
 * Uses Server-Sent Events (SSE) with automatic fallback to high-frequency polling.
 */

class TokenTracker {
    constructor(tokenId) {
        this.tokenId = tokenId;
        this.eventSource = null;
        this.pollTimer = null;
        this.init();
    }

    init() {
        if (!this.tokenId) return;

        // Try SSE first
        if (window.EventSource) {
            this.connectSSE();
        } else {
            this.startPolling();
        }
    }

    connectSSE() {
        try {
            this.eventSource = new EventSource(`/api/token/${this.tokenId}/stream`);

            this.eventSource.addEventListener("init", (e) => {
                const data = JSON.parse(e.data);
                if (data.token) this.updateDOM(data.token);
            });

            this.eventSource.addEventListener("update", (e) => {
                const data = JSON.parse(e.data);
                if (data.token) this.updateDOM(data.token);
            });

            this.eventSource.onerror = (err) => {
                console.debug("SSE disconnected, switching to fallback poll", err);
                if (this.eventSource) {
                    this.eventSource.close();
                    this.eventSource = null;
                }
                this.startPolling();
            };
        } catch (e) {
            this.startPolling();
        }
    }

    startPolling() {
        if (this.pollTimer) return;
        this.fetchStatus();
        this.pollTimer = setInterval(() => this.fetchStatus(), 3000);
    }

    async fetchStatus() {
        try {
            const res = await fetch(`/api/token/${this.tokenId}`);
            if (!res.ok) return;
            const data = await res.json();
            if (data.success && data.token) {
                this.updateDOM(data.token, data.current_token_number);
            }
        } catch (err) {
            console.debug("Polling error:", err);
        }
    }

    updateDOM(token, currentServingToken) {
        // Status Badge
        const badgeEl = document.getElementById("token-status-badge");
        if (badgeEl) {
            badgeEl.textContent = token.status;
            badgeEl.className = "badge fs-6 px-3 py-2 " + this.getStatusBadgeClass(token.status);
        }

        // People Ahead
        const peopleAheadEl = document.getElementById("token-people-ahead");
        if (peopleAheadEl) {
            peopleAheadEl.textContent = token.people_ahead !== undefined ? token.people_ahead : "0";
        }

        // Queue Position
        const queuePosEl = document.getElementById("token-queue-position");
        if (queuePosEl) {
            queuePosEl.textContent = token.queue_position ? `#${token.queue_position}` : "—";
        }

        // Estimated Wait
        const estWaitEl = document.getElementById("token-estimated-wait");
        if (estWaitEl) {
            estWaitEl.textContent = token.status === "WAITING" ? `${token.estimated_wait} mins` : "Now";
        }

        // Approximate Turn Time
        const approxTurnEl = document.getElementById("token-approximate-turn");
        if (approxTurnEl) {
            approxTurnEl.textContent = token.approximate_turn || "Now";
        }

        // Currently Serving Token
        const currServingEl = document.getElementById("token-currently-serving");
        if (currServingEl && currentServingToken) {
            currServingEl.textContent = currentServingToken;
        }

        // Counter Assigned
        const counterEl = document.getElementById("token-counter-assigned");
        if (counterEl && token.counter) {
            counterEl.textContent = token.counter;
        }

        // Called Callout Banner
        const calledBanner = document.getElementById("token-called-banner");
        if (calledBanner) {
            if (token.status === "CALLED") {
                calledBanner.classList.remove("d-none");
                if (window.notificationManager) {
                    window.notificationManager.playChime();
                }
            } else {
                calledBanner.classList.add("d-none");
            }
        }

        // Disable cancel button if no longer active
        const cancelBtn = document.getElementById("cancel-token-btn");
        if (cancelBtn) {
            if (!["WAITING", "CALLED", "SERVING"].includes(token.status)) {
                cancelBtn.classList.add("disabled");
                cancelBtn.setAttribute("disabled", "true");
            }
        }
    }

    getStatusBadgeClass(status) {
        const classes = {
            "WAITING": "badge-status-waiting",
            "CALLED": "badge-status-called",
            "SERVING": "badge-status-serving",
            "COMPLETED": "badge-status-completed",
            "SKIPPED": "badge-status-skipped",
            "CANCELLED": "badge-status-cancelled"
        };
        return classes[status] || "bg-secondary text-white";
    }
}

// Auto-initialize when token tracker element is present
document.addEventListener("DOMContentLoaded", () => {
    const trackerContainer = document.getElementById("active-token-tracker");
    if (trackerContainer && trackerContainer.dataset.tokenId) {
        window.activeTokenTracker = new TokenTracker(trackerContainer.dataset.tokenId);
    }
});
