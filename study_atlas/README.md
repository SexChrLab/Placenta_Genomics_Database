# Placenta Study Atlas

The Atlas indexes placental omics studies in GEO, dbGaP, MassIVE, MetaboLights,
Metabolomics Workbench and PRIDE. It connects each accession to its repository
record, study contacts and available publication evidence.

Use this folder alongside [the lab's annotated workbooks](https://github.com/SexChrLab/Placenta_Genomics_Database/tree/main/repository_entries).
The website runs from static files. Python prepares the data and renders the
pages before publication. Visitors can search, filter, download CSV files and
explore the figures entirely in their browser.

## Build and preview locally

Use Python 3.9 or later. Run the following commands from `study_atlas/` with
`GEO_entries.xlsx` and `Other_repositories_entries.xlsx` in the neighboring
`repository_entries/` directory. For workbooks stored elsewhere, add
`--entries /path/to/workbooks` to the preparation command.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python prepare_data.py
python generate_static_site.py
python check_site.py
python preview.py --port 5294
```

Open the [local Atlas](http://127.0.0.1:5294/Placenta_Genomics_Database/).
Stop the preview with Ctrl+C. These commands run locally and have no deployment step.

The first command that reads the workbooks creates `private/geo_lab.db` and
`private/data/repositories.json`. The generator writes a separate `dist/` directory.
Both commands require a fresh output directory so they cannot replace an existing release.
To reuse prepared inputs, skip preparation. Set `ATLAS_INPUT_DIR` to the directory
containing `geo_lab.db` and `data/` if they are stored outside `private/`.

For another build from the same inputs, choose a fresh name and pass the same
path to the checker and preview.

```sh
python generate_static_site.py --output build/review
python check_site.py --public build/review
python preview.py --public build/review --port 5294
```

## What belongs where

| Files | Purpose |
| --- | --- |
| `prepare_data.py`, `import_geo.py`, `import_datasets.py` | Read the two reviewed workbooks, check evidence and retain accession links. |
| `database.py`, `datasets.py`, `study_contacts.py`, `researchers.py` | Query the catalogs and format study records, search names and contact roles. |
| `study_figure.py`, `paper_figures.py` | Create the species map, annual counts and offline comparisons. |
| `templates/`, `static/` | Page layouts, browser interactions, styles, logo, fonts and eight original figures. |
| `atlas_config.py`, `generate_static_site.py`, `check_site.py`, `preview.py` | Configure the project path, build the website, verify local links and serve a local preview. |
| `app.py`, `suggestions.py` | Run Flask locally and optionally collect suggestions in a separate private queue. |
| `tests/` | Check the import rules, site build, search, contacts, record pages, figures and suggestions. |

### Reference files in `data/`

- `geo_headers.csv` records the expected Answers and Evidence column order.
- `geo_urls.csv` reserves 2,325 numeric page IDs for active and archived GEO
  accessions. Never reuse a retired ID for a different study.
- `organisms.csv` contains the taxon-to-name pairs used by the GEO importer,
  extracted from `trends_analysis/supplementary/data_organism.csv`.
- `source_coverage.csv` records accession, paper keys, review status, coverage
  and omitted source labels for the five other repositories. It is a reduced
  extract of `repository_available_preflight.csv`. It excludes request logs,
  error details and prompt sizes.
- `figure_conditions.json` maps GEO accessions to the reviewed categories
  used in the Figure 5 comparison. The site displays the original paper figures.

## Check the results

```sh
python -m unittest discover -s tests
node tests/check_page_input.js
```

The Python suite skips catalog-dependent tests when the inputs are absent.
Prepare the catalogs first for the full suite. Node.js is only needed for the
browser control test. The separate `check_site.py` command checks the generated
files, local links, base path and search indexes offline. It does not contact
external repositories.

| December 2026 collection | All dates | Paper period 2002–2025 |
| --- | ---: | ---: |
| GEO series | 1,563 | 1,537 |
| Other repository accessions | 340 | 324 |
| Total | 1,903 | 1,861 |

The GEO workbook links 1,200 series to 37,408 evidence rows. Of those series,
1,193 fall within the paper period. Multiple excerpts may support one answer.
Of 340 other accessions, 189 have annotations and 90 of those have partial
source coverage. The Atlas uses the release year when a submission date is
unavailable, including for dbGaP. The 762 archived GEO links are excluded
from search results and totals.

### Updating the data

Start from the new reviewed workbooks. For subsequent releases, provide the
previous catalog to preserve new IDs issued since the bundled URL map.
Update the source coverage file when its accession set, paper keys or coverage
changes. The importer checks the keys and publication links. It does not run
the extraction pipeline.

```sh
python prepare_data.py --entries ../repository_entries --previous private/geo_lab.db \
    --coverage data/source_coverage.csv --output private/candidate
ATLAS_INPUT_DIR=private/candidate python generate_static_site.py --output build/candidate
python check_site.py --public build/candidate
```

Review changes to the counts, accession map, coverage and test expectations
before adopting a new release. The stand-alone importers also accept a
replacement organism table or an independent metadata workbook for comparison.

## Study Atlas website on GitHub Pages

The `main` branch contains both the editable source in `study_atlas/` and the
generated website in [`docs/`](../docs/). Edit the source and rebuild the site
when data, figures or templates change. The generated files include individual
record pages and the search indexes. The site does not need a Python server.

To preview the committed website, run these commands from `study_atlas/`.

```sh
python check_site.py --public ../docs
python preview.py --public ../docs --port 5294
```

To update the site, prepare and check a fresh build as described above.
Replace the contents of `docs/` with the reviewed build, including `.nojekyll`,
and check the resulting directory again. Commit the source and generated files
together on `main`. Updating a workbook alone does not regenerate the site.

When the lab is ready to publish, a maintainer can open **Settings → Pages**,
choose **Deploy from a branch**, select **main** and **/docs**, and save.
After that, changes to `docs/` on `main` update the public website.

The default project path is `/Placenta_Genomics_Database/`. Use the same
`--base-path` on the generator, checker and preview if the hosting path changes.
Only the contents of a reviewed static build belong at the site root. Keep
workbooks, local databases, the full catalog and the suggestion queue out of
the public site.

### Dataset suggestions

GitHub Pages serves the interactive site. On a static host, **Suggest a dataset**
saves a draft to the visitor's device. Collecting suggestions requires a separate
service. For local testing, `python preview.py --with-suggestions` enables a
private queue, or `python app.py` serves the Flask application at
[localhost](http://127.0.0.1:5000/). Both use `instance/suggestions.sqlite`
by default. Review pending entries with `python -m flask --app app suggestions list`.
Reviewing a submission does not add it to a workbook or publish it.

## Before a public release

Check the original manuscript images and captions against the accepted version.
Thirteen percentages in the current draft of Figure 4 differ from the workbook
calculation. The original image is preserved. Confirm the intended public
contact fields and quoted evidence on detail pages. The downloadable search
indexes exclude email addresses. The bundled Source Sans 3 fonts include
[their SIL Open Font License](static/SourceSans3-OFL.txt).
