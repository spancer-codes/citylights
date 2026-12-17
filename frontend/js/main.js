
import { setupNavigation, navigate } from "./navigation.js";
import { setupQuoteCustomerReuse, setupInvoiceCustomerReuse } from "./customers.js";
import { addRow, addChargeRow } from "./form.js";
import { previewQuote, saveQuote } from "./quotes.js";
import { submitInvoice } from "./invoices.js";
import { fetchHistory } from "./history.js";
import { setupPdfModal } from "./pdf.js";

import { initExpenseModal } from "./expenseModal.js";
import { setRequestStatus } from "./utils.js";


// =====================================
// LOAD EXPENSE MODAL
// =====================================

async function loadExpenseModal() {

    const container = document.getElementById("expenseModalContainer");
    const invoiceBtn = document.getElementById("invoiceBtn");

    if (!container) {
        console.error("Expense modal container not found in index.html");
        return false;
    }

    // Prevent invoice generation until modal is ready
    if (invoiceBtn) {
        invoiceBtn.disabled = true;
    }

    try {

        const response = await fetch("/static/html/expense_modal.html");

        if (!response.ok) {
            throw new Error(`Failed to load modal: ${response.status}`);
        }

        const html = await response.text();

        // Insert modal HTML into the main page
        container.innerHTML = html;

        if (!initExpenseModal()) {
            throw new Error("Expense modal could not be initialized.");
        }

        console.log("Expense modal successfully loaded and initialized.");

        return true;

    } catch (error) {

        console.error("Expense modal loading failed:", error);

        return false;

    }

}


// =====================================
// FORM BUTTONS
// =====================================

function setupFormButtons() {

    document.getElementById("addItemBtn")
        .addEventListener("click", () => addRow());

    document.getElementById("addChargeBtn")
        .addEventListener("click", () => addChargeRow());

    const discountInfoBtn = document.getElementById("chargeDiscountInfoBtn");
    const discountInfo = document.getElementById("chargeDiscountInfo");
    discountInfoBtn.addEventListener("click", () => {
        const isExpanded = discountInfoBtn.getAttribute("aria-expanded") === "true";
        discountInfoBtn.setAttribute("aria-expanded", String(!isExpanded));
        discountInfo.hidden = isExpanded;
    });

    document.getElementById("invoiceBtn")
        .addEventListener("click", submitInvoice);

    document.getElementById("previewQuoteBtn")
        .addEventListener("click", previewQuote);

    document.getElementById("saveQuoteBtn")
        .addEventListener("click", saveQuote);

}


// =====================================
// HISTORY BUTTONS
// =====================================

function setupHistoryButtons() {
    const filterPanel = document.getElementById("historyFilters");
    const applyButton = document.getElementById("applyHistoryFilters");
    const clearButton = document.getElementById("clearHistoryFilters");
    const searchInput = document.getElementById("searchInput");
    if (!filterPanel || !applyButton || !clearButton) return;

    applyButton.addEventListener("click", () => {
        fetchHistory();
    });

    filterPanel.addEventListener("keydown", event => {
        if (event.key !== "Enter" || !event.target.matches("input")) return;
        event.preventDefault();
        fetchHistory();
    });

    clearButton.addEventListener("click", () => {
        searchInput.value = "";
        document.getElementById("startDate").value = "";
        document.getElementById("endDate").value = "";
        fetchHistory();
    });
}


// =====================================
// INITIALIZE APPLICATION
// =====================================

async function initializeApp() {

    // 1. Load and initialize expense modal first
    const expenseModalReady = await loadExpenseModal();

    // 2. Initialize application navigation
    setupNavigation();

    // 3. Initialize customer reuse
    setupQuoteCustomerReuse();
    setupInvoiceCustomerReuse();

    // 4. Initialize form buttons
    setupFormButtons();

    // 5. Initialize history
    setupHistoryButtons();

    // 6. Initialize PDF modal
    setupPdfModal();

    // 7. Open the dashboard when the application starts
    navigate("dashboard", document.querySelector('.nav-link[data-mode="dashboard"]'));

    // 8. Enable invoice generation only if modal is ready
    const invoiceBtn = document.getElementById("invoiceBtn");

    if (invoiceBtn) {
        invoiceBtn.disabled = !expenseModalReady;
    }

    if (!expenseModalReady) {
        setRequestStatus(
            "Expense logging could not be loaded. Invoice creation is unavailable. Refresh the page to try again.",
            "error"
        );
    }

    console.log("Application initialization completed.");

}

document.addEventListener("DOMContentLoaded", initializeApp);
