/* Dashboard de Flight Monitor: KPIs, grafico, ranking y explorador. */
"use strict";

const fmtUSD = (v) =>
    v == null ? "—" : new Intl.NumberFormat("es-AR", {
        style: "currency", currency: "USD", maximumFractionDigits: 0,
    }).format(v);

const fmtDuration = (minutes) => {
    if (!minutes) return "—";
    const h = Math.floor(minutes / 60);
    const m = minutes % 60;
    return `${h}h${String(m).padStart(2, "0")}`;
};

function showToast(message, isError = false) {
    const toastEl = document.getElementById("app-toast");
    document.getElementById("app-toast-body").textContent = message;
    toastEl.classList.toggle("text-bg-danger", isError);
    toastEl.classList.toggle("text-bg-success", !isError);
    bootstrap.Toast.getOrCreateInstance(toastEl, { delay: 4000 }).show();
}

async function fetchJSON(url) {
    const response = await fetch(url);
    if (!response.ok) throw new Error(`HTTP ${response.status} en ${url}`);
    return response.json();
}

/* ------------------------------------------------------------------ */
/* KPIs + grafico + catalogos de filtros                               */
/* ------------------------------------------------------------------ */
let priceChart = null;

async function loadStats() {
    const stats = await fetchJSON("/api/stats");

    document.getElementById("kpi-min-price").textContent = fmtUSD(stats.min_price);
    document.getElementById("kpi-avg-price").textContent = fmtUSD(stats.avg_price);
    document.getElementById("kpi-alerts").textContent = stats.active_alerts;
    document.getElementById("kpi-last-run").textContent = stats.last_run
        ? `Última corrida: ${stats.last_run.replace("T", " ")}`
        : "Sin corridas todavía";

    if (stats.best_offer) {
        const b = stats.best_offer;
        document.getElementById("kpi-best-offer").textContent = fmtUSD(Number(b.price));
        document.getElementById("kpi-best-detail").textContent =
            `${b.origin}→${b.destination} · score ${Number(b.score).toFixed(1)}`;
    }

    populateSelect("filter-provider", stats.providers);
    populateSelect("filter-airline", stats.airlines);
    renderChart(stats.price_history);
}

function populateSelect(id, values) {
    const select = document.getElementById(id);
    const current = select.value;
    while (select.options.length > 1) select.remove(1);
    for (const value of values) {
        const opt = document.createElement("option");
        opt.value = value;
        opt.textContent = value;
        select.appendChild(opt);
    }
    select.value = current;
}

function renderChart(history) {
    const byRoute = new Map();
    const dates = [...new Set(history.map((h) => h.date))].sort();
    for (const point of history) {
        if (!byRoute.has(point.route)) byRoute.set(point.route, new Map());
        byRoute.get(point.route).set(point.date, point.min_price);
    }

    const palette = ["#4e9af1", "#f1734e", "#4ef19a", "#f1e04e", "#b44ef1",
        "#f14e8b", "#4ef1e0", "#a3f14e", "#f1a34e", "#7a8cf1", "#f17a8c", "#8cf17a"];
    const datasets = [...byRoute.entries()].map(([route, points], i) => ({
        label: route,
        data: dates.map((d) => points.get(d) ?? null),
        borderColor: palette[i % palette.length],
        backgroundColor: palette[i % palette.length],
        spanGaps: true,
        tension: 0.25,
        pointRadius: 3,
    }));

    const ctx = document.getElementById("price-chart");
    if (priceChart) priceChart.destroy();
    priceChart = new Chart(ctx, {
        type: "line",
        data: { labels: dates, datasets },
        options: {
            responsive: true,
            interaction: { mode: "index", intersect: false },
            plugins: { legend: { labels: { boxWidth: 12 } } },
            scales: {
                y: { title: { display: true, text: "USD" }, grid: { color: "#232a38" } },
                x: { grid: { color: "#232a38" } },
            },
        },
    });
}

/* ------------------------------------------------------------------ */
/* Ranking del dia                                                     */
/* ------------------------------------------------------------------ */
async function loadBest() {
    const best = await fetchJSON("/api/best?limit=20");
    const tbody = document.querySelector("#best-table tbody");
    if (!best.length) {
        tbody.innerHTML = `<tr><td colspan="8" class="text-secondary">Sin datos todavía.</td></tr>`;
        return;
    }
    tbody.innerHTML = best.map((b) => `
        <tr>
            <td>${b.rank}</td>
            <td><span class="badge text-bg-${scoreColor(b.score)} badge-score">${Number(b.score).toFixed(1)}</span></td>
            <td>${b.origin} → ${b.destination}</td>
            <td>${b.departure_date} → ${b.return_date}</td>
            <td class="fw-bold">${fmtUSD(Number(b.price))}</td>
            <td>${escapeHtml(b.flight.airline)}</td>
            <td>${b.flight.stops}</td>
            <td><span class="badge text-bg-secondary">${escapeHtml(b.flight.provider)}</span></td>
        </tr>`).join("");
}

