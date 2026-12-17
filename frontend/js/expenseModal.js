import { expenseApi } from "./config.js";
import { toSnakeCase } from "./utils.js";

let modal;
let closeBtn;
let skipBtn;
let addExpenseBtn;
let expenseRows;
let expenseForm;
let saveBtn;
let expenseStatus;
let expenseEntryFields;
let expenseActions;
let expenseSuccess;
let expenseSuccessMessage;
let finishBtn;
let initialized = false;
let isSaving = false;
let currentInvoiceId = null;
let nextRowId = 2;

export function setExpenseInvoiceId(invoiceId) {
    const parsedId = Number(invoiceId);
    currentInvoiceId = Number.isSafeInteger(parsedId) && parsedId > 0
        ? parsedId
        : null;

    resetExpenseForm();
    return currentInvoiceId !== null;
}

export function initExpenseModal() {
    modal = document.getElementById("expenseModal");

    if (!modal) {
        console.error("Expense modal HTML was not loaded.");
        return false;
    }

    if (initialized) return true;

    closeBtn = document.getElementById("closeExpenseModal");
    skipBtn = document.getElementById("skipExpense");
    addExpenseBtn = document.getElementById("addExpense");
    expenseRows = document.getElementById("expenseRows");
    expenseForm = document.getElementById("expenseForm");
    saveBtn = document.getElementById("saveExpense");
    expenseStatus = document.getElementById("expenseStatus");
    expenseEntryFields = document.getElementById("expenseEntryFields");
    expenseActions = document.getElementById("expenseActions");
    expenseSuccess = document.getElementById("expenseSuccess");
    expenseSuccessMessage = document.getElementById("expenseSuccessMessage");
    finishBtn = document.getElementById("finishExpense");

    if (
        !closeBtn || !skipBtn || !addExpenseBtn || !expenseRows ||
        !expenseForm || !saveBtn || !expenseStatus || !expenseEntryFields ||
        !expenseActions || !expenseSuccess || !expenseSuccessMessage || !finishBtn
    ) {
        console.error("One or more expense modal elements are missing.");
        return false;
    }

    closeBtn.addEventListener("click", closeModal);
    skipBtn.addEventListener("click", closeModal);
    finishBtn.addEventListener("click", closeModal);
    addExpenseBtn.addEventListener("click", addExpenseRow);

    modal.addEventListener("click", event => {
        if (event.target === modal) closeModal();
    });

    document.addEventListener("keydown", event => {
        if (!modal.classList.contains("active")) return;

        if (event.key === "Escape") {
            closeModal();
            return;
        }

        if (event.key === "Tab") {
            keepFocusInModal(event);
        }
    });

    expenseRows.addEventListener("click", event => {
        const removeBtn = event.target.closest(".remove_expense");
        if (!removeBtn || isSaving) return;

        const row = removeBtn.closest(".expense_row");
        const rows = expenseRows.querySelectorAll(".expense_row");

        if (rows.length > 1) {
            row.remove();
        } else {
            row.querySelectorAll("input").forEach(input => {
                input.value = "";
            });
        }

        clearExpenseStatus();
        updateExpenseTotal();
    });

    expenseRows.addEventListener("input", event => {
        if (event.target.matches('input[name="amount[]"]')) {
            updateExpenseTotal();
        }
        clearExpenseStatus();
    });

    expenseForm.addEventListener("submit", saveExpenses);
    initialized = true;
    updateExpenseTotal();
    return true;
}

export function openExpenseModal() {
    if (!modal || !initialized) {
        console.error("Expense modal has not been initialized.");
        return;
    }

    if (!currentInvoiceId) {
        console.error("Expense modal cannot open without a valid invoice ID.");
        return;
    }

    modal.classList.add("active");
    document.body.classList.add("modal-open");
    window.requestAnimationFrame(() => {
        expenseRows.querySelector('input[name="description[]"]')?.focus();
    });
}

function addExpenseRow() {
    if (isSaving) return;

    const id = nextRowId++;
    const row = document.createElement("div");
    row.className = "expense_row";
    row.innerHTML = `
        <label class="sr-only" for="expenseDescription${id}">Expense description</label>
        <input id="expenseDescription${id}" type="text" name="description[]" placeholder="e.g. Materials" maxlength="200" required>
        <label class="sr-only" for="expenseAmount${id}">Expense amount</label>
        <input id="expenseAmount${id}" type="number" name="amount[]" placeholder="0.00" min="0.01" step="0.01" inputmode="decimal" required>
        <button type="button" class="remove_expense" aria-label="Remove expense">Remove</button>
    `;
    expenseRows.appendChild(row);
    row.querySelector('input[name="description[]"]').focus();
}

