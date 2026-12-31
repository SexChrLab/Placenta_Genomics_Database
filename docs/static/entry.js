(() => {
    const record = document.querySelector(".record");
    const neighbors = record.querySelector(".neighbors");
    const chapters = [...record.querySelectorAll(".chapter")];
    const openChapters = new Set();

    // After a long passage collapses, keep its disclosure within reach.
    record.addEventListener("toggle", event => {
        const note = event.target;
        if (!note.matches(".long-text") || note.open) return;
        const control = note.querySelector("summary");
        if (control.getBoundingClientRect().bottom < 0) {
            control.scrollIntoView({block: "center"});
        }
    }, true);

    // Compare the same section across records without changing any filters.
    // The return link keeps its own result-row fragment.
    function updateNeighbors() {
        for (const link of neighbors.querySelectorAll("a[href]")) link.hash = location.hash;
    }
    // Both old view bookmarks and direct links to the section still work.
    function showSection() {
        const key = location.hash.replace(/^#(view-)?/, "");
        const chapter = chapters.find(item => item.id === key);
        if (chapter) {
            openChapters.delete(chapter);
            openChapters.add(chapter);
            chapter.open = true;
            chapter.scrollIntoView({block: "start"});
        }
        updateNeighbors();
    }
    window.addEventListener("hashchange", showSection);
    showSection();
    for (const chapter of chapters) {
        chapter.addEventListener("toggle", () => {
            if (chapter.open) openChapters.add(chapter);
            else openChapters.delete(chapter);
            const key = location.hash.replace(/^#(view-)?/, "");
            if (chapter.open && chapter.id === key) return;
            if (!chapter.open && chapter.id !== key) return;
            const active = [...openChapters].pop();
            history.replaceState(history.state, "", location.pathname + location.search +
                (active ? "#view-" + active.id : ""));
            updateNeighbors();
        });
    }

    // datasets.js resolves neighbors for other repositories. Flask resolves
    // GEO filters on the server, so only the static GEO reader needs this index.
    const {siteBase, pageSuffix} = document.body.dataset;
    if (!pageSuffix || !record.dataset.id) return;
    const id = Number(record.dataset.id);
    const back = record.querySelector(".back-link");
    const params = new URLSearchParams(location.search);
    const pageSize = 25;
    function queryAt(position) {
        const page = Math.floor(position / pageSize) + 1;
        const query = new URLSearchParams(params);
        if (page > 1) query.set("page", page);
        else query.delete("page");
        return query.toString();
    }

    async function setNeighbors() {
        const keys = ["organism", "trimester", "data_type", "library_strategy", "country", "evidence",
                      "age_reported", "sex_reported"];
        const term = (params.get("q") || "").trim().toLowerCase();
        const groups = keys.filter(key => params.has(key)).map(key => [key, params.getAll(key)]);
        for (const type of params.getAll("required_type")) groups.push(["data_type", [type]]);
        if (!term && !groups.length && !["period", "from_year", "to_year"].some(key => params.has(key))) return;
        neighbors.hidden = true;
        back.search = location.search;
        const studies = await loadStudies();
        const years = studies.map(study => study.submission_year);
        const bounds = AtlasYears.read(params, Math.min(...years), Math.max(...years));
        const search = AtlasNames.search(term);
        const matches = studies.filter(study =>
            AtlasYears.matches(study.submission_year, bounds) && search.matches(study, study.search) &&
            groups.every(([key, selected]) =>
                selected.some(value => study.filters[key].includes(value))));
        const position = matches.findIndex(study => study.object_id === id);
        if (position < 0) return;
        back.search = queryAt(position);
        for (const [name, offset] of [[".previous", -1], [".next", 1]]) {
            const link = neighbors.querySelector(name);
            const other = matches[position + offset];
            link.hidden = !other;
            if (other) {
                link.href = siteBase + "entry/" + other.object_id + pageSuffix;
                link.search = queryAt(position + offset);
            }
        }
        updateNeighbors();
        neighbors.hidden = matches.length < 2;
    }
    setNeighbors().catch(() => { neighbors.hidden = true; });
})();
