(() => {
    const sidebar = document.querySelector(".filters");
    const compact = window.matchMedia("(max-width: 760px)");
    const form = document.querySelector("#repositoryFilters");
    const choices = [...form.querySelectorAll('input[type="checkbox"]')];
    const { siteBase, pageSuffix } = document.body.dataset;
    const active = document.querySelector("#selectedFilters");
    const results = document.querySelector(".study-list");
    const count = document.querySelector("#resultCount");
    const pager = document.querySelector(".pager");
    const pagination = document.querySelector(".pagination");
    const empty = document.querySelector("#repositoryEmpty");
    const updateDots = indexFigure(results);
    const caption = form.querySelector("#dotCaption");
    const download = document.querySelector("#downloadCsv");
    const submit = sidebar.querySelector('button[type="submit"]');
    let checked, required, query, studies, matching;
    const firstYear = Number(form.dataset.firstYear);
    const lastYear = Number(form.dataset.lastYear);
    const years = AtlasYears.setup(changeFacets);
    const hasYears = () => years.get().some(year => year !== null);

    function readFilters(params) {
        years.set(AtlasYears.read(params, firstYear, lastYear));
        for (const input of choices) input.checked = params.getAll(input.name).includes(input.value);
        // Extra constraints have removable links but no independent sidebar checkbox.
        required = [...new Set(params.getAll("required_type"))].map(value => ({
            name: "required_type", key: "data_type", value,
            label: value === "Unrecorded" ? "Data type unrecorded" : value
        }));
        // Honor saved searches from before the reporting controls were retired.
        for (const [key, label] of [["age_reported", "Gestational age reported"],
                                    ["sex_reported", "Offspring sex reported"]]) {
            if (params.getAll(key).includes("yes")) required.push({name: key, key, value: "yes", label});
        }
    }

    function readUrl() {
        const params = new URLSearchParams(location.search);
        readFilters(params);
        query = (params.get("q") || "").trim();
        form.elements.q.value = query;
        for (const input of choices) {
            if (!input.checked) continue;
            input.closest(".filter-section").open = true;
            const more = input.closest(".more");
            if (more) more.open = true;
        }
        checked = choices.filter(input => input.checked);
    }
    readUrl();

    const toggle = form.querySelector(".mobile-toggle");
    const facets = document.querySelector("#facets");
    const breakdown = document.querySelector("#breakdownToggle");
    const field = form.elements.q;
    const toolbar = form.querySelector(".toolbar");

    function showFacets(open) {
        facets.hidden = !open;
        toggle.setAttribute("aria-expanded", String(open));
        if (open && compact.matches && breakdown.getAttribute("aria-expanded") === "true") {
            breakdown.click();
        }
    }
    toggle.addEventListener("click", event => {
        showFacets(facets.hidden);
        if (!facets.hidden && !event.detail) facets.querySelector("summary")?.focus();
    });
    breakdown.addEventListener("click", () => {
        if (compact.matches && breakdown.getAttribute("aria-expanded") === "true") showFacets(false);
    });
    form.addEventListener("keydown", event => {
        if (event.key !== "Escape" || event.defaultPrevented || event.isComposing ||
            event.target === field || event.target.matches("select")) return;
        if (compact.matches && !facets.hidden) {
            showFacets(false);
            toggle.focus();
        } else if (!breakdown.hidden && breakdown.getAttribute("aria-expanded") === "true") {
            breakdown.click();
            breakdown.focus();
        } else return;
        event.preventDefault();
    });

    const fullHint = field.placeholder;
    function arrangeFilters() {
        field.placeholder = compact.matches ? "Author, topic or ID" : fullHint;
        showFacets(!compact.matches);
    }
    arrangeFilters();
    compact.addEventListener("change", arrangeFilters);
    const pageSelector = pageInput(page => {
        if (pageSuffix) {
            apply(page);
            focusResults();
        } else {
            const target = new URL(location.href);
            target.hash = "";
            if (page === 1) target.searchParams.delete("page");
            else target.searchParams.set("page", page);
            location.assign(target);
        }
    });
    if (!pageSuffix) {
        AtlasNames.search(query).links(Number(count.dataset.total), Number(count.dataset.people));
        const jump = document.getElementById("jumpPage");
        pageSelector(Number(jump.value), Number(jump.nextElementSibling.textContent));
        return;
    }

    function listUrl(page = 1, omit = [], bounds = years.get()) {
        const next = new URLSearchParams();
        if (query) next.set("q", query);
        for (const input of [...checked, ...required]) {
            if (!omit.includes(input)) next.append(input.name, input.value);
        }
        AtlasYears.write(next, bounds);
        if (page > 1) next.set("page", page);
        const search = next.toString();
        return form.action + (search ? "?" + search : "");
    }

    function renderSelections(filters) {
        active.hidden = !checked.length && !required.length && !hasYears();
        document.querySelector("#clearFilters").hidden = active.hidden && !query;
        active.replaceChildren();
        if (hasYears()) {
            const [start, end] = years.get();
            const from = start ?? firstYear, to = end ?? lastYear;
            const link = document.createElement("a");
            link.href = listUrl(1, [], [null, null]);
            link.setAttribute("aria-label", "Remove submission year filter");
            link.textContent = "Submitted " + from + (to === from ? "" : "–" + to) + " ×";
            active.append(link);
        }
        for (const [name, values] of filters) {
            const inputs = checked.filter(input => input.name === name);
            if (inputs.length > 2) {
                // Keep long selections in the filter menu and clear the group in one step.
                const heading = inputs[0].closest(".filter-section").querySelector("summary").textContent;
                const group = document.createElement("a");
                group.href = listUrl(1, inputs);
                group.textContent = heading + " (" + inputs.length + ") ×";
                group.title = values.join(", ");
                group.setAttribute("aria-label", "Remove all " + heading.toLowerCase() + " filters");
                active.append(group);
                continue;
            }
            for (const input of inputs) {
                addSelection(input, input.value === "Unrecorded" ? "Organism unrecorded" : input.nextElementSibling.textContent);
            }
        }
        for (const item of required) {
            const additional = item.key === "data_type" && filters.has("data_type");
            addSelection(item, additional ? "Also " + item.label : item.label);
        }
    }

    function addSelection(input, label) {
        const link = document.createElement("a");
        link.href = listUrl(1, [input]);
        link.setAttribute("aria-label", "Remove " + label);
        link.textContent = label + " ×";
        active.append(link);
    }

    const display = value => {
        const text = String(value ?? "").trim();
        return ["", "No", "N/A", "NA", "None", "nan", "Unknown"].includes(text) ? "" : text;
    };

    function studyRow(study, search) {
        const row = document.querySelector("#studyRow").content.cloneNode(true);
        const article = row.querySelector("article");
        article.id = "study-" + study.object_id;
        article.dataset.id = study.object_id;
        const entryUrl = siteBase + "entry/" + study.object_id + pageSuffix + location.search;
        for (const link of row.querySelectorAll("a")) {
            link.href = entryUrl + (link.matches(".evidence-link") ? "#view-evidence" : "");
        }
        const evidence = row.querySelector(".evidence-link");
        evidence.hidden = !study.evidence_count;
        evidence.setAttribute("aria-label", "Evidence for " + study.gse_id);
        const species = display(study.organism) || "Unrecorded";
        row.querySelector(".study-id").dataset.species = species;
        const values = {
            ".accession": study.gse_id,
            ".organism": species,
            ".study-title": display(study.title) || "GEO series " + study.gse_id,
            ".sample-size": study.sample_size ? study.sample_size + (study.sample_size === 1 ? " sample" : " samples") : "",
            ".timing": display(study.pregnancy_trimester).replace(/^(1st|2nd|3rd)$/, "$1 trimester"),
            ".strategy": display(study.library_strategy),
            ".assay": display(study.library_strategy) ? "" : display(study.data_type) || (!display(study.title) ? "No title or sample details in the atlas" : ""),
            ".country": study.filters.country.length ? display(study.sample_country) : "",
        };
        for (const [selector, value] of Object.entries(values)) {
            const cell = row.querySelector(selector);
            cell.textContent = value;
            cell.hidden = !value;
        }
        search.showMatch(article, study, "#submission");
        row.querySelector(".strategy").title = display(study.data_type);
        return row;
    }

    const csvValue = (value) => `"${String(value ?? "").replace(/^(?=\s*[=+@-])/, "'").replaceAll('"', '""')}"`;

    const downloadCsv = (records) => {
        const fields = download.dataset.fields.split(",");
        const rows = [
            fields.join(","),
            ...records.map((record) => fields.map((field) => csvValue(record[field])).join(",")),
        ];
        const blob = new Blob([rows.join("\n")], {type: "text/csv;charset=utf-8"});
        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = url;
        link.download = "placenta_study_index.csv";
        link.click();
        URL.revokeObjectURL(url);
    };

    function updateFigure() {
        updateDots(matching.map(study => study.object_id));
        caption.textContent = checked.length || required.length || query || hasYears()
            ? matching.length.toLocaleString("en-US") + " of " + studies.length.toLocaleString("en-US") + " studies"
            : "One dot per study";
    }

    function render() {
        let requested = Number.parseInt(new URLSearchParams(location.search).get("page"), 10) || 1;
        const filters = new Map();
        for (const input of checked) {
            if (!filters.has(input.name)) filters.set(input.name, []);
            filters.get(input.name).push(input.value);
        }
        renderSelections(filters);
        const search = AtlasNames.search(query);
        const bounds = years.get();
        // A facet counts available studies under the query and *other*
        // filters. Two checked values in the same group are alternatives.
        const counts = new Map(choices.map(input => [input.name, new Map()]));
        matching = [];
        for (const study of studies) {
            if (!search.matches(study, study.search)) continue;
            if (!AtlasYears.matches(study.submission_year, bounds)) continue;
            if (!required.every(item => study.filters[item.key].includes(item.value))) continue;
            const excluded = [];
            for (const [name, values] of filters) {
                if (!values.some(value => study.filters[name].includes(value))) excluded.push(name);
            }
            if (!excluded.length) matching.push(study);
            if (excluded.length > 1) continue;
            for (const [name, group] of counts) {
                if (excluded.length && excluded[0] !== name) continue;
                for (const value of new Set(study.filters[name])) {
                    group.set(value, (group.get(value) || 0) + 1);
                }
            }
        }
        for (const input of choices) {
            const total = counts.get(input.name).get(input.value) || 0;
            input.closest("label").querySelector(".facet-count").textContent = total;
        }

        search.showLinks(matching);
        updateFigure();
        window.updateBreakdown?.(matching);
        const size = 25;
        // Old list bookmarks keep the study ID even when workbook order changes.
        const bookmark = location.hash.match(/^#study-(\d+)$/);
        if (bookmark) {
            const position = matching.findIndex(row => row.object_id === Number(bookmark[1]));
            if (position >= 0 && Math.floor(position / size) + 1 !== requested) {
                requested = Math.floor(position / size) + 1;
                history.replaceState(null, "", listUrl(requested) + location.hash);
            }
        }
        const pages = Math.max(1, Math.ceil(matching.length / size));
        const page = Math.max(1, Math.min(requested, pages));
        results.replaceChildren(...matching.slice((page - 1) * size, page * size).map(study => studyRow(study, search)));
        const range = pages > 1 ? ((page - 1) * size + 1).toLocaleString("en-US") + "–"
            + Math.min(page * size, matching.length).toLocaleString("en-US") + " of " : "";
        const rangeText = document.createElement("span");
        rangeText.className = "result-range";
        rangeText.textContent = range;
        const termText = document.createElement("span");
        termText.className = "result-query";
        termText.textContent = query ? " for “" + query + "”" : "";
        count.replaceChildren(rangeText, matching.length.toLocaleString("en-US")
            + (matching.length === 1 ? " study" : " studies"), termText);
        empty.hidden = matching.length > 0;
        pager.hidden = pagination.hidden = pages <= 1;
        const prev = document.querySelector("#previousPage");
        const next = document.querySelector("#nextPage");
        prev.hidden = page === 1;
        prev.href = listUrl(page - 1);
        next.hidden = page === pages;
        next.href = listUrl(page + 1);
        for (const [link, target] of [[pager.querySelector(".prev"), prev], [pager.querySelector(".next"), next]]) {
            if (target.hidden) {
                link.removeAttribute("href");
                link.setAttribute("aria-disabled", "true");
            } else {
                link.href = target.href;
                link.removeAttribute("aria-disabled");
            }
        }
        pageSelector(page, pages);
        download.hidden = !matching.length;
        submit.textContent = matching.length === 1 ? "Show 1 study" : "Show " + matching.length.toLocaleString("en-US") + " studies";
        const target = document.getElementById(location.hash.slice(1));
        if (target && results.contains(target)) {
            target.scrollIntoView({block: "center"});
            target.tabIndex = -1;
            target.focus({preventScroll: true});
        }
    }

    // One history entry per typing session. Explicit actions start a fresh entry.
    let timer, editing = false, composing = false;
    function apply(page = 1, live = false) {
        clearTimeout(timer);
        const term = field.value.trim();
        if (term !== query) page = 1;
        query = term;
        checked = choices.filter(input => input.checked);
        const href = listUrl(page);
        if (location.href !== href) {
            if (live && editing) history.replaceState(null, "", href);
            else history.pushState(null, "", href);
        }
        editing = live && document.activeElement === field;
        render();
    }

    function queueSearch(event) {
        clearTimeout(timer);
        if (composing || event.isComposing || field.value.trim() === query) return;
        if (!field.value.trim()) apply();
        else timer = setTimeout(() => apply(1, true), 230);
    }

    function restore() {
        clearTimeout(timer);
        editing = composing = false;
        readUrl();
        render();
    }

    function focusResults(source) {
        // Keep a usable top arrow focused for repeated paging. Bottom controls
        // return to the beginning of the new results, without a full reload.
        if (!source || !pager.contains(source) || !source.hasAttribute("href") || pager.hidden) {
            count.tabIndex = -1;
            count.focus({preventScroll: true});
        }
        toolbar.scrollIntoView({block: "nearest"});
    }

    function followListLink(event) {
        if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey ||
            event.shiftKey || event.altKey) return;
        const link = event.target.closest("a[href]");
        if (!link || link.target || link.hasAttribute("download")) return;
        const reset = link.id === "clearFilters" || (empty.contains(link) && link.href === form.action);
        const remove = active.contains(link);
        const typeCount = link.classList.contains("type-count");
        if (!reset && !remove && !typeCount && !pager.contains(link) && !pagination.contains(link)) return;
        event.preventDefault();
        const params = new URL(link.href).searchParams;
        if (reset) field.value = "";
        if (typeCount) {
            // Back should restore the breakdown the reader just clicked, even on a later page.
            history.replaceState({...history.state, breakdown: true}, "", location.href);
            breakdown.click();
            field.value = params.get("q") || "";
        }
        if (remove || reset || typeCount) readFilters(params);
        apply(Number(params.get("page")) || 1);
        if (compact.matches) showFacets(false);
        if (reset) field.focus();
        else focusResults(link);
    }

    function changeFacets() {
        // The Flask index still applies its selections via form submission.
        if (!pageSuffix || !studies) return;
        const pastCount = count.getBoundingClientRect().top < 0;
        apply();
        if (!compact.matches && pastCount) toolbar.scrollIntoView({block: "start"});
    }

    async function initialize() {
        const initialYears = years.get();
        if (query || checked.length || required.length || hasYears() || location.search.includes("page=")) {
            results.replaceChildren();
            count.textContent = "Loading studies…";
            pager.hidden = pagination.hidden = true;
        }
        studies = await loadStudies();
        // The user may already have changed the form while the index loaded.
        if (field.value.trim() !== query || choices.some(input => input.checked !== checked.includes(input))
            || years.get().some((year, i) => year !== initialYears[i])) {
            apply();
        } else render();
        form.classList.add("live");
        field.addEventListener("compositionstart", () => { composing = true; clearTimeout(timer); });
        field.addEventListener("compositionend", event => { composing = false; queueSearch(event); });
        field.addEventListener("input", queueSearch);
        field.addEventListener("blur", () => { editing = false; });
        facets.addEventListener("change", changeFacets);
        form.addEventListener("submit", event => {
            event.preventDefault();
            if (composing) return;
            apply();
            if (compact.matches && !facets.hidden) {
                showFacets(false);
                toggle.focus();
            }
        });
        form.addEventListener("click", followListLink);
        window.addEventListener("popstate", event => {
            restore();
            if (Boolean(event.state?.breakdown) !== (breakdown.getAttribute("aria-expanded") === "true")) {
                breakdown.click();
            }
        });
        download.addEventListener("click", event => {
            event.preventDefault();
            if (!composing && field.value.trim() !== query) apply();
            if (matching.length) downloadCsv(matching);
        });
    }

    initialize().catch(() => {
        document.querySelector(".study-list").replaceChildren();
        document.querySelector(".pager").hidden = document.querySelector(".pagination").hidden = true;
        document.querySelector("#resultCount").textContent = "Study index unavailable. Reload this page to try again.";
    });
})();
