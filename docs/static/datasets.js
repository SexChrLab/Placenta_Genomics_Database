(() => {
    const {siteBase, pageSuffix} = document.body.dataset;
    const pageSize = 25;
    const annotated = row => row.status === "Answered";
    let filters = new URLSearchParams(location.search);
    const hasFilters = () => ["q", "annotated", "repo", "from_year", "to_year"].some(key => filters.has(key))
        || filters.get("period") === "paper";

    function urlFor(page) {
        const url = new URL(siteBase + "datasets" + pageSuffix, location.origin);
        url.search = filters.toString();
        if (page > 1) url.searchParams.set("page", page);
        else url.searchParams.delete("page");
        return url;
    }

    function yearBounds(rows) {
        const years = rows.map(row => row.year).filter(Number.isInteger);
        return years.length ? [Math.min(...years), Math.max(...years)] : [];
    }
    const nameSearch = () => AtlasNames.search((filters.get("q") || "").trim());
    function search(rows, bounds, query = nameSearch()) {
        const range = AtlasYears.read(filters, ...bounds);
        return rows.filter(row => AtlasYears.matches(row.year, range) &&
            query.matches(row, [row.accession, row.database, row.title, row.organism, row.data_type,
                row.instrument, row.publications, row.organization].join(" ").toLowerCase()));
    }

    function selected(row) {
        return (!filters.has("repo") || row.database === filters.get("repo"))
            && (!filters.has("annotated") || annotated(row));
    }

    const reader = document.querySelector(".dataset-record");
    if (reader) {
        // A result link carries the same filters through every dataset page.
        const back = reader.querySelector(".back-link");
        back.search = location.search || back.search;
        if (!hasFilters()) return;
        const neighbors = reader.querySelector(".neighbors");
        neighbors.hidden = true;
        fetch(siteBase + "data/datasets.json?v=atlas-21").then(response => response.json()).then(rows => {
            const matches = search(rows, yearBounds(rows)).filter(selected);
            const index = matches.findIndex(row => row.key === reader.dataset.key);
            if (index < 0) return;
            back.search = urlFor(Math.floor(index / pageSize) + 1).search;
            for (const [selector, step] of [[".previous", -1], [".next", 1]]) {
                const link = neighbors.querySelector(selector);
                const other = matches[index + step];
                link.hidden = !other;
                if (other) {
                    link.href = siteBase + "dataset/" + other.key + pageSuffix +
                        urlFor(Math.floor((index + step) / pageSize) + 1).search + link.hash;
                }
            }
            neighbors.hidden = matches.length < 2;
        }).catch(() => { neighbors.hidden = true; });
        return;
    }

    const rows = JSON.parse(document.getElementById("dataset-index").textContent);
    const bounds = yearBounds(rows);
    const years = document.getElementById("year-filter") ? AtlasYears.setup(() => refresh()) : null;
    const directory = document.querySelector(".dataset-directory");
    const form = document.querySelector(".dataset-search");
    const field = form.elements.q;
    const chart = document.querySelector(".repository-plot");
    const buttons = [...chart.querySelectorAll(":scope > button[value]")];
    const toggle = directory.querySelector(".mobile-toggle");
    const actions = chart.querySelector(".filter-actions");
    const active = directory.querySelector("#selectedFilters");
    const toolbar = document.getElementById("dataset-results");
    const count = document.getElementById("resultCount");
    const pageSelector = pageInput(goToPage);
    const download = document.getElementById("downloadCsv");
    const articles = document.querySelectorAll(".dataset-directory .study-result");
    const updateDots = indexFigure(directory.querySelector("section"));
    const caption = document.querySelector(".index-figure #dotCaption");
    let matches;

    const compact = window.matchMedia("(max-width: 760px)");
    const fullHint = form.elements.q.placeholder;
    function showFilters(open) {
        chart.hidden = !open;
        toggle.setAttribute("aria-expanded", String(open));
    }
    toggle.addEventListener("click", event => {
        showFilters(chart.hidden);
        if (!chart.hidden && !event.detail) chart.querySelector("button:enabled, .year-filter > summary, input")?.focus();
    });
    function closeFilters() {
        showFilters(false);
        toggle.focus();
    }
    actions.querySelector("button").addEventListener("click", closeFilters);
    function sizeDirectory() {
        chart.open = true;
        showFilters(!compact.matches);
        actions.hidden = !compact.matches;
        form.elements.q.placeholder = compact.matches ? "Author, topic or ID" : fullHint;
    }
    sizeDirectory();
    compact.addEventListener("change", sizeDirectory);

    function plot(results) {
        const current = filters.get("repo");
        const [lower, upper] = AtlasYears.read(filters, ...bounds);
        const from = lower ?? bounds[0], to = upper ?? bounds[1];
        const yearLabel = (lower || upper) && (from === to ? "Year " + from : "Years " + from + "–" + to);
        const selected = [
            ["repo", current],
            ["annotated", filters.has("annotated") && "With paper annotations"],
            ["years", yearLabel]
        ].filter(([, label]) => label);
        const activeFilters = selected.map(([, label]) => label);
        active.hidden = !selected.length;
        active.replaceChildren(...selected.map(([name, label]) => {
            const link = document.createElement("a");
            const target = urlFor(1);
            if (name === "years") AtlasYears.write(target.searchParams, [null, null]);
            else target.searchParams.delete(name);
            link.href = target;
            link.dataset.filter = name;
            link.textContent = label + " ×";
            link.setAttribute("aria-label", name === "years" ? "Remove submission or release year filter" : "Remove " + label);
            return link;
        }));
        const label = document.getElementById("plot-label");
        label.textContent = "Filters";
        if (!chart.open && activeFilters.length) {
            label.textContent += " · " + (activeFilters.length === 1
                ? activeFilters[0] : activeFilters.length + " active");
            label.setAttribute("aria-label", "Filters, " + activeFilters.join(", "));
        } else {
            label.removeAttribute("aria-label");
        }
        for (const button of buttons) {
            const group = results.filter(row => row.database === button.value);
            const filled = group.filter(annotated).length;
            const count = filters.has("annotated") ? filled : group.length;
            const active = current === button.value;
            button.setAttribute("aria-pressed", active);
            button.disabled = !count && !active;
            button.title = filled + " annotated out of " + group.length;
            button.querySelector("b").textContent = count;
        }
    }
    chart.addEventListener("toggle", () => plot(search(rows, bounds)));
    directory.addEventListener("keydown", event => {
        if (event.key !== "Escape" || event.isComposing || event.defaultPrevented ||
            chart.hidden || !chart.open || event.target === field || event.target.matches("select")) return;
        if (compact.matches) closeFilters();
        else if (chart.contains(event.target)) {
            chart.open = false;
            chart.querySelector("summary").focus();
        } else return;
        event.preventDefault();
    });

    function render() {
        const query = nameSearch();
        const results = search(rows, bounds, query);
        plot(results);
        matches = results.filter(selected);
        query.showLinks(matches);
        updateDots(matches.map(row => row.key));
        actions.querySelector("button").textContent = "Show " + matches.length +
            (matches.length === 1 ? " dataset" : " datasets");
        if (caption) caption.textContent = hasFilters()
            ? matches.length + " of " + rows.length + " datasets" : "One dot per dataset";
        const pages = Math.max(1, Math.ceil(matches.length / pageSize));
        const requested = parseInt(filters.get("page"), 10) || 1;
        const target = document.getElementById(location.hash.slice(1));
        const index = target?.matches(".study-result") ? matches.findIndex(row => row.key === target.id) : -1;
        const page = index >= 0 ? Math.floor(index / pageSize) + 1 : Math.min(pages, Math.max(1, requested));
        if (page !== requested) {
            const url = urlFor(page);
            url.hash = location.hash;
            history.replaceState(null, "", url);
            filters = url.searchParams;
        }
        const start = (page - 1) * pageSize;
        const visible = new Map(matches.slice(start, start + pageSize).map(row => [row.key, row]));
        for (const article of articles) {
            article.hidden = !visible.has(article.id);
            if (article.hidden) continue;
            for (const link of article.querySelectorAll("a[href]")) link.search = location.search;
            query.showMatch(article, visible.get(article.id), "#repository-details");
        }
        const range = pages > 1 ? (start + 1) + "–" + (start + visible.size) + " of " : "";
        count.textContent = range + matches.length +
            (matches.length === 1 ? " dataset" : " datasets");
        document.getElementById("clearFilters").hidden = !hasFilters();
        download.hidden = !matches.length;
        document.querySelector(".empty-state").hidden = matches.length !== 0;
        document.querySelector(".pager").hidden = document.querySelector(".pagination").hidden = pages < 2;
        for (const [selector, target] of [[".pager .prev, #previousPage", page - 1],
                                          [".pager .next, #nextPage", page + 1]]) {
            const [top, bottom] = document.querySelectorAll(selector);
            bottom.hidden = target < 1 || target > pages;
            if (bottom.hidden) {
                top.setAttribute("aria-disabled", "true");
                top.removeAttribute("href");
            } else {
                top.removeAttribute("aria-disabled");
                top.href = bottom.href = urlFor(target);
            }
        }
        pageSelector(page, pages);
        if (index >= 0) {
            target.scrollIntoView({block: "center"});
            target.tabIndex = -1;
            target.focus({preventScroll: true});
        }
    }

    // Coalesce keystrokes but keep each explicit filter and page in history.
    let timer, editing = false, composing = false;
    const currentQuery = () => (filters.get("q") || "").trim();
    function refresh(page = 1, live = false) {
        clearTimeout(timer);
        const query = field.value.trim();
        if (query !== currentQuery()) page = 1;
        if (query) filters.set("q", query);
        else filters.delete("q");
        if (form.elements.annotated.checked) filters.set("annotated", "1");
        else filters.delete("annotated");
        if (years) AtlasYears.write(filters, years.get());
        const url = urlFor(page);
        filters = url.searchParams;
        if (location.href !== url.href) {
            if (live && editing) history.replaceState(null, "", url);
            else history.pushState(null, "", url);
        }
        editing = live && document.activeElement === field;
        render();
    }

    function queueSearch(event) {
        clearTimeout(timer);
        if (composing || event.isComposing || field.value.trim() === currentQuery()) return;
        if (!field.value.trim()) refresh();
        else timer = setTimeout(() => refresh(1, true), 230);
    }

    function restore() {
        clearTimeout(timer);
        editing = composing = false;
        filters = new URLSearchParams(location.search);
        if (!buttons.some(button => button.value === filters.get("repo"))) filters.delete("repo");
        field.value = filters.get("q") || "";
        form.elements.annotated.checked = filters.has("annotated");
        years?.set(AtlasYears.read(filters, ...bounds));
        render();
    }
    window.addEventListener("popstate", restore);
    form.addEventListener("submit", event => {
        event.preventDefault();
        if (!composing) refresh();
    });
    field.addEventListener("compositionstart", () => { composing = true; clearTimeout(timer); });
    field.addEventListener("compositionend", event => { composing = false; queueSearch(event); });
    field.addEventListener("input", queueSearch);
    field.addEventListener("blur", () => { editing = false; });
    form.elements.annotated.addEventListener("change", () => refresh());
    for (const button of buttons) {
        button.addEventListener("click", () => {
            if (filters.get("repo") === button.value) filters.delete("repo");
            else filters.set("repo", button.value);
            refresh();
            if (!compact.matches && count.getBoundingClientRect().top < 0) {
                toolbar.scrollIntoView({block: "start"});
            }
        });
    }
    function goToPage(page, source) {
        refresh(page);
        if (compact.matches) showFilters(false);
        if (!source || !source.matches(".pager a[href]") || source.closest("[hidden]")) {
            count.tabIndex = -1;
            count.focus({preventScroll: true});
        }
        toolbar.scrollIntoView({block: "nearest"});
    }
    directory.addEventListener("click", event => {
        if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey ||
            event.shiftKey || event.altKey) return;
        const link = event.target.closest("a[href]");
        if (!link || link.target || link.hasAttribute("download")) return;
        if (link.matches(".pager a, .pagination a")) {
            event.preventDefault();
            goToPage(Number(new URL(link.href).searchParams.get("page")) || 1, link);
        } else if (active.contains(link) || link.id === "clearFilters" ||
                   (link.closest(".empty-state") && link.href === document.getElementById("clearFilters").href)) {
            event.preventDefault();
            if (active.contains(link)) {
                const removed = link.dataset.filter;
                if (removed === "repo") filters.delete(removed);
                else if (removed === "years") years?.set([null, null]);
                else if (removed) form.elements[removed].checked = false;
                goToPage(1);
            } else {
                if (link.href !== location.href) history.pushState(null, "", link.href);
                restore();
                if (compact.matches) showFilters(false);
                field.focus();
            }
        }
    });
    download.addEventListener("click", () => {
        if (!composing && field.value.trim() !== currentQuery()) refresh();
        if (!matches.length) return;
        const fields = ["database", "accession", "title", "organism", "data_type", "sample_size",
                        "instrument", "publications", "status", "coverage", "url"];
        const quote = value => '"' + String(value ?? "").replace(/^(?=\s*[=+@-])/, "'").replaceAll('"', '""') + '"';
        const csv = [fields.join(","), ...matches.map(row => fields.map(key => quote(row[key])).join(","))];
        const link = document.createElement("a");
        link.href = URL.createObjectURL(new Blob(["\uFEFF" + csv.join("\r\n")], {type: "text/csv;charset=utf-8"}));
        link.download = "placenta_repository_datasets.csv";
        link.click();
        setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    });
    form.hidden = toolbar.hidden = false;
    restore();
})();
