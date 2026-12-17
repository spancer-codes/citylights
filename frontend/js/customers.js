import { state } from "./state.js";
import { quoteCustomersApi, invoiceCustomersApi } from "./config.js";
import { escapeHtml, toCamelCase } from "./utils.js";

let quoteCustomersLoaded = false;
let invoiceCustomersLoaded = false;
let selectedQuoteCustomer = null;
let selectedInvoiceCustomer = null;

export async function loadQuoteCustomers() {
    const list = document.getElementById("quoteCustomerList");
    renderCustomerMessage(list, "Loading saved customers…");

    try {
        const response = await fetch(quoteCustomersApi);
        if (!response.ok) throw new Error(`Customer request failed (${response.status}).`);

        const customers = toCamelCase(await response.json());
        if (!Array.isArray(customers)) throw new Error("The customer list response was invalid.");

        state.allQuoteCustomers = customers;
        quoteCustomersLoaded = true;
        filterQuoteCustomers(document.getElementById("quoteCustomerSearch").value);
        return true;
    } catch (error) {
        console.error("Error loading quote customers:", error);
        renderCustomerMessage(list, "Could not load saved quote customers.", "retry-quote-customers");
        return false;
    }
}

export function renderQuoteCustomerList(customers) {
    renderCustomerList(
        document.getElementById("quoteCustomerList"),
        customers,
        "quote",
        ["clientEmail", "email", "clientNumber", "phone", "clientPhone"],
        selectedQuoteCustomer
    );
}

export function fillQuoteCustomerFields(customer) {
    if (!customer) return;
    document.getElementById("clientName").value = customer.clientName || "";
    document.getElementById("clientAddress").value = customer.clientAddress || "";
    document.getElementById("clientEmail").value = customer.clientEmail || customer.email || "";
    document.getElementById("clientNumber").value =
        customer.clientNumber || customer.phone || customer.clientPhone || "";
    selectCustomer("quote", customer);
}

export function filterQuoteCustomers(searchTerm) {
    const term = searchTerm.trim().toLowerCase();
    state.filteredQuoteCustomers = !term
        ? [...state.allQuoteCustomers]
        : state.allQuoteCustomers.filter(customer =>
            [
                customer.clientName,
                customer.clientAddress,
                customer.clientEmail,
                customer.email,
                customer.clientNumber,
                customer.phone,
                customer.clientPhone
            ]
                .some(value => String(value || "").toLowerCase().includes(term))
        );
    renderQuoteCustomerList(state.filteredQuoteCustomers);
}

export function resetQuoteCustomerReuse() {
    resetCustomerReuse("quote");
    selectedQuoteCustomer = null;
}

export function setupQuoteCustomerReuse() {
    const toggle = document.getElementById("usePreviousQuoteCustomer");
    const picker = document.getElementById("quoteCustomerPicker");
    const search = document.getElementById("quoteCustomerSearch");
    const list = document.getElementById("quoteCustomerList");
    if (!toggle || !picker || !search || !list || toggle.dataset.bound === "true") return;

    toggle.addEventListener("change", async () => {
        if (!toggle.checked) {
            setPickerVisibility(picker, false);
            return;
        }

        setPickerVisibility(picker, true);
        if (!quoteCustomersLoaded) {
            await loadQuoteCustomers();
        } else {
            filterQuoteCustomers(search.value);
        }
        search.focus();
    });

    search.addEventListener("input", () => filterQuoteCustomers(search.value));
    list.addEventListener("click", event => {
        if (event.target.closest('[data-action="retry-quote-customers"]')) {
            loadQuoteCustomers();
            return;
        }

        const item = event.target.closest(".customer-item");
        if (item) fillQuoteCustomerFields(state.filteredQuoteCustomers[Number(item.dataset.index)]);
    });

    document.getElementById("changeQuoteCustomer").addEventListener("click", () => {
        openCustomerPicker("quote");
    });
    document.getElementById("clearQuoteCustomer").addEventListener("click", () => {
        clearCustomerSelection("quote", ["clientName", "clientAddress", "clientEmail", "clientNumber"]);
    });
    toggle.dataset.bound = "true";
}