async function saveExpenses(event) {
    event.preventDefault();
    if (isSaving) return;

    if (!currentInvoiceId) {
        showExpenseStatus("This expense form is not linked to an invoice. Close it and try again.", "error");
        return;
    }

    const rows = Array.from(expenseRows.querySelectorAll(".expense_row"));
    const expenses = [];

    for (const row of rows) {
        const descriptionInput = row.querySelector('input[name="description[]"]');
        const amountInput = row.querySelector('input[name="amount[]"]');
        const description = descriptionInput.value.trim();
        const amount = Number(amountInput.value);

        if (!description) {
            showExpenseStatus("Add a description for every expense.", "error");
            descriptionInput.focus();
            return;
        }

        if (!Number.isFinite(amount) || amount <= 0) {
            showExpenseStatus("Enter an amount greater than zero for every expense.", "error");
            amountInput.focus();
            return;
        }

        expenses.push({ description, amount });
    }

    const total = expenses.reduce((sum, expense) => sum + expense.amount, 0);
    isSaving = true;
    setFormDisabled(true);
    showExpenseStatus("Saving expenses…", "info");

    try {
        const response = await fetch(expenseApi, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(toSnakeCase({
                invoiceId: currentInvoiceId,
                expenses
            }))
        });

        if (!response.ok) {
            const responseText = await response.text();
            throw new Error(getErrorMessage(responseText, response.status));
        }

        expenseSuccessMessage.textContent =
            `${expenses.length} ${expenses.length === 1 ? "expense" : "expenses"} saved for invoice #${currentInvoiceId}. Total recorded: ${total.toFixed(2)}.`;
        expenseEntryFields.hidden = true;
        expenseActions.hidden = true;
        expenseStatus.hidden = true;
        expenseSuccess.hidden = false;
        finishBtn.focus();
    } catch (error) {
        console.error("Expense submission failed:", error);
        showExpenseStatus(
            error instanceof Error ? error.message : "Could not save expenses. Please try again.",
            "error"
        );
    } finally {
        isSaving = false;
        setFormDisabled(false);
    }
}

function getErrorMessage(responseText, status) {
    if (responseText) {
        try {
            const body = JSON.parse(responseText);
            const detail = body.detail || body.message || body.error;
            if (typeof detail === "string" && detail.trim()) return detail;
            if (detail) return JSON.stringify(detail);
        } catch {
            return responseText;
        }
    }

    return `Could not save expenses (request failed with status ${status}). Please try again.`;
}

function showExpenseStatus(message, type) {
    expenseStatus.textContent = message;
    expenseStatus.className = `expense-status ${type}`;
    expenseStatus.hidden = false;
}

function clearExpenseStatus() {
    expenseStatus.textContent = "";
    expenseStatus.className = "expense-status";
    expenseStatus.hidden = true;
}

function updateExpenseTotal() {
    const totalElement = document.getElementById("expenseTotal");
    if (!totalElement || !expenseRows) return;

    const total = Array.from(expenseRows.querySelectorAll('input[name="amount[]"]'))
        .reduce((sum, input) => {
            const amount = Number(input.value);
            return Number.isFinite(amount) && amount > 0 ? sum + amount : sum;
        }, 0);

    totalElement.textContent = total.toFixed(2);
}

function setFormDisabled(disabled) {
    expenseForm.querySelectorAll("input, button").forEach(control => {
        control.disabled = disabled;
    });
}

function keepFocusInModal(event) {
    const focusable = Array.from(
        modal.querySelectorAll("button:not(:disabled), input:not(:disabled)")
    ).filter(element => !element.closest("[hidden]"));

    if (!focusable.length) return;

    const first = focusable[0];
    const last = focusable[focusable.length - 1];

    if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
    }
}

function resetExpenseForm() {
    if (!expenseForm || !expenseRows) return;

    expenseForm.reset();
    expenseRows.innerHTML = `
        <div class="expense_row">
            <label class="sr-only" for="expenseDescription1">Expense description</label>
            <input id="expenseDescription1" type="text" name="description[]" placeholder="e.g. Materials" maxlength="200" required>
            <label class="sr-only" for="expenseAmount1">Expense amount</label>
            <input id="expenseAmount1" type="number" name="amount[]" placeholder="0.00" min="0.01" step="0.01" inputmode="decimal" required>
            <button type="button" class="remove_expense" aria-label="Remove expense">Remove</button>
        </div>
    `;
    nextRowId = 2;
    expenseEntryFields.hidden = false;
    expenseActions.hidden = false;
    expenseSuccess.hidden = true;
    clearExpenseStatus();
    updateExpenseTotal();
}

function closeModal() {
    if (isSaving) return;

    modal?.classList.remove("active");
    document.body.classList.remove("modal-open");
    currentInvoiceId = null;
    document.getElementById("invoiceBtn")?.focus();
}
