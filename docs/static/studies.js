// Both results and record navigation must interpret missing metadata alike.
async function loadStudies() {
    const response = await fetch(document.body.dataset.siteBase + "data/studies.json?v=atlas-21");
    if (!response.ok) throw new Error("Could not load study index");
    const studies = await response.json();
    for (const {filters} of studies) {
        if (!filters.organism.length) filters.organism.push("Unrecorded");
        if (!filters.data_type.length) filters.data_type.push("Unrecorded");
    }
    return studies;
}
