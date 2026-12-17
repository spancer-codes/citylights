import { dashboardApi, profitLossApi } from "./config.js";
import { toCamelCase } from "./utils.js";

const PERIODS = {
    week: { count: 12, label: "weeks" },
    month: { count: 12, label: "months" },
    quarter: { count: 8, label: "quarters" },
    year: { count: 5, label: "years" }
};

const currencyFormatter = new Intl.NumberFormat("en-ZW", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 2
});

const compactCurrencyFormatter = new Intl.NumberFormat("en-ZW", {
    style: "currency",
    currency: "USD",
    notation: "compact",
    maximumFractionDigits: 1
});

let profitLossRequestId = 0;

const profitLossTemplate = `
    <div class="profit-loss-tile">
        <div class="profit-loss-header">
            <div>
                <h3>Profit &amp; Loss</h3>
                <p id="profitLossSubtitle">Financial performance over the last 12 months</p>
            </div>
            <label class="profit-loss-period" for="profitLossPeriod">
                <span>Group by</span>
                <select id="profitLossPeriod" aria-label="Group profit chart by">
                    <option value="week">Week</option>
                    <option value="month" selected>Month</option>
                    <option value="quarter">Quarter</option>
                    <option value="year">Year</option>
                </select>
            </label>
        </div>

        <div class="profit-loss-grid">
            <div class="pl-card">
                <span>Total Revenue</span>
                <h2 id="plRevenue">--</h2>
            </div>
            <div class="pl-card">
                <span>Gross Profit</span>
                <h2 id="plGrossProfit">--</h2>
            </div>
            <div class="pl-card">
                <span>Operating Expenses</span>
                <h2 id="plExpenses">--</h2>
            </div>
            <div class="pl-card net-profit-card">
                <span>Net Profit</span>
                <h2 id="plNetProfit">--</h2>
                <small id="plProfitMargin">Profit Margin: --</small>
            </div>
        </div>

        <section class="profit-chart-panel" aria-labelledby="profitChartHeading">
            <div class="profit-chart-header">
                <div>
                    <h4 id="profitChartHeading">Net profit trend</h4>
                    <p id="profitChartRange">Last 12 months</p>
                </div>
                <span class="profit-chart-legend"><span aria-hidden="true"></span>Net profit</span>
            </div>
            <div id="profitChart" class="profit-chart" aria-live="polite" aria-busy="true">
                <p class="chart-state">Loading profit data...</p>
            </div>
        </section>
    </div>
`;

function initialiseProfitLossTile() {
    if (document.getElementById("profitLossTile")) return;

    const tile = document.createElement("section");
    tile.id = "profitLossTile";
    tile.setAttribute("aria-label", "Profit and loss summary");
    tile.innerHTML = profitLossTemplate;

    const dashboard = document.getElementById("dashboardView");
    if (dashboard) dashboard.appendChild(tile);

    document.getElementById("profitLossPeriod")
        ?.addEventListener("change", loadProfitLoss);
}

export async function loadDashboard() {
    initialiseProfitLossTile();

    try {
        const res = await fetch(dashboardApi);
        if (!res.ok) throw new Error(`Dashboard request failed (${res.status}).`);

        const data = toCamelCase(await res.json());
        document.getElementById("totalQuotes").innerText = data.totalQuotes ?? 0;
        document.getElementById("totalInvoices").innerText = data.totalInvoices ?? 0;
        document.getElementById("convertedQuotes").innerText = data.totalQuotesConverted ?? 0;

        const conversionRate = Number(data.conversionRate);
        document.getElementById("conversionRate").innerText =
            Number.isFinite(conversionRate) ? `${(conversionRate * 100).toFixed(2)}%` : "0%";
    } catch (error) {
        console.error("Dashboard summary error:", error);
    }

    await loadProfitLoss();
}