export async function loadInvoiceCustomers() {
    const list = document.getElementById("invoiceCustomerList");
    renderCustomerMessage(list, "Loading saved customers…");

    try {
        const response = await fetch(invoiceCustomersApi);
        if (!response.ok) throw new Error(`Customer request failed (${response.status}).`);

        const customers = toCamelCase(await response.json());
        if (!Array.isArray(customers)) throw new Error("The customer list response was invalid.");

        state.allInvoiceCustomers = customers;
        invoiceCustomersLoaded = true;
        filterInvoiceCustomers(document.getElementById("invoiceCustomerSearch").value);
        return true;
    } catch (error) {
        console.error("Error loading invoice customers:", error);
        renderCustomerMessage(list, "Could not load saved invoice customers.", "retry-invoice-customers");
        return false;
    }
}

export function renderInvoiceCustomerList(customers) {
    renderCustomerList(
        document.getElementById("invoiceCustomerList"),
        customers,
        "invoice",
        ["clientEmail", "email", "clientNumber", "phone", "clientPhone"],
        selectedInvoiceCustomer
    );
}

export function fillInvoiceCustomerFields(customer) {
    if (!customer) return;
    document.getElementById("clientName").value = customer.clientName || "";
    document.getElementById("clientAddress").value = customer.clientAddress || "";
    document.getElementById("clientEmail").value = customer.clientEmail || customer.email || "";
    document.getElementById("clientNumber").value =
        customer.clientNumber || customer.phone || customer.clientPhone || "";
    document.getElementById("clientRate").value = customer.clientRate ?? "";
    selectCustomer("invoice", customer);
}

export function filterInvoiceCustomers(searchTerm) {
    const term = searchTerm.trim().toLowerCase();
    state.filteredInvoiceCustomers = !term
        ? [...state.allInvoiceCustomers]
        : state.allInvoiceCustomers.filter(customer =>
            [
                customer.clientName,
                customer.clientAddress,
                customer.clientEmail,
                customer.email,
                customer.clientNumber,
                customer.phone,
                customer.clientPhone
            ]
                .some(value => String(value || "").toLowerCase().includes(term))
        );
    renderInvoiceCustomerList(state.filteredInvoiceCustomers);
}

export function resetInvoiceCustomerReuse() {
    resetCustomerReuse("invoice");
    selectedInvoiceCustomer = null;
}

export function setupInvoiceCustomerReuse() {
    const toggle = document.getElementById("usePreviousInvoiceCustomer");
    const picker = document.getElementById("invoiceCustomerPicker");
    const search = document.getElementById("invoiceCustomerSearch");
    const list = document.getElementById("invoiceCustomerList");
    if (!toggle || !picker || !search || !list || toggle.dataset.bound === "true") return;

    toggle.addEventListener("change", async () => {
        if (!toggle.checked) {
            setPickerVisibility(picker, false);
            return;
        }

        setPickerVisibility(picker, true);
        if (!invoiceCustomersLoaded) {
            await loadInvoiceCustomers();
        } else {
            filterInvoiceCustomers(search.value);
        }
        search.focus();
    });

    search.addEventListener("input", () => filterInvoiceCustomers(search.value));
    list.addEventListener("click", event => {
        if (event.target.closest('[data-action="retry-invoice-customers"]')) {
            loadInvoiceCustomers();
            return;
        }

        const item = event.target.closest(".customer-item");
        if (item) fillInvoiceCustomerFields(state.filteredInvoiceCustomers[Number(item.dataset.index)]);
    });

    document.getElementById("changeInvoiceCustomer").addEventListener("click", () => {
        openCustomerPicker("invoice");
    });
    document.getElementById("clearInvoiceCustomer").addEventListener("click", () => {
        clearCustomerSelection("invoice", [
            "clientName",
            "clientAddress",
            "clientEmail",
            "clientNumber",
            "clientRate"
        ]);
    });
    toggle.dataset.bound = "true";
}

