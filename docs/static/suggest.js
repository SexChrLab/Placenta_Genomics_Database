(() => {
    const form = document.getElementById("suggestion");
    const mode = document.getElementById("mode");
    const feedback = document.getElementById("feedback");
    const submit = form.querySelector("button");
    const receipt = document.getElementById("receipt");
    const { siteBase, pageSuffix } = document.body.dataset;
    let available = false;

    function clearError() {
        feedback.replaceChildren();
        const invalid = form.querySelector("[aria-invalid]");
        invalid?.removeAttribute("aria-invalid");
        invalid?.removeAttribute("aria-errormessage");
    }

    function error(message, field, path) {
        feedback.textContent = message;
        if (path && /^(entry|dataset)\/[\w.-]+$/.test(path)) {
            const link = document.createElement("a");
            link.href = siteBase + path + pageSuffix;
            link.textContent = "Open the existing record";
            feedback.append(" ", link);
        }
        const input = form.elements.namedItem(field);
        if (input) {
            const details = input.closest("details");
            if (details) details.open = true;
            const anchor = input.closest(".identifiers, .optional") || input.closest("label");
            anchor.after(feedback);
            input.setAttribute("aria-invalid", "true");
            input.setAttribute("aria-errormessage", "feedback");
            input.focus();
        } else {
            submit.before(feedback);
            feedback.focus();
        }
    }

    function saveDraft(data) {
        const blob = new Blob([JSON.stringify(data, null, 2)], {type: "application/json"});
        const link = document.createElement("a");
        link.href = URL.createObjectURL(blob);
        link.download = "placenta-dataset-suggestion.json";
        link.click();
        setTimeout(() => URL.revokeObjectURL(link.href), 30000);
        mode.textContent = "Draft prepared for download. Nothing was submitted.";
    }

    form.addEventListener("input", clearError);
    form.addEventListener("submit", async event => {
        event.preventDefault();
        if (submit.disabled || submit.hidden) return;
        clearError();
        const data = Object.fromEntries(new FormData(form));
        if (!data.dataset_title.trim()) return error("Enter the study or dataset title.", "dataset_title");
        if (!(data.accession.trim() || data.dataset_url.trim())) {
            return error("Enter an accession or a public link.", "accession");
        }
        if (data.dataset_url && !/^https?:\/\//i.test(data.dataset_url)) {
            return error("Use a public link starting with https:// or http://.", "dataset_url");
        }
        const invalid = form.querySelector(":invalid");
        if (invalid) return error(invalid.validationMessage, invalid.name);
        if (!available) return saveDraft(data);

        submit.disabled = true;
        try {
            const response = await fetch(form.action, {
                method: "POST", headers: {"Content-Type": "application/json"},
                mode: "same-origin", redirect: "error", body: JSON.stringify(data)
            });
            const result = await response.json();
            if (response.status === 201 && result.ok) {
                form.reset();
                form.hidden = true;
                form.previousElementSibling.hidden = true;
                receipt.hidden = false;
                receipt.focus();
            } else {
                error(result.message || "Please check your suggestion.", result.field, result.existing_path);
            }
        } catch {
            error("We couldn’t confirm that your suggestion was saved. Your entries are still here. Please try again.");
        } finally {
            submit.disabled = false;
        }
    });

    // The same build also runs on static hosts. Check for a server before offering submission.
    async function prepare() {
        try {
            const response = await fetch(form.action, {method: "OPTIONS", mode: "same-origin",
                redirect: "error", signal: AbortSignal.timeout?.(6000)});
            available = response.ok && response.headers.get("X-Atlas-Suggestions") === "1" &&
                /\bPOST\b/.test(response.headers.get("Allow") || "");
        } catch { available = false; }
        if (!available) {
            mode.textContent = "This copy of the atlas can only save a draft to your device. Nothing will be sent for review.";
            submit.textContent = "Save draft";
            mode.hidden = false;
        } else if (["localhost", "127.0.0.1", "[::1]"].includes(location.hostname)) {
            mode.textContent = "This preview saves suggestions on this computer.";
            mode.hidden = false;
        }
        submit.hidden = false;
    }
    prepare();
})();
