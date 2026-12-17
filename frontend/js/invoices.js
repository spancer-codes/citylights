import { state } from "./state.js";
import { invoiceApi } from "./config.js";
import {
    setRequestStatus,
    setButtonLoading,
    formatMoney,
    toCamelCase,
    toSnakeCase
} from "./utils.js";
import { buildInvoicePayload } from "./form.js";
import { downloadBlob, previewPdf } from "./pdf.js";
import { openExpenseModal, setExpenseInvoiceId } from "./expenseModal.js";


export async function submitInvoice() {

    if (
        state.isSubmittingInvoice ||
        state.isSavingQuote ||
        state.isPreviewingQuote
    ) return;

    const payload = buildInvoicePayload();

    if (!payload) return;

    const btn = document.getElementById("invoiceBtn");
    const addItemBtn = document.getElementById("addItemBtn");
    const addChargeBtn = document.getElementById("addChargeBtn");

    state.isSubmittingInvoice = true;

    setButtonLoading(btn, "Generating Invoice...", true);

    if (addItemBtn) {
        addItemBtn.disabled = true;
    }
    if (addChargeBtn) {
        addChargeBtn.disabled = true;
    }

    setRequestStatus(
        "Generating invoice and preparing download. Please wait...",
        "info"
    );

    try {

        const res = await fetch(invoiceApi, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(toSnakeCase(payload))
        });

        if (!res.ok) {

            const err = await res.text();

            console.error("Invoice API error:", err);

            throw new Error(err);
        }

        const blob = await res.blob();

        console.log("STEP 1: Invoice generated successfully.");

        // Retrieve invoice ID from FastAPI response header
        const invoiceId = res.headers.get("X-Invoice-ID");

        console.log("STEP 2: Retrieved invoice ID:", invoiceId);

        if (!invoiceId) {
            throw new Error("Invoice ID was not returned by the API.");
        }

        const canLogExpenses = setExpenseInvoiceId(invoiceId);

        console.log(
            "STEP 3: Expense modal element:",
            document.getElementById("expenseModal")
        );

        setRequestStatus(
            canLogExpenses
                ? "Invoice generated successfully."
                : "Invoice generated, but expense logging could not be linked to it.",
            canLogExpenses ? "success" : "error"
        );

        // Download generated invoice
        downloadBlob(blob, "invoice.pdf");

        console.log("STEP 4: Invoice PDF download triggered.");

        if (canLogExpenses) {
            openExpenseModal();
        }

    } catch (error) {

        console.error("Invoice error:", error);

        setRequestStatus(
            "Invoice request failed.",
            "error"
        );

    } finally {

        state.isSubmittingInvoice = false;

        setButtonLoading(
            btn,
            "Generating Invoice...",
            false
        );

        if (addItemBtn) {
            addItemBtn.disabled = false;
        }
        if (addChargeBtn) {
            addChargeBtn.disabled = false;
        }

    }
}


// fetchHistoryRef is injected at call time (rather than imported directly)
// to avoid a circular import between invoices.js and history.js, since
// history.js renders the "Convert to Invoice" buttons that call this function.

export async function convertQuoteToInvoice(
    quoteId,
    quoteTotal,
    quoteNumber,
    fetchHistoryRef
) {

    const total = Number(quoteTotal);

    if (!quoteId) {
        alert("Quote ID is missing.");
        return;
    }

    if (!total || total <= 0) {
        alert("This quote does not have a valid total amount.");
        return;
    }

    const minAmount = total * 0.60;

    const amountText = prompt(
        `Enter amount paid for quote ${quoteNumber}.\nMinimum allowed: ${formatMoney(minAmount)}\nMaximum allowed: ${formatMoney(total)}`
    );

    if (amountText === null) return;

    const amountPaid = Number(amountText);

    if (Number.isNaN(amountPaid)) {
        alert("Please enter a valid amount.");
        return;
    }

    if (amountPaid > total) {
        alert("Amount paid cannot exceed the quote amount.");
        return;
    }

    if (amountPaid < minAmount) {
        alert(
            `Amount paid cannot be less than 60% of the quote amount.\nMinimum required: ${formatMoney(minAmount)}`
        );
        return;
    }

    const confirmed = confirm(
        `Are you sure you want to convert quote ${quoteNumber} to an invoice?\n\nQuote Total: ${formatMoney(total)}\nAmount Paid: ${formatMoney(amountPaid)}`
    );

    if (!confirmed) return;

    try {

        setRequestStatus(
            "Converting quote to invoice. Please wait...",
            "info"
        );

        const res = await fetch(
            `/quotes/${quoteId}/convert-to-invoice`,
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify(toSnakeCase({ amountPaid }))
            }
        );

        const data = toCamelCase(await res.json());

        if (!res.ok || data["failed to convert quote"]) {

            alert(
                data["failed to convert quote"] ||
                "Failed to convert quote."
            );

            setRequestStatus(
                "Failed to convert quote to invoice.",
                "error"
            );

            return;
        }

        const filePath = data.finalPdfPath;

        if (!filePath) {

            alert(
                "Invoice was created, but no PDF path was returned."
            );

            setRequestStatus(
                "Invoice created, but preview path is missing.",
                "error"
            );

            if (fetchHistoryRef) fetchHistoryRef();

            return;
        }

        previewPdf(
            `/pdf/invoice/${encodeURIComponent(filePath.split("/").pop())}`
        );

        setRequestStatus(
            "Quote converted successfully. New invoice is ready.",
            "success"
        );

        if (fetchHistoryRef) fetchHistoryRef();

    } catch (error) {

        console.error(error);

        alert("Conversion request failed.");

        setRequestStatus(
            "Conversion request failed.",
            "error"
        );

    }

}
