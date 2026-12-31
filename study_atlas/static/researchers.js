// Match one listed person at a time. The Flask equivalent lives in researchers.py.
const AtlasNames = (() => {
    const latin = {"ß": "ss", "ı": "i", "ø": "o", "ł": "l", "đ": "d"};
    const words = value => value.toLowerCase().replace(/[ßıøłđ]/gu, c => latin[c]).normalize("NFKD")
        .replace(/[\p{M}'’]/gu, "").match(/[\p{L}\p{N}]+/gu) || [];
    const credentials = /(?:,\s*|\s+)(?:M\.?D|Ph\.?D|RN|Jr|Sr)\.?(?=\s*[,;]|$)/gi;
    const scope = /^name:\s*/i;

    function search(query) {
        const namesOnly = scope.test(query);
        const input = query.replace(scope, "");
        const terms = words(input.replace(credentials, "")).filter(s => !["dr", "prof", "lab", "labs", "laboratory"].includes(s))
            .sort((a, b) => (a.length === 1) - (b.length === 1));
        const full = terms.filter(s => s.length > 1).length;
        const term = query.toLowerCase();
        const cache = new Map();

        function matchesName(name) {
            if (!full || input.includes("@")) return false;
            const parts = words(name);
            for (const word of terms) {
                let i = parts.indexOf(word);
                if (i < 0 && word.length === 1) {
                    // Two full words matched. A middle initial may be missing in the source.
                    if (!parts.length && full === 2 && terms.length === 3) return true;
                    i = parts.findIndex(part => part.startsWith(word));
                }
                if (i < 0) return false;
                parts.splice(i, 1);
            }
            return true;
        }

        function label(row) {
            if (!cache.has(row)) {
                const person = row.researchers.find(([name]) => matchesName(name));
                cache.set(row, person ? person.join(" · ") : "");
            }
            return cache.get(row);
        }

        function matches(row, text) {
            return (!namesOnly && text.includes(term)) || Boolean(label(row));
        }

        // Cross-index counts are per accession, even for multiple matching people.
        function links(total, people) {
            const refine = document.getElementById("name-scope");
            const other = document.getElementById("other-names");
            const directory = document.getElementById("other-researchers");
            refine.hidden = !namesOnly && (!people || people === total);
            if (!refine.hidden) {
                const url = new URL(location.href);
                url.searchParams.delete("page");
                url.hash = "";
                url.searchParams.set("q", namesOnly ? input : "name:" + input);
                refine.href = url;
                refine.textContent = namesOnly ? "Search all fields" :
                    "Limit to " + people + (people === 1 ? " name match" : " name matches");
            }
            const n = full ? JSON.parse(directory.textContent).filter(group => group.some(matchesName)).length : 0;
            other.hidden = !n;
            if (n) {
                const url = new URL(other.href);
                url.searchParams.set("q", "name:" + input);
                other.href = url;
                other.textContent = n + (n === 1 ? " name match in " : " name matches in ") + other.dataset.index + " →";
            }
            other.parentElement.hidden = refine.hidden && other.hidden;
        }

        function showLinks(rows) {
            links(rows.length, full ? rows.filter(row => label(row)).length : 0);
        }

        function showMatch(article, row, fragment) {
            const link = article.querySelector(".matched-person");
            link.textContent = label(row);
            link.hidden = !link.textContent;
            if (!link.hidden) link.href = article.querySelector(".study-title").href + fragment;
        }

        return {matches, showLinks, showMatch, links};
    }

    return {search};
})();
