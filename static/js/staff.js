/**
 * Staff Dashboard Real-Time Queue Monitor
 */

class StaffQueueBoard {
    constructor(serviceId) {
        this.serviceId = serviceId;
        this.eventSource = null;
        this.init();
    }

    init() {
        if (!this.serviceId) return;

        if (window.EventSource) {
            this.connectSSE();
        } else {
            // Polling fallback
            setInterval(() => this.checkQueueUpdate(), 4000);
        }
    }

    connectSSE() {
        try {
            this.eventSource = new EventSource(`/api/queue/stream/${this.serviceId}`);

            this.eventSource.addEventListener("update", (e) => {
                const event = JSON.parse(e.data);
                // When token or queue state updates, refresh data smoothly
                this.onQueueActivity(event);
            });

            this.eventSource.onerror = (e) => {
                console.debug("Staff SSE error, fallback to polling", e);
                if (this.eventSource) {
                    this.eventSource.close();
                    this.eventSource = null;
                }
                setInterval(() => this.checkQueueUpdate(), 4000);
            };
        } catch (err) {
            console.debug("SSE init failed:", err);
        }
    }

    async checkQueueUpdate() {
        try {
            const res = await fetch(`/api/queue/state/${this.serviceId}`);
            if (res.ok) {
                const data = await res.json();
                this.updateCounters(data);
            }
        } catch (e) {}
    }

    onQueueActivity(event) {
        // Auto-refresh the page smoothly or update elements to reflect newest queue list
        // A short debounce ensures batch operations settle cleanly
        if (this._debounceTimer) clearTimeout(this._debounceTimer);
        this._debounceTimer = setTimeout(() => {
            window.location.reload();
        }, 800);
    }

    updateCounters(data) {
        const waitingEl = document.getElementById("staff-waiting-count");
        if (waitingEl && data.waiting_count !== undefined) {
            waitingEl.textContent = data.waiting_count;
        }
    }
}

document.addEventListener("DOMContentLoaded", () => {
    const boardEl = document.getElementById("staff-queue-board");
    if (boardEl && boardEl.dataset.serviceId) {
        window.staffBoard = new StaffQueueBoard(boardEl.dataset.serviceId);
    }
});