const scoreColor = (score) => (score >= 75 ? "success" : score >= 50 ? "warning" : "danger");

/* ------------------------------------------------------------------ */
/* Alertas                                                             */
/* ------------------------------------------------------------------ */
const ALERT_LABELS = {
    price_drop: ["Baja de precio", "info"],
    new_historical_min: ["Mínimo histórico", "success"],
    error_fare: ["Error fare", "danger"],
};

async function loadAlerts() {
    const alerts = await fetchJSON("/api/alerts?limit=10");
    const list = document.getElementById("alerts-list");
    if (!alerts.length) {
        list.innerHTML = `<li class="list-group-item text-secondary">Sin alertas todavía.</li>`;
        return;
    }
    list.innerHTML = alerts.map((a) => {
        const [label, color] = ALERT_LABELS[a.type] ?? [a.type, "secondary"];
        return `
        <li class="list-group-item">
            <span class="badge text-bg-${color} me-2">${label}</span>
            <span class="alert-item-time text-secondary float-end">${a.created_at.slice(0, 16).replace("T", " ")}</span>
            <div class="small mt-1">${escapeHtml(a.message)}</div>
        </li>`;
    }).join("");
}

/* ------------------------------------------------------------------ */
/* Explorador filtrable                                                */
/* ------------------------------------------------------------------ */
async function loadFlights() {
    const form = document.getElementById("filters-form");
    const params = new URLSearchParams();
    for (const [key, value] of new FormData(form)) {
        if (value) params.set(key, value);
    }
    params.set("limit", "200");
    const flights = await fetchJSON(`/api/search?${params.toString()}`);
    const tbody = document.querySelector("#flights-table tbody");
    if (!flights.length) {
        tbody.innerHTML = `<tr><td colspan="11" class="text-secondary">Sin resultados para esos filtros.</td></tr>`;
        return;
    }
    tbody.innerHTML = flights.map((f) => `
        <tr>
            <td>${f.origin} → ${f.destination}</td>
            <td>${f.departure_date}</td>
            <td>${f.return_date}</td>
            <td class="fw-bold">${fmtUSD(Number(f.price))}</td>
            <td>${escapeHtml(f.airline)}</td>
            <td>${f.stops}</td>
            <td>${fmtDuration(f.duration_minutes)}</td>
            <td>${escapeHtml(f.baggage)}</td>
            <td><span class="badge text-bg-secondary">${escapeHtml(f.provider)}</span></td>
            <td>${f.search_date}</td>
            <td>${f.booking_url ? `<a href="${encodeURI(f.booking_url)}" target="_blank" rel="noopener" class="btn btn-sm btn-outline-primary"><i class="bi bi-box-arrow-up-right"></i></a>` : ""}</td>
        </tr>`).join("");
}

function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text ?? "";
    return div.innerHTML;
}

/* ------------------------------------------------------------------ */
/* Ejecucion manual                                                    */
/* ------------------------------------------------------------------ */
async function runSearch() {
    const button = document.getElementById("btn-run-search");
    button.disabled = true;
    try {
        const response = await fetch("/api/search/run", { method: "POST" });
        const data = await response.json();
        showToast(data.message ?? "Búsqueda iniciada");
    } catch (err) {
        showToast(`No se pudo iniciar la búsqueda: ${err.message}`, true);
    } finally {
        setTimeout(() => { button.disabled = false; }, 5000);
    }
}

/* ------------------------------------------------------------------ */
document.addEventListener("DOMContentLoaded", () => {
    document.getElementById("btn-run-search").addEventListener("click", runSearch);
    document.getElementById("filters-form").addEventListener("submit", (e) => {
        e.preventDefault();
        loadFlights().catch((err) => showToast(err.message, true));
    });
    document.getElementById("filters-form").addEventListener("change", () => {
        loadFlights().catch((err) => showToast(err.message, true));
    });

    Promise.allSettled([loadStats(), loadBest(), loadAlerts(), loadFlights()])
        .then((results) => {
            const failed = results.filter((r) => r.status === "rejected");
            if (failed.length) showToast("Algunos paneles no cargaron", true);
        });
});
