// config.js
// Centralized API endpoint constants and static configuration.
// No mutable state lives here — see state.js for that.

export const quotePreviewApi       = "/quote/preview";
export const quoteSaveApi          = "/quote/create-quote";
export const invoiceApi            = "/create-invoice";
export const quoteCustomersApi     = "/customers/quotes";
export const invoiceCustomersApi   = "/customers/invoices";
export const quoteHistoryApi       = "/quote_db";
export const invoiceHistoryApi     = "/invoice_db";
export const searchApi             = "/search";
export const dashboardApi          = "/dashboard";
export const invoiceHistoryPreview = (id) => `/invoice/preview/${id}`;
export const quoteHistoryPreviewApi = (id) => `/quote/preview/${id}`;
export const expenseApi            = "/log-expenses";
export const profitLossApi         = "/dashboard/profit-loss";

export const modes = {
    receipt: { title: "Create Invoice" },
    quote:   { title: "Create Quote" }
};
