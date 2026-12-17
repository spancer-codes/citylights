import { escapeHtml } from "./utils.js";
import { resetQuoteCustomerReuse, resetInvoiceCustomerReuse } from "./customers.js";

export function addRow(desc = "", qty = 1, price = 0) {
    const tr = document.createElement("tr");
    tr.innerHTML = `
        <td><input data-field="description" value="${escapeHtml(desc)}" placeholder="Item description"></td>
        <td><input data-field="quantity" type="number" value="${qty}" min="0.01" step="any"></td>
        <td><input data-field="unitPrice" type="number" value="${price}" step="0.01" min="0"></td>
        <td><button class="danger" type="button" data-action="remove-row">Remove</button></td>
    `;
    document.querySelector("#itemsTable tbody").appendChild(tr);
    tr.querySelector('[data-action="remove-row"]').addEventListener("click", () => tr.remove());
}

export function addChargeRow(desc = "", discounted = false, qty = 1, price = 0) {
    const tr = document.createElement("tr");
    tr.innerHTML = `
        <td><input data-field="description" value="${escapeHtml(desc)}" placeholder="Charge description"></td>
        <td>
            <select data-field="discounted">
                <option value="false"${discounted ? "" : " selected"}>No</option>
                <option value="true"${discounted ? " selected" : ""}>Yes</option>
            </select>
        </td>
        <td><input data-field="quantity" type="number" value="${qty}" min="0.01" step="any"></td>
        <td><input data-field="unitPrice" type="number" value="${price}" step="0.01" min="0"></td>
        <td><button class="danger" type="button" data-action="remove-row">Remove</button></td>
    `;
    document.querySelector("#chargesTable tbody").appendChild(tr);
    tr.querySelector('[data-action="remove-row"]').addEventListener("click", () => tr.remove());
}

export function resetForm() {
    document.querySelector("#itemsTable tbody").innerHTML = "";
    document.querySelector("#chargesTable tbody").innerHTML = "";
    addRow();
    document.getElementById("clientName").value    = "";
    document.getElementById("clientAddress").value = "";
    document.getElementById("clientEmail").value   = "";
    document.getElementById("clientNumber").value  = "";
    document.getElementById("clientRate").value    = "";
    document.getElementById("hidePricingToggle").checked = false;
    resetQuoteCustomerReuse();
    resetInvoiceCustomerReuse();
}

export function buildItems() {
    return buildEntries("#itemsTable", "item");
}

export function buildCharges() {
    return buildEntries("#chargesTable", "charge", true);
}

function buildEntries(tableSelector, prefix, includeDiscounted = false) {
    const entries = {};
    document.querySelectorAll(`${tableSelector} tbody tr`).forEach((row, index) => {
        const entry = {
            description: row.querySelector('[data-field="description"]').value.trim(),
            quantity: Number(row.querySelector('[data-field="quantity"]').value),
            unitPrice: Number(row.querySelector('[data-field="unitPrice"]').value)
        };
        if (includeDiscounted) {
            entry.discounted = row.querySelector('[data-field="discounted"]').value === "true";
        }
        entries[`${prefix}${index + 1}`] = entry;
    });
    return entries;
}

export function validateItems(items) {
    return validateEntries(items, "item", true);
}

function validateCharges(charges) {
    return validateEntries(charges, "charge", false);
}

function validateEntries(entries, label, required) {
    const values = Object.values(entries);
    if (required && values.length === 0) {
        alert("Please add at least one item.");
        return false;
    }

    for (const entry of values) {
        if (!entry.description) { alert(`Each ${label} must have a description.`); return false; }
        if (!Number.isFinite(entry.quantity) || entry.quantity <= 0) {
            alert(`Each ${label} must have a valid quantity.`);
            return false;
        }
        if (!Number.isFinite(entry.unitPrice) || entry.unitPrice < 0) {
            const priceLabel = label === "item" ? "unit cost" : "unit price";
            alert(`Each ${label} must have a valid ${priceLabel}.`);
            return false;
        }
        if (label === "charge" && typeof entry.discounted !== "boolean") {
            alert("Choose whether each charge is discounted.");
            return false;
        }
    }
    return true;
}

export function buildQuotePayload() {
    const client = buildClientPayload();
    if (!client) return null;

    const enteredItems = buildItems();
    const charges        = buildCharges();
    if (!validateItems(enteredItems)) return null;
    if (!validateCharges(charges)) return null;
    const items = Object.fromEntries(
        Object.entries(enteredItems).map(([key, item]) => [
            key,
            {
                description: item.description,
                quantity: item.quantity,
                unitCost: item.unitPrice
            }
        ])
    );
    return {
        ...client,
        items,
        charges,
        showPricing: !document.getElementById("hidePricingToggle").checked
    };
}

export function buildInvoicePayload() {
    const client = buildClientPayload();
    if (!client) return null;

    const clientRate    = document.getElementById("clientRate").value.trim();
    const items          = buildItems();
    const charges        = buildCharges();
    if (clientRate === "") { alert("Markup rate is required."); return null; }
    if (!Number.isFinite(Number(clientRate)) || Number(clientRate) < 0) {
        alert("Enter a valid markup rate.");
        return null;
    }
    if (!validateItems(items)) return null;
    if (!validateCharges(charges)) return null;
    return { ...client, clientRate: Number(clientRate), items, charges };
}

function buildClientPayload() {
    const clientName = document.getElementById("clientName").value.trim();
    const clientAddress = document.getElementById("clientAddress").value.trim();
    const emailInput = document.getElementById("clientEmail");
    const clientEmail = emailInput.value.trim();
    const clientNumber = document.getElementById("clientNumber").value.trim();
    emailInput.value = clientEmail;

    if (!clientName) {
        alert("Client name is required.");
        return null;
    }
    if (!clientAddress) {
        alert("Client address is required.");
        return null;
    }
    if (!clientEmail || !emailInput.checkValidity()) {
        alert("Enter a valid client email.");
        emailInput.focus();
        return null;
    }
    if (!clientNumber) {
        alert("Client phone number is required.");
        return null;
    }

    return { clientName, clientAddress, clientEmail, clientNumber };
}
