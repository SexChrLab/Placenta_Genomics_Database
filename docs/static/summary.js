// Count each GEO series once per data type, across the entire search result.
(() => {
    const toggle = document.getElementById("breakdownToggle");
    const figure = document.getElementById("resultsBreakdown");
    const common = document.getElementById("commonTypes");
    const more = document.getElementById("moreTypes");
    const expand = figure.querySelector("button");
    const format = n => n.toLocaleString("en-US");
    const data = document.getElementById("breakdownData");
    let summary = data ? JSON.parse(data.textContent) : null;
    let records;

    function summarize(matches) {
        const types = Object.create(null);
        for (const study of matches) {
            const values = study.filters.data_type;
            for (const name of new Set(values.length ? values : ["Unrecorded"])) {
                types[name] = (types[name] || 0) + 1;
            }
        }
        return {total: matches.length, types};
    }

    function studiesWithType(name) {
        const url = new URL(location.href);
        url.hash = "";
        const params = url.searchParams;
        params.delete("page");
        const selected = params.getAll("data_type");
        // Sidebar checkboxes are alternatives. A co-occurring assay in an
        // already filtered breakdown must narrow that set, not broaden it.
        if (params.getAll("required_type").includes(name)) return url;
        if (name === "Unrecorded" || (selected.length && !selected.includes(name))) {
            params.append("required_type", name);
        } else {
            params.set("data_type", name);
        }
        return url;
    }

    function typeRow([name, n], largest) {
        // GEO names pair the measurement with the method, e.g. "Expression profiling by array".
        const [type, method] = name.split(/ (?:profiling )?by /);
        const row = document.createElement("tr");
        const heading = document.createElement("th");
        heading.scope = "row";
        heading.textContent = type;
        row.append(heading);
        const assay = row.insertCell();
        if (method) {
            const label = method.replace("high throughput sequencing", "sequencing");
            assay.textContent = label[0].toUpperCase() + label.slice(1);
        }
        const count = document.createElement("a");
        count.className = "type-count";
        count.href = studiesWithType(name);
        const size = format(n) + (n === 1 ? " study" : " studies");
        count.setAttribute("aria-label", size + " with " + name);
        row.insertCell().append(count);
        const bar = document.createElement("i");
        bar.setAttribute("aria-hidden", "true");
        bar.style.width = 100 * n / largest + "%";
        count.append(bar, format(n));
        return row;
    }

    function showMore(open) {
        more.hidden = !open;
        expand.setAttribute("aria-expanded", String(open));
        expand.textContent = open ? "Show fewer" : "Show more";
    }

    function draw() {
        const {total, types} = summary;
        const size = format(total) + (total === 1 ? " study" : " studies");
        document.getElementById("breakdownTotal").textContent = "Data types in " + size;
        const sorted = Object.entries(types).sort(([a, x], [b, y]) => y - x || a.localeCompare(b));
        const rows = sorted.map(entry => typeRow(entry, sorted[0][1]));
        common.replaceChildren(...rows.slice(0, 4));
        more.replaceChildren(...rows.slice(4));
        expand.hidden = rows.length <= 4;
        if (expand.hidden) showMore(false);
        const overlaps = sorted.reduce((sum, pair) => sum + pair[1], 0) > total;
        const note = document.getElementById("breakdownNote");
        note.hidden = !overlaps;
        note.textContent = overlaps ? "A study can include more than one data type." : "";
    }

    function update() {
        toggle.hidden = !(summary ? summary.total : records?.length);
        figure.hidden = toggle.hidden || toggle.getAttribute("aria-expanded") !== "true";
        if (figure.hidden) return;
        if (!summary) summary = summarize(records);
        draw();
    }

    expand.addEventListener("click", () => showMore(more.hidden));
    toggle.addEventListener("click", () => {
        toggle.setAttribute("aria-expanded", String(figure.hidden));
        update();
    });

    if (data) {
        update();
    } else {
        window.updateBreakdown = matches => {
            records = matches;
            summary = null;
            update();
        };
    }
})();
