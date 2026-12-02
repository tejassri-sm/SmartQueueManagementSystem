/**
 * Admin Analytics & Interactive Charts (Powered by Chart.js)
 */

class AdminAnalytics {
    constructor() {
        this.charts = {};
        this.init();
    }

    init() {
        if (!document.getElementById("serviceDistributionChart")) return;
        this.renderAllCharts(window.initialChartData);
        this.setupFilterButtons();
    }

    setupFilterButtons() {
        const filterBtns = document.querySelectorAll(".analytics-filter-btn");
        filterBtns.forEach((btn) => {
            btn.addEventListener("click", async (e) => {
                e.preventDefault();
                filterBtns.forEach((b) => b.classList.remove("active"));
                btn.classList.add("active");

                const filter = btn.dataset.filter;
                await this.fetchFilteredData(filter);
            });
        });
    }

    async fetchFilteredData(filter) {
        try {
            const res = await fetch(`/api/analytics/data?filter=${filter}`);
            if (!res.ok) return;
            const json = await res.json();
            if (json.success && json.data) {
                this.updateAllCharts(json.data);
            }
        } catch (e) {
            console.error("Failed to load filtered analytics:", e);
        }
    }

    renderAllCharts(data) {
        if (!data) return;

        // 1. Service Distribution (Doughnut)
        const srvCtx = document.getElementById("serviceDistributionChart")?.getContext("2d");
        if (srvCtx) {
            this.charts.service = new Chart(srvCtx, {
                type: "doughnut",
                data: {
                    labels: data.service_distribution.labels,
                    datasets: [{
                        data: data.service_distribution.data,
                        backgroundColor: ["#4f46e5", "#0ea5e9", "#10b981", "#f59e0b", "#8b5cf6"],
                        borderWidth: 2,
                        borderColor: "#ffffff"
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: { legend: { position: "bottom" } }
                }
            });
        }

        // 2. Token Status Breakdown (Bar/Doughnut)
        const statusCtx = document.getElementById("statusDistributionChart")?.getContext("2d");
        if (statusCtx) {
            this.charts.status = new Chart(statusCtx, {
                type: "pie",
                data: {
                    labels: data.status_distribution.labels,
                    datasets: [{
                        data: data.status_distribution.data,
                        backgroundColor: ["#10b981", "#0ea5e9", "#f59e0b", "#64748b", "#ef4444"],
                        borderWidth: 2,
                        borderColor: "#ffffff"
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: { legend: { position: "bottom" } }
                }
            });
        }

        // 3. Peak Queue Hours (Bar)
        const peakCtx = document.getElementById("peakHoursChart")?.getContext("2d");
        if (peakCtx) {
            this.charts.peak = new Chart(peakCtx, {
                type: "bar",
                data: {
                    labels: data.peak_hours.labels,
                    datasets: [{
                        label: "Tokens Generated",
                        data: data.peak_hours.data,
                        backgroundColor: "rgba(79, 70, 229, 0.8)",
                        borderColor: "#4f46e5",
                        borderRadius: 6
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    scales: {
                        y: { beginAtZero: true, ticks: { precision: 0 } }
                    }
                }
            });
        }

        // 4. Service Wait vs Service Time (Grouped Bar)
        const perfCtx = document.getElementById("servicePerformanceChart")?.getContext("2d");
        if (perfCtx) {
            this.charts.perf = new Chart(perfCtx, {
                type: "bar",
                data: {
                    labels: data.service_performance.labels,
                    datasets: [
                        {
                            label: "Avg Wait Time (min)",
                            data: data.service_performance.avg_waits,
                            backgroundColor: "rgba(245, 158, 11, 0.85)",
                            borderRadius: 6
                        },
                        {
                            label: "Avg Service Time (min)",
                            data: data.service_performance.avg_services,
                            backgroundColor: "rgba(16, 185, 129, 0.85)",
                            borderRadius: 6
                        }
                    ]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    scales: {
                        y: { beginAtZero: true }
                    }
                }
            });
        }
    }

    updateAllCharts(data) {
        if (!data) return;

        if (this.charts.service) {
            this.charts.service.data.labels = data.service_distribution.labels;
            this.charts.service.data.datasets[0].data = data.service_distribution.data;
            this.charts.service.update();
        }

        if (this.charts.status) {
            this.charts.status.data.labels = data.status_distribution.labels;
            this.charts.status.data.datasets[0].data = data.status_distribution.data;
            this.charts.status.update();
        }

        if (this.charts.peak) {
            this.charts.peak.data.labels = data.peak_hours.labels;
            this.charts.peak.data.datasets[0].data = data.peak_hours.data;
            this.charts.peak.update();
        }

        if (this.charts.perf) {
            this.charts.perf.data.labels = data.service_performance.labels;
            this.charts.perf.data.datasets[0].data = data.service_performance.avg_waits;
            this.charts.perf.data.datasets[1].data = data.service_performance.avg_services;
            this.charts.perf.update();
        }
    }
}

document.addEventListener("DOMContentLoaded", () => {
    window.adminAnalytics = new AdminAnalytics();
});
