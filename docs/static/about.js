(() => {
    const plate = document.querySelector(".plate");
    const links = [...plate.querySelectorAll("[data-group]")];
    const checkbox = document.getElementById("onlyEvidence");
    function highlight(link) {
        for (const el of links) {
            el.classList.toggle("faded", !!link && link.dataset.group !== el.dataset.group);
            el.classList.toggle("highlight", !!link && link.dataset.group === el.dataset.group);
        }
    }
    for (const el of links) {
        el.addEventListener("pointerenter", event => {
            if (event.pointerType !== "touch") highlight(el);
        });
        el.addEventListener("pointerleave", () => highlight(plate.querySelector(":focus-visible[data-group]")));
        el.addEventListener("focus", () => highlight(el));
        el.addEventListener("blur", () => highlight(null));
    }
    function setCoverage() {
        plate.classList.toggle("evidence-only", checkbox.checked);
        for (const link of links) {
            const url = new URL(link.getAttribute("href"), document.baseURI);
            if (checkbox.checked) url.searchParams.set("evidence", "linked");
            else url.searchParams.delete("evidence");
            link.setAttribute("href", url.pathname + url.search);
            const count = link.querySelector("[data-all]");
            if (count) count.textContent = checkbox.checked ? count.dataset.linked : count.dataset.all;
        }
    }
    checkbox.parentElement.hidden = false;
    checkbox.addEventListener("change", setCoverage);
    setCoverage();

    // Keep older links to individual headings in the methods text working.
    const reading = document.querySelectorAll(".reading");
    function readNotes() {
        const target = document.getElementById(location.hash.slice(1));
        const section = target?.closest(".reading");
        reading.forEach(node => { node.hidden = node !== section; });
        if (section) {
            section.focus({preventScroll:true});
            target.scrollIntoView({block:"start"});
        }
    }
    window.addEventListener("hashchange", readNotes);
    readNotes();
})();