export async function loadProfitLoss() {
    const period = document.getElementById("profitLossPeriod")?.value || "month";
    const periodConfig = PERIODS[period] || PERIODS.month;
    const requestId = ++profitLossRequestId;
    const chart = document.getElementById("profitChart");
    if (!chart) return;

    chart.setAttribute("aria-busy", "true");
    chart.innerHTML = `<p class="chart-state">Loading profit data...</p>`;

    try {
        const buckets = buildBuckets(period, periodConfig.count, new Date());
        const results = await Promise.all(buckets.map(fetchProfitLossBucket));
        if (requestId !== profitLossRequestId) return;

        renderProfitLossSummary(results);
        renderProfitChart(results, period);

        const rangeText = `Last ${periodConfig.count} ${periodConfig.label}`;
        document.getElementById("profitLossSubtitle").textContent =
            `Financial performance over the ${rangeText.toLowerCase()}`;
        document.getElementById("profitChartRange").textContent = rangeText;
        chart.setAttribute("aria-busy", "false");
    } catch (error) {
        if (requestId !== profitLossRequestId) return;

        console.error("Profit & Loss error:", error);
        document.getElementById("plRevenue").textContent = "Unavailable";
        document.getElementById("plGrossProfit").textContent = "Unavailable";
        document.getElementById("plExpenses").textContent = "Unavailable";
        document.getElementById("plNetProfit").textContent = "Unavailable";
        document.getElementById("plProfitMargin").textContent = "Profit Margin: --";
        document.getElementById("profitLossSubtitle").textContent =
            "Could not load financial performance.";
        chart.innerHTML = `<p class="chart-state chart-error">Profit data could not be loaded. Please try again.</p>`;
        chart.setAttribute("aria-busy", "false");
    }
}

function buildBuckets(period, count, today) {
    const currentStart = getCurrentPeriodStart(period, today);
    const firstStart = addPeriods(currentStart, period, -(count - 1));

    return Array.from({ length: count }, (_, index) => {
        const start = addPeriods(firstStart, period, index);
        const end = addPeriods(start, period, 1);
        return {
            startDate: formatDate(start),
            endDate: formatDate(end),
            label: formatPeriodLabel(period, start)
        };
    });
}

function getCurrentPeriodStart(period, today) {
    const start = new Date(today.getFullYear(), today.getMonth(), today.getDate());

    if (period === "week") {
        const daysSinceMonday = (start.getDay() + 6) % 7;
        start.setDate(start.getDate() - daysSinceMonday);
    } else if (period === "month") {
        start.setDate(1);
    } else if (period === "quarter") {
        start.setMonth(Math.floor(start.getMonth() / 3) * 3, 1);
    } else {
        start.setMonth(0, 1);
    }

    return start;
}

function addPeriods(date, period, amount) {
    const result = new Date(date);
    if (period === "week") result.setDate(result.getDate() + amount * 7);
    else if (period === "month") result.setMonth(result.getMonth() + amount);
    else if (period === "quarter") result.setMonth(result.getMonth() + amount * 3);
    else result.setFullYear(result.getFullYear() + amount);
    return result;
}

function formatDate(date) {
    const year = date.getFullYear();
    const month = String(date.getMonth() + 1).padStart(2, "0");
    const day = String(date.getDate()).padStart(2, "0");
    return `${year}-${month}-${day}`;
}

function formatPeriodLabel(period, date) {
    if (period === "week") {
        return new Intl.DateTimeFormat("en-ZW", { month: "short", day: "numeric" }).format(date);
    }
    if (period === "month") {
        return new Intl.DateTimeFormat("en-ZW", { month: "short" }).format(date);
    }
    if (period === "quarter") {
        const quarter = Math.floor(date.getMonth() / 3) + 1;
        return `Q${quarter} '${String(date.getFullYear()).slice(-2)}`;
    }
    return String(date.getFullYear());
}

async function fetchProfitLossBucket(bucket) {
    const params = new URLSearchParams({
        start_date: bucket.startDate,
        end_date: bucket.endDate
    });
    const response = await fetch(`${profitLossApi}?${params}`);
    if (!response.ok) {
        throw new Error(`Profit & Loss request failed (${response.status}).`);
    }

    const data = toCamelCase(await response.json());
    return {
        ...bucket,
        revenue: readMetric(data.totalRevenue, "totalRevenue"),
        grossProfit: readMetric(data.grossProfit, "grossProfit"),
        expenses: readMetric(data.operatingExpenses, "operatingExpenses"),
        netProfit: readMetric(data.netProfit, "netProfit")
    };
}

