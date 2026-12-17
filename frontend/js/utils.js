// utils.js
// Pure helper functions: formatting, escaping, and small data accessors.
// Nothing here touches event listeners or app state.

export function escapeHtml(value) {
    return String(value ?? "")
        .replace(/&/g,  "&amp;")
        .replace(/</g,  "&lt;")
        .replace(/>/g,  "&gt;")
        .replace(/"/g,  "&quot;")
        .replace(/'/g,  "&#039;");
}

export function toCamelCase(value) {
    return mapKeys(value, key =>
        key.replace(/_([a-z])/g, (_, letter) => letter.toUpperCase())
    );
}

export function toSnakeCase(value) {
    return mapKeys(value, key =>
        key.replace(/[A-Z]/g, letter => `_${letter.toLowerCase()}`)
    );
}

function mapKeys(value, mapper) {
    if (Array.isArray(value)) return value.map(item => mapKeys(item, mapper));
    if (!value || typeof value !== "object") return value;

    return Object.fromEntries(
        Object.entries(value).map(([key, child]) => [
            mapper(key),
            mapKeys(child, mapper)
        ])
    );
}

export function setRequestStatus(message = "", type = "info") {
    const el = document.getElementById("requestStatus");
    if (!el) return;
    if (!message) {
        el.className   = "status-box";
        el.textContent = "";
        return;
    }
    el.className   = `status-box ${type}`;
    el.textContent = message;
}

export function setButtonLoading(button, loadingText, isLoading) {
    if (!button) return;
    if (isLoading) {
        if (!button.dataset.originalText) {
            button.dataset.originalText = button.innerText;
        }
        button.innerText = loadingText;
        button.disabled  = true;
    } else {
        button.innerText = button.dataset.originalText || button.innerText;
        button.disabled  = false;
    }
}

export function getQuotePdfPath(q)    { return q.cachedPdfPath || q.clientQuotePdf || ""; }
export function getInvoicePdfPath(inv) { return inv.finalPdfPath || inv.clientInvoicePdf || inv.invoice || ""; }
export function getQuoteNumber(q)      { return q.clientQuoteNumber || q.quoteNumber || "-"; }
export function getInvoiceNumber(inv)  { return inv.invoiceNumber || inv.clientInvoiceNumber || "-"; }

export function getQuoteTotalAmount(q) {
    const direct = Number(q.totalAmount);
    if (!Number.isNaN(direct) && direct > 0) return direct;
    try {
        const payload = typeof q.quoteData === "string" ? JSON.parse(q.quoteData) : q.quoteData;
        const total   = Number(payload?.total);
        if (!Number.isNaN(total)) return total;
    } catch (e) {
        // quoteData wasn't valid JSON or didn't have a usable total — fall through to 0
    }
    return 0;
}

export function formatMoney(amount) {
    return Number(amount || 0).toFixed(2);
}
