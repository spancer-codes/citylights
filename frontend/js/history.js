import {
    searchApi,
    quoteHistoryApi,
    invoiceHistoryApi
} from "./config.js";
import {
    escapeHtml,
    formatMoney,
    getQuoteNumber,
    getQuotePdfPath,
    getQuoteTotalAmount,
    getInvoiceNumber,
    getInvoicePdfPath,
    toCamelCase
} from "./utils.js";
import { previewPdf } from "./pdf.js";
import { convertQuoteToInvoice } from "./invoices.js";

let historyRequestId = 0;

export async function fetchHistory() {
    const start = document.getElementById("startDate").value;
    const end   = document.getElementById("endDate").value;
    const query = document.getElementById("searchInput").value.trim();

    if (start && end && start > end) {
        historyRequestId += 1;
        setHistoryStatus("The start date must be on or before the end date.", "error");
        document.getElementById("endDate").focus();
        return;
    }

    const requestId = ++historyRequestId;
    setHistoryStatus("Loading history…", "info");

    try {
        let quotes;
        let invoices;

        if (query) {
            const params = new URLSearchParams({ search: query });
            const response = await fetch(`${searchApi}?${params}`);
            if (!response.ok) throw new Error(`Search failed (${response.status}).`);

            const data = toCamelCase(await response.json());
            if (
                !data ||
                typeof data !== "object" ||
                Array.isArray(data) ||
                (data.quotes != null && !Array.isArray(data.quotes)) ||
                (data.invoices != null && !Array.isArray(data.invoices))
            ) {
                throw new Error("The search response could not be read.");
            }
            quotes = data.quotes || [];
            invoices = data.invoices || [];
        } else {
            const params = new URLSearchParams();
            if (start && end) {
                params.set("start_date", start);
                params.set("end_date", end);
            }
            const suffix = start && end ? `?${params.toString()}` : "";
            const [quotesResponse, invoicesResponse] = await Promise.all([
                fetch(`${quoteHistoryApi}${suffix}`),
                fetch(`${invoiceHistoryApi}${suffix}`)
            ]);

            if (!quotesResponse.ok || !invoicesResponse.ok) {
                throw new Error("History could not be loaded. Please try again.");
            }

            [quotes, invoices] = await Promise.all([
                quotesResponse.json().then(toCamelCase),
                invoicesResponse.json().then(toCamelCase)
            ]);
            if (!Array.isArray(quotes) || !Array.isArray(invoices)) {
                throw new Error("The history response could not be read.");
            }
        }

        if (start || end) {
            quotes = filterByDate(quotes, start, end);
            invoices = filterByDate(invoices, start, end);
        }

        if (requestId !== historyRequestId) return;
        renderQuotes(quotes);
        renderInvoices(invoices);
        setHistoryStatus(`Found ${quotes.length} ${quotes.length === 1 ? "quote" : "quotes"} and ${invoices.length} ${invoices.length === 1 ? "invoice" : "invoices"}.`, "success");
    } catch (error) {
        if (requestId !== historyRequestId) return;
        console.error("History request failed:", error);
        setHistoryStatus(
            error instanceof Error ? error.message : "History could not be loaded. Please try again.",
            "error"
        );
    }
}

function filterByDate(records, start, end) {
    return records.filter(record => {
        const date = String(record.clientDate || "").slice(0, 10);
        if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) return false;
        return (!start || date >= start) && (!end || date <= end);
    });
}

function setHistoryStatus(message, type) {
    const status = document.getElementById("historyStatus");
    if (!status) return;
    status.textContent = message;
    status.className = `history-status ${type}`;
    status.hidden = !message;
}

export function renderQuotes(quotes) {
    const tbody = document.querySelector("#historyQuotesTable tbody");
    tbody.innerHTML = "";

    if (!quotes || quotes.length === 0) {
        tbody.innerHTML = `<tr><td colspan="7" class="table-empty">No quotes match these filters.</td></tr>`;
        return;
    }

    quotes.forEach(q => {
        const num        = getQuoteNumber(q);
        const pdfPath    = getQuotePdfPath(q);
        const total      = getQuoteTotalAmount(q);
        const canConvert = (q.status || "").toLowerCase() !== "converted";

        const row = document.createElement("tr");

        row.innerHTML = `
            <td>${escapeHtml(num)}</td>
            <td>${escapeHtml(q.clientName || "-")}</td>
            <td>${escapeHtml(q.clientAddress || "-")}</td>
            <td>${formatRecordDate(q.clientDate)}</td>
            <td>${formatMoney(total)}</td>

            <td>
                ${pdfPath
                    ? `<button class="secondary"
                        data-action="preview-quote-pdf"
                        data-quote-id="${q.id}">
                        Preview
                       </button>`
                    : `<span class="muted-text">No PDF</span>`}
            </td>

            <td>
                ${canConvert
                    ? `<button class="primary"
                        data-action="convert-quote"
                        data-quote-id="${q.id}"
                        data-total="${total}"
                        data-number="${escapeHtml(num)}">
                        Convert to Invoice
                       </button>`
                    : `<span class="converted-label">Converted</span>`}
            </td>
        `;

        tbody.appendChild(row);
    });

    /* Preview Quotes */
    tbody.querySelectorAll('[data-action="preview-quote-pdf"]').forEach(btn => {
        btn.addEventListener("click", function () {
            const quoteId = this.dataset.quoteId;
            previewPdf(`/quote/preview/${quoteId}`);
        });
    });

    /* Convert Quote */
    tbody.querySelectorAll('[data-action="convert-quote"]').forEach(btn => {
        btn.addEventListener("click", function () {
            convertQuoteToInvoice(
                Number(this.dataset.quoteId),
                this.dataset.total,
                this.dataset.number,
                fetchHistory
            );
        });
    });
}

export function renderInvoices(invoices) {
    const tbody = document.querySelector("#historyInvoicesTable tbody");
    tbody.innerHTML = "";

    if (!invoices || invoices.length === 0) {
        tbody.innerHTML = `<tr><td colspan="5" class="table-empty">No invoices match these filters.</td></tr>`;
        return;
    }

    invoices.forEach(inv => {
        const num     = getInvoiceNumber(inv);
        const pdfPath = getInvoicePdfPath(inv);

        const row = document.createElement("tr");

        row.innerHTML = `
            <td>${escapeHtml(num)}</td>
            <td>${escapeHtml(inv.clientName || "-")}</td>
            <td>${escapeHtml(inv.clientAddress || "-")}</td>
            <td>${formatRecordDate(inv.clientDate)}</td>

            <td>
                ${pdfPath
                    ? `<button class="secondary"
                        data-action="preview-invoice-pdf"
                        data-invoice-id="${inv.id}">
                        Preview
                       </button>`
                    : `<span class="muted-text">No PDF</span>`}
            </td>
        `;

        tbody.appendChild(row);
    });

    /* Preview Invoices */
    tbody.querySelectorAll('[data-action="preview-invoice-pdf"]').forEach(btn => {
        btn.addEventListener("click", function () {
            const invoiceId = this.dataset.invoiceId;
            previewPdf(`/invoice/preview/${invoiceId}`);
        });
    });
}

function formatRecordDate(value) {
    if (!value) return "-";
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? "-" : date.toLocaleDateString();
}