function readMetric(value, name) {
    const metric = Number(value);
    if (!Number.isFinite(metric)) {
        throw new Error(`Profit & Loss response contained an invalid ${name}.`);
    }
    return metric;
}

function renderProfitLossSummary(buckets) {
    const totals = buckets.reduce((summary, bucket) => ({
        revenue: summary.revenue + bucket.revenue,
        grossProfit: summary.grossProfit + bucket.grossProfit,
        expenses: summary.expenses + bucket.expenses,
        netProfit: summary.netProfit + bucket.netProfit
    }), { revenue: 0, grossProfit: 0, expenses: 0, netProfit: 0 });

    document.getElementById("plRevenue").textContent = currencyFormatter.format(totals.revenue);
    document.getElementById("plGrossProfit").textContent = currencyFormatter.format(totals.grossProfit);
    document.getElementById("plExpenses").textContent = currencyFormatter.format(totals.expenses);
    document.getElementById("plNetProfit").textContent = currencyFormatter.format(totals.netProfit);

    const margin = totals.revenue
        ? (totals.netProfit / totals.revenue) * 100
        : 0;
    document.getElementById("plProfitMargin").textContent =
        `Profit Margin: ${margin.toFixed(2)}%`;
}

function renderProfitChart(buckets, period) {
    const chart = document.getElementById("profitChart");
    const width = 920;
    const height = 300;
    const margin = { top: 18, right: 20, bottom: 42, left: 78 };
    const plotWidth = width - margin.left - margin.right;
    const plotHeight = height - margin.top - margin.bottom;
    const profits = buckets.map(bucket => bucket.netProfit);
    let minValue = Math.min(0, ...profits);
    let maxValue = Math.max(0, ...profits);

    if (minValue === maxValue) {
        minValue = -1;
        maxValue = 1;
    } else {
        const padding = (maxValue - minValue) * 0.1;
        minValue -= padding;
        maxValue += padding;
    }

    const xFor = index => buckets.length === 1
        ? margin.left + plotWidth / 2
        : margin.left + (index * plotWidth) / (buckets.length - 1);
    const yFor = value => margin.top + ((maxValue - value) / (maxValue - minValue)) * plotHeight;
    const points = buckets.map((bucket, index) => ({
        ...bucket,
        x: xFor(index),
        y: yFor(bucket.netProfit)
    }));

    const grid = Array.from({ length: 5 }, (_, index) => {
        const value = maxValue - ((maxValue - minValue) * index) / 4;
        const y = yFor(value);
        return `
            <line x1="${margin.left}" y1="${y}" x2="${width - margin.right}" y2="${y}" class="chart-grid-line"></line>
            <text x="${margin.left - 10}" y="${y + 4}" text-anchor="end" class="chart-axis-label">${compactCurrencyFormatter.format(value)}</text>`;
    }).join("");

    const linePath = points.map((point, index) =>
        `${index === 0 ? "M" : "L"} ${point.x} ${point.y}`
    ).join(" ");

    const pointMarkup = points.map(point => `
        <circle cx="${point.x}" cy="${point.y}" r="4.5"
            class="${point.netProfit < 0 ? "chart-point-negative" : "chart-point-positive"}">
            <title>${point.label}: ${currencyFormatter.format(point.netProfit)}</title>
        </circle>`).join("");

    const labels = points.map(point => `
        <text x="${point.x}" y="${height - 12}" text-anchor="middle" class="chart-axis-label">${point.label}</text>`
    ).join("");

    chart.innerHTML = `
        <svg class="profit-chart-svg" viewBox="0 0 ${width} ${height}" role="img"
            aria-label="Net profit by ${period} for the selected date range">
            ${grid}
            <line x1="${margin.left}" y1="${yFor(0)}" x2="${width - margin.right}" y2="${yFor(0)}" class="chart-zero-line"></line>
            <path d="${linePath}" class="profit-chart-line"></path>
            ${pointMarkup}
            ${labels}
        </svg>`;
}
