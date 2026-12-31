(() => {
    const input = document.querySelector(".search-box input");
    if (input) {
        const clear = input.parentElement.querySelector(".clear-search");
        clear.hidden = false;
        clear.onclick = () => {
            input.value = "";
            input.focus({preventScroll: true});
            input.dispatchEvent(new Event("input", {bubbles: true}));
        };
        input.setAttribute("aria-keyshortcuts", "Control+k Meta+k");
        document.addEventListener("keydown", event => {
            if (event.key.toLowerCase() !== "k" || event.isComposing || event.defaultPrevented ||
                event.altKey || !(event.ctrlKey || event.metaKey) || event.shiftKey ||
                event.target.closest("input,select,textarea,[contenteditable]")) return;
            event.preventDefault();
            input.focus();
            input.select();
        });
    }

    const id = document.querySelector(".record-meta .accession");
    if (id && navigator.clipboard?.writeText) {
        const accession = id.textContent.trim();
        const button = document.createElement("button");
        button.type = "button";
        button.className = "copy-id";
        button.title = "Copy accession " + accession;
        button.setAttribute("aria-label", button.title);
        const status = document.createElement("span");
        status.setAttribute("role", "status");
        button.innerHTML = '<svg viewBox="0 0 18 18" aria-hidden="true" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.4"><rect x="6" y="6" width="10" height="10" rx="2"/><path d="M3.5 12H3a1.5 1.5 0 0 1-1.5-1.5V3A1.5 1.5 0 0 1 3 1.5h7.5A1.5 1.5 0 0 1 12 3v.5"/></svg>';
        id.replaceWith(button);
        button.prepend(id);
        button.append(status);
        let timer;
        button.onclick = async () => {
            try {
                await navigator.clipboard.writeText(accession);
                status.textContent = "Copied";
            } catch {
                const range = new Range();
                range.selectNodeContents(id);
                const selection = window.getSelection();
                selection.removeAllRanges();
                selection.addRange(range);
                status.textContent = "Selected for copying";
            }
            clearTimeout(timer);
            timer = setTimeout(() => { status.textContent = ""; }, 2200);
        };
    }
})();


// Confirm explicitly so entering the first digit of a two-digit page never navigates.
function pageInput(onJump) {
    const field = document.getElementById("jumpPage");
    const go = field.parentElement.querySelector("button");
    let current, total;

    function submitPage() {
        const value = field.value.trim();
        const page = Number(value);
        if (!/^[0-9]+$/.test(value) || page < 1 || page > total) {
            field.focus();
            field.select();
            field.setCustomValidity("Enter a page number from 1 to " + total + ".");
            field.reportValidity();
            // An incorrect page must never block the surrounding search form.
            field.setCustomValidity("");
            return;
        }
        onJump(page);
    }

    field.addEventListener("focus", () => field.select());
    field.addEventListener("keydown", event => {
        if (event.isComposing) return;
        if (event.key === "Enter") {
            event.preventDefault();
            submitPage();
        } else if (event.key === "Escape") {
            event.preventDefault();
            field.value = current;
            field.select();
        }
    });
    go.addEventListener("click", submitPage);

    return (page, pages) => {
        current = page;
        total = pages;
        field.value = page;
        field.nextElementSibling.textContent = pages;
        field.setAttribute("aria-description", "Page " + page + " of " + pages + ". Press Enter to go.");
        field.parentElement.hidden = pages < 2;
    };
}

// Each accession retains its position across searches, filters and result pages.
function indexFigure(results) {
    const art = document.querySelector(".index-figure");
    const marker = art.querySelector(".study-marker");
    const dots = new Map(Array.from(art.querySelectorAll("[data-study]"),
        dot => [dot.dataset.study, dot]));
    const initial = art.querySelectorAll("[data-study]:not(.dim)");
    let single = initial.length === 1 ? initial[0] : null;

    function locate(link) {
        const row = link?.closest(".study-result");
        const dot = row ? dots.get(row.dataset.id || row.id) : single;
        marker.setAttribute("visibility", dot ? "visible" : "hidden");
        if (dot) marker.setAttribute("transform", "translate(" + dot.getAttribute("cx") + " " + dot.getAttribute("cy") + ")");
    }
    results.addEventListener("pointerover", event => {
        if (event.pointerType === "mouse") locate(event.target.closest("a"));
    });
    results.addEventListener("pointerleave", () => locate(results.querySelector("a:focus-visible")));
    results.addEventListener("focusin", event => locate(event.target));
    results.addEventListener("focusout", () => locate(null));
    locate(null);

    return keys => {
        const visible = new Set(keys.map(String));
        for (const [id, dot] of dots) dot.classList.toggle("dim", !visible.has(id));
        single = visible.size === 1 ? dots.get(String(keys[0])) : null;
        locate(null);
    };
}
