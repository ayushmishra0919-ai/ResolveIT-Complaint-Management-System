/* ResolveIT — Chart.js Analytics Loader (Live Database API) */

(function () {
  const FONT_FAMILY = "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif";

  async function fetchAnalytics(apiUrl) {
    const res = await fetch(apiUrl, { headers: { Accept: "application/json" } });
    if (!res.ok) {
      throw new Error(`Failed to fetch analytics (${res.status})`);
    }
    return res.json();
  }

  function renderCharts(data) {
    if (typeof Chart === "undefined") return;

    Chart.defaults.font.family = FONT_FAMILY;
    Chart.defaults.color = "#475569";

    // 1. Status Distribution Doughnut
    const statusCtx = document.getElementById("statusChart");
    if (statusCtx) {
      new Chart(statusCtx, {
        type: "doughnut",
        data: {
          labels: data.status_distribution.labels,
          datasets: [
            {
              data: data.status_distribution.values,
              backgroundColor: ["#f59e0b", "#0ea5e9", "#10b981", "#f43f5e"],
              borderWidth: 2,
              borderColor: "#ffffff",
              hoverOffset: 6,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          cutout: "66%",
          plugins: {
            legend: { position: "bottom", labels: { usePointStyle: true, padding: 16 } },
          },
        },
      });
    }

    // 2. Complaints by Category Bar Chart
    const categoryCtx = document.getElementById("categoryChart");
    if (categoryCtx) {
      new Chart(categoryCtx, {
        type: "bar",
        data: {
          labels: data.by_category.labels,
          datasets: [
            {
              label: "Complaints",
              data: data.by_category.values,
              backgroundColor: ["#4f46e5", "#f59e0b", "#0ea5e9", "#10b981", "#94a3b8"],
              borderRadius: 8,
              maxBarThickness: 44,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { display: false } },
          scales: {
            y: { beginAtZero: true, ticks: { precision: 0 }, grid: { color: "#f1f5f9" } },
            x: { grid: { display: false } },
          },
        },
      });
    }

    // 3. Complaints by Priority Polar/Doughnut or Bar Chart
    const priorityCtx = document.getElementById("priorityChart");
    if (priorityCtx) {
      new Chart(priorityCtx, {
        type: "bar",
        data: {
          labels: data.by_priority.labels,
          datasets: [
            {
              label: "Tickets",
              data: data.by_priority.values,
              backgroundColor: ["#64748b", "#f59e0b", "#ef4444"],
              borderRadius: 8,
              maxBarThickness: 48,
            },
          ],
        },
        options: {
          indexAxis: "y",
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { display: false } },
          scales: {
            x: { beginAtZero: true, ticks: { precision: 0 }, grid: { color: "#f1f5f9" } },
            y: { grid: { display: false } },
          },
        },
      });
    }

    // 4. Monthly Complaint Trends Line Chart
    const trendsCtx = document.getElementById("monthlyTrendChart");
    if (trendsCtx) {
      new Chart(trendsCtx, {
        type: "line",
        data: {
          labels: data.monthly_trends.labels,
          datasets: [
            {
              label: "Submitted",
              data: data.monthly_trends.submitted,
              borderColor: "#4f46e5",
              backgroundColor: "rgba(79, 70, 229, 0.12)",
              fill: true,
              tension: 0.35,
              pointRadius: 4,
              pointHoverRadius: 6,
            },
            {
              label: "Resolved",
              data: data.monthly_trends.resolved,
              borderColor: "#10b981",
              backgroundColor: "rgba(16, 185, 129, 0.1)",
              fill: true,
              tension: 0.35,
              pointRadius: 4,
              pointHoverRadius: 6,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          interaction: { mode: "index", intersect: false },
          plugins: {
            legend: { position: "top", align: "end", labels: { usePointStyle: true } },
          },
          scales: {
            y: { beginAtZero: true, ticks: { precision: 0 }, grid: { color: "#f1f5f9" } },
            x: { grid: { display: false } },
          },
        },
      });
    }
  }

  document.addEventListener("DOMContentLoaded", async () => {
    const root = document.querySelector("[data-analytics-url]");
    if (!root) return;
    const apiUrl = root.getAttribute("data-analytics-url");
    try {
      const payload = await fetchAnalytics(apiUrl);
      renderCharts(payload);
    } catch (err) {
      console.error("ResolveIT analytics error:", err);
    }
  });
})();