function renderCustomerList(list, customers, mode, detailField, selectedCustomer) {
    if (!list) return;

    const allCustomers = mode === "quote" ? state.allQuoteCustomers : state.allInvoiceCustomers;
    const countLabel = mode === "quote" ? "quote customers" : "invoice customers";
    if (!customers.length) {
        const message = allCustomers.length
            ? "No customers match your search. Try another name or address."
            : "No saved customers are available yet.";
        renderCustomerMessage(list, message);
        return;
    }

    list.innerHTML = customers.map((customer, index) => {
        const detailFields = Array.isArray(detailField) ? detailField : [detailField];
        const details = [...new Set([customer.clientAddress, ...detailFields.map(field => customer[field])]
            .filter(Boolean)
            .map(value => String(value).trim())
            .filter(Boolean))]
            .map(escapeHtml)
            .join(" · ");
        const selected = selectedCustomer === customer;

        return `
            <button type="button" class="customer-item${selected ? " selected" : ""}"
                data-index="${index}" aria-pressed="${selected}">
                <span class="customer-avatar" aria-hidden="true">${escapeHtml(getInitials(customer.clientName))}</span>
                <span class="customer-item-copy">
                    <span class="customer-name">${escapeHtml(customer.clientName || "Unnamed customer")}</span>
                    <span class="customer-meta">${details || "No additional contact details"}</span>
                </span>
                <span class="customer-select-label">${selected ? "Selected" : "Use details"}</span>
            </button>
        `;
    }).join("");

    list.setAttribute("aria-label", `${customers.length} ${countLabel}`);
}

function renderCustomerMessage(list, message, retryAction) {
    if (!list) return;

    list.innerHTML = `
        <div class="customer-empty">
            <span>${escapeHtml(message)}</span>
            ${retryAction ? `<button type="button" class="customer-retry" data-action="${retryAction}">Try again</button>` : ""}
        </div>
    `;
}

function selectCustomer(mode, customer) {
    const isQuote = mode === "quote";
    const selection = document.getElementById(`${mode}CustomerSelection`);
    const selectedName = document.getElementById(`${mode}CustomerSelectedName`);
    const picker = document.getElementById(`${mode}CustomerPicker`);
    const toggle = document.getElementById(isQuote ? "usePreviousQuoteCustomer" : "usePreviousInvoiceCustomer");
    const search = document.getElementById(`${mode}CustomerSearch`);

    if (isQuote) selectedQuoteCustomer = customer;
    else selectedInvoiceCustomer = customer;

    selectedName.textContent = customer.clientName || "Unnamed customer";
    selection.hidden = false;
    setPickerVisibility(picker, false);
    toggle.checked = false;
    search.value = "";

    const customers = isQuote ? state.filteredQuoteCustomers : state.filteredInvoiceCustomers;
    renderCustomerList(
        document.getElementById(`${mode}CustomerList`),
        customers,
        mode,
        ["clientEmail", "email", "clientNumber", "phone", "clientPhone"],
        customer
    );
}

function openCustomerPicker(mode) {
    const isQuote = mode === "quote";
    const toggle = document.getElementById(isQuote ? "usePreviousQuoteCustomer" : "usePreviousInvoiceCustomer");
    const picker = document.getElementById(`${mode}CustomerPicker`);
    const search = document.getElementById(`${mode}CustomerSearch`);
    toggle.checked = true;
    setPickerVisibility(picker, true);

    if (isQuote && quoteCustomersLoaded) filterQuoteCustomers(search.value);
    else if (!isQuote && invoiceCustomersLoaded) filterInvoiceCustomers(search.value);
    else if (isQuote) loadQuoteCustomers();
    else loadInvoiceCustomers();

    search.focus();
}

function clearCustomerSelection(mode, fieldIds) {
    fieldIds.forEach(id => {
        document.getElementById(id).value = "";
    });

    document.getElementById(`${mode}CustomerSelection`).hidden = true;
    document.getElementById(`${mode}CustomerSelectedName`).textContent = "";
    if (mode === "quote") selectedQuoteCustomer = null;
    else selectedInvoiceCustomer = null;
}

function resetCustomerReuse(mode) {
    const isQuote = mode === "quote";
    const toggle = document.getElementById(isQuote ? "usePreviousQuoteCustomer" : "usePreviousInvoiceCustomer");
    const picker = document.getElementById(`${mode}CustomerPicker`);
    const search = document.getElementById(`${mode}CustomerSearch`);
    const selection = document.getElementById(`${mode}CustomerSelection`);
    const selectedName = document.getElementById(`${mode}CustomerSelectedName`);

    if (toggle) toggle.checked = false;
    if (picker) setPickerVisibility(picker, false);
    if (search) search.value = "";
    if (selection) selection.hidden = true;
    if (selectedName) selectedName.textContent = "";
}

function setPickerVisibility(picker, visible) {
    picker.hidden = !visible;
    picker.classList.toggle("hidden", !visible);
}

function getInitials(name = "") {
    return String(name)
        .trim()
        .split(/\s+/)
        .slice(0, 2)
        .map(part => part.charAt(0))
        .join("")
        .toUpperCase() || "?";
}
