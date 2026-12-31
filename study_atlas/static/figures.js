(() => {
    const byId = id => document.getElementById(id);
    const paper = JSON.parse(byId("paper-data").textContent);
    const { siteBase, pageSuffix } = document.body.dataset;
    const format = n => n.toLocaleString("en-US");
    const counted = (n, one, many) => format(n) + " " + (n === 1 ? one : many);
    const countData = n => counted(n, "dataset", "datasets");
    function element(tag, value, cls) {
        const node = document.createElement(tag);
        if (value != null) node.textContent = value;
        if (cls) node.className = cls;
        return node;
    }

    const matches = byId("figure-matches");
    function hideMatches() {
        matches.hidden = true;
        byId("match-rows").replaceChildren();
    }
    function showMatches(rows, title, description) {
        hideMatches();
        byId("match-title").textContent = title;
        byId("match-description").textContent = description;
        const more = byId("more-matches");
        let start = 0;
        function append() {
            const batch = rows.slice(start, start + 8);
            let first;
            for (const row of batch) {
                const li = element("li");
                const link = element("a");
                link.href = siteBase + row.loc + pageSuffix;
                link.append(element("span", row.title || row.id), element("small", row.repo + " · " + row.id));
                li.append(link);
                byId("match-rows").append(li);
                if (!first) first = link;
            }
            if (start && first) first.focus();
            start += batch.length;
            more.hidden = start >= rows.length;
            more.textContent = "Show " + Math.min(8, rows.length - start) + " more";
        }
        more.onclick = append;
        append();
        matches.hidden = false;
        byId("match-title").focus({preventScroll:true});
        matches.scrollIntoView({block:"start"});
    }
    byId("close-matches").onclick = () => {
        hideMatches();
        byId("year-open").focus({preventScroll:true});
        byId("figures").scrollIntoView({block:"nearest"});
    };

    // Figure 2. Draw bars using one common scale within the selected repository.
    const repo = byId("year-repo"), year = byId("year"), bars = byId("year-bars");
    const groups = new Map();
    for (const row of paper) groups.set(row.repo, (groups.get(row.repo) || 0) + 1);
    for (const [name] of [...groups].sort((a,b) => b[1] - a[1])) repo.add(new Option(name, name));
    function drawYears() {
        hideMatches();
        const rows = paper.filter(row => !repo.value || row.repo === repo.value);
        const dates = Array.from({length:24}, (_, i) => 2002 + i);
        const years = dates.map(date => rows.filter(row => row.year === date));
        const peak = Math.max(...years.map(group => group.length));
        const peakYear = dates[years.findIndex(group => group.length === peak)];
        const initial = year.value && years[year.value - 2002]?.length ? Number(year.value) : peakYear;
        byId("timeline-title").textContent = countData(rows.length) + " · 2002–2025";
        year.replaceChildren();
        bars.replaceChildren();
        const choose = date => {
            hideMatches();
            year.value = String(date);
            for (const button of bars.children) {
                const current = button.value === year.value;
                button.setAttribute("aria-pressed", String(current));
                button.tabIndex = current ? 0 : -1;
            }
            const subset = years[date - 2002];
            const samples = subset.reduce((sum,row) => sum + (row.sample || 0), 0);
            const label = repo.value === "GEO" ? counted(samples, "recorded sample", "recorded samples") : "";
            byId("annual-samples").textContent = label;
            const open = byId("year-open");
            open.textContent = "View " + countData(subset.length) + " →";
            open.onclick = () => showMatches(subset, countData(subset.length) + " in " + date,
                repo.selectedOptions[0].text);
            byId("year-update").textContent = date + ", " + countData(subset.length) + (label ? ", " + label : "");
        };
        dates.forEach((date, i) => {
            const n = years[i].length;
            const button = element("button");
            button.type = "button";
            button.value = date;
            button.disabled = !n;
            if (n) year.add(new Option(date, date));
            button.setAttribute("aria-label", date + ", " + countData(n));
            button.style.setProperty("--size", (100 * n / peak) + "%");
            const caption = i === 0 || date % 5 === 0 ? date : "";
            const count = element("span", n);
            count.dataset.date = date;
            button.append(count, element("i"), element("small", caption));
            button.onclick = () => choose(date);
            button.onkeydown = e => {
                const step = {ArrowLeft:-1,ArrowRight:1}[e.key];
                if (!step) return;
                e.preventDefault();
                let index = i + step;
                while (years[index] && !years[index].length) index += step;
                if (years[index]) {
                    choose(dates[index]);
                    bars.children[index].focus();
                }
            };
            bars.append(button);
        });
        year.onchange = () => choose(Number(year.value));
        choose(initial);
    }
    repo.onchange = drawYears;

    const index = byId("figure-nav");
    const original = byId("original-picker");
    const species = byId("species");
    const gallery = byId("originals");
    const timeline = byId("figure-2");
    const originals = Array.from(gallery.querySelectorAll("figure"));
    const figures = byId("figures");
    // Keep previous links to the reporting and condition charts useful.
    const previous = new Map([["reporting", "original-4"], ["figure-4", "original-4"], ["figure-5", "original-5"]]);

    function showChart(view) {
        hideMatches();
        species.hidden = view !== species;
        timeline.hidden = view !== timeline;
        for (const link of index.children) {
            if (link.hash === "#" + view.id) link.setAttribute("aria-current", "true");
            else link.removeAttribute("aria-current");
        }
    }

    function showOriginal() {
        for (const fig of originals) fig.hidden = fig.id !== "original-" + original.value;
        const name = original.selectedOptions[0].text;
        byId("original-name").textContent = name;
        byId("figure-update").textContent = name;
    }

    function navigate(hash, push) {
        const key = previous.get(hash) || hash;
        const image = originals.find(fig => fig.id === key);
        const paperView = image || key === gallery.id;
        if (!paperView && ![species.id, timeline.id, figures.id].includes(key)) return;
        if (push && location.hash !== "#" + key) {
            history.pushState(null, "", "#" + key);
            document.querySelectorAll(".reading").forEach(node => { node.hidden = true; });
        }
        if (paperView) {
            if (image) original.value = image.id.slice("original-".length);
            showOriginal();
        } else {
            showChart(key === species.id ? species : timeline);
        }
        const section = paperView ? gallery : figures;
        const top = section.getBoundingClientRect().top;
        if (!push || top < 0 || top > window.innerHeight * .35) {
            section.scrollIntoView({block:"start"});
        }
    }

    index.addEventListener("click", event => {
        const link = event.target.closest("a");
        if (!link || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        navigate(link.hash.slice(1), true);
    });
    function chooseOriginal() {
        navigate("original-" + original.value, true);
    }
    // Follow manuscript order, including the jump from Figure 6 to S2.
    function stepOriginal(direction) {
        const total = original.options.length;
        original.selectedIndex = (original.selectedIndex + direction + total) % total;
        chooseOriginal();
    }
    byId("original-prev").onclick = () => stepOriginal(-1);
    byId("original-next").onclick = () => stepOriginal(1);
    original.onchange = chooseOriginal;
    document.addEventListener("keydown", event => {
        if (event.defaultPrevented || event.altKey || event.ctrlKey ||
            event.metaKey || event.shiftKey || event.isComposing) return;
        if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
        if (event.target !== document.body && !gallery.contains(event.target)) return;
        if (event.target.isContentEditable || event.target.closest("select, input, textarea")) return;
        const bounds = gallery.getBoundingClientRect();
        if (bounds.top >= window.innerHeight || bounds.bottom <= 0) return;
        event.preventDefault();
        stepOriginal(event.key === "ArrowLeft" ? -1 : 1);
    });
    index.hidden = byId("original-controls").hidden = false;
    drawYears();
    showChart(species);
    showOriginal();
    window.addEventListener("hashchange", () => navigate(location.hash.slice(1), false));
    navigate(location.hash.slice(1), false);
})();
