# Analysis of trends in the placenta database

This directory contains code, figures, and supplementary material for analyzing trends in the placenta database: placenta-related omics studies submitted to public data repositories between 2002 and 2025.

```
.
├── geo_completed_sheet.xlsx                      # input data (GEO)
├── Final_repository_metadata_combined_dbs.xlsx   # input data (other repositories)
├── Additional_db_ai_answers.xlsx                 # input data (AI answers for other repositories)
├── code/
│   ├── *.R                                       # one script per figure panel
│   └── files_used_in_code/                       # lookup tables and other files used by the scripts
│       ├── Geo Sum/                              # GEO search results for each tissue
│       └── Tissue_Repository_Database/           # study lists for each tissue in the other repositories
├── figures/                                      # figures for the paper (.ai, .pdf, .png)
└── supplementary/                                # supplementary figures and tables for the paper
```

## Input data

Most scripts read the spreadsheets from the top level of this directory. Each script sets the working directory with a `setwd()` line at the top (under the comment "Change to the folder containing the data files"). Change it to the location of this `trends_analysis` folder on your computer.

* *geo_completed_sheet.xlsx* (GEO entries, "Answers" sheet; last downloaded 11-04-2026)
* *Final_repository_metadata_combined_dbs.xlsx* (entries from the other repositories, one sheet per repository; last downloaded 11-06-2026)
* *Additional_db_ai_answers.xlsx* (AI answers for the papers linked to entries in the other repositories, one sheet per repository; last downloaded 12-21-2026)

The tissue comparison (`placenta_vs_other_tissues.R`) uses its own search results, which are in `code/files_used_in_code/` (see below).

## Code

The `code/` directory contains one R script per figure (or set of related figures). Each script reads and cleans the input spreadsheets, then writes its plots to `figures/` (or `supplementary/` for supplementary figures and tables). The scripts save "_raw" plots (.png and .pdf), which were then finalized in Adobe Illustrator.

| Script | Paper figure or table | What it makes | Main outputs |
|---|---|---|---|
| `placenta_vs_other_tissues.R` | Figure 1A, Supplementary Figure 2 | Stacked bar charts of human and non-human studies for placenta compared to other vital organs and reproductive tissues: GEO (main figure) and dbGaP, PRIDE, MassIVE, Metabolomics Workbench, and MetaboLights (supplementary) | `figures/geo_tissue_comparison_raw`, `supplementary/<repository>_tissue_comparison_raw` |
| `summary_repositories_pie.R` | Figure 1B | Pie-donut chart of studies by repository, with molecule type in the outer ring | `figures/placenta_omics_database_pie_donut_raw` |
| `studies_by_year.R` | Figure 2 | Bar chart of placenta-related entries by year and repository (A), and of reported placenta samples by year with the average sample size per study (B) | `figures/placenta_omics_studies_by_repo_raw`, `figures/placenta_geo_samples_raw` |
| `genomic_assays_over_time.R` | Figure 3, Supplementary Tables 1 and 2 | Datasets per year for each molecular category, split by assay type (A), and cumulative datasets over time (B) | `figures/placenta_omics_assays_by_year_raw`, `figures/placenta_omics_assays_cumulative_raw`, `supplementary/placenta_omics_assay_counts.xlsx`, `supplementary/placenta_omics_assay_counts_repositories.xlsx` |
| `summary_geo_ai_bar.R` | Figure 4, Supplementary Figure 3 | Bar charts of how complete the study, pregnancy, and fetal information is for GEO entries (information from GEO and from AI), plus the same completeness bars for the other repositories | `figures/geo_bar_summary_raw`, `figures/ai_bar_summary_raw`, `supplementary/repositories_bar_summary_raw`, `supplementary/ai_repositories_bar_summary_raw` |
| `pregnancy_complications.R` | Figure 5 | Stacked bar charts (human vs. non-human) of the pregnancy complications, and the maternal conditions that could increase risk for pregnancy complications, studied in GEO placenta datasets | `figures/pregnancy_complications_raw`, `figures/chronic_complications_raw` |
| `organism_placenta_research.R` | Figure 6A, Supplementary Tables 3 and 4 | Pie chart of organisms (all organisms used in 2 or more datasets), and tables of the organisms in the pie and the "Other" organisms | `figures/organisms_plot_raw`, `supplementary/2_or_more_organisms.xlsx`, `supplementary/other_counts.xlsx` |
| `geographic_placenta_research_distribution.R` | Figure 6B | World map of the organizations where placenta studies are conducted | `figures/placenta_omics_map_raw` |

### Order of running

Most scripts can be run independently, because the files they depend on are included in `code/files_used_in_code/`. If you are rebuilding those files:

* `organism_placenta_research.R` creates *data_organism.xlsx*, which `geographic_placenta_research_distribution.R` and `pregnancy_complications.R` read, so run the organism script first.
* `genomic_assays_over_time.R`, `geographic_placenta_research_distribution.R`, and `summary_repositories_pie.R` use lookup tables that were labeled by hand. The script writes the blank lookup table, and the `_filled` version is read back in.

### files_used_in_code

The `code/files_used_in_code/` directory contains files that are only used by the scripts and are not part of the paper.

* **Lookup tables for manual labeling.** A script writes a table of unique values to be labeled by hand, and then reads back the `_filled` version: *combined_assay_lookup_to_label(_filled).xlsx* and *assay_entry_lookup_to_label(_filled).xlsx* (assay types) and *org_lookup_nonGEO(_filled).xlsx* (organizations).
* **Cleaned data.** *data_organism.xlsx* (standardized organism names for each entry) and *org_coords.xlsx* (coordinates for each organization, used for the map).
* **Pregnancy complications.** *complication_categories.csv* is the list of complication terms exported for manual categorizing, and *complication_categories_human_nothuman.csv* is the categorized version read by `pregnancy_complications.R`.
* **Geo Sum/** contains the GEO summary text file for each tissue (GEO searches last downloaded 07-30-2026). The search terms are in the header of `placenta_vs_other_tissues.R`.
* **Tissue_Repository_Database/** contains the cleaned list of studies for each tissue in dbGaP (*DbGap*), PRIDE (*PRIDE_Rebuilt*), MassIVE (*MassIVE_Cleaned_Results*), Metabolomics Workbench, and MetaboLights (searches last downloaded 11-24-2026), used for Supplementary Figure 2. Only the files read by `placenta_vs_other_tissues.R` are included.

## Figures

The `figures/` directory contains the final figures for the paper (*Figure 1* to *Figure 6*) as .ai (the Illustrator versions), .pdf, and .png files. Each figure was assembled in Illustrator from the "_raw" plots made by the scripts above, which are also in this directory.

* **Figure 1.** A) Number of datasets of human and non-human samples from multiple tissues submitted to GEO. B) Proportion of placenta datasets submitted between 2002 and 2025 to GEO, PRIDE, MassIVE, Metabolomics Workbench, dbGaP, and MetaboLights
* **Figure 2.** A) Number of placenta-related entries submitted to six public data repositories. B) Total number of placenta samples in placenta-related GEO entries.
* **Figure 3.** A) Number of placenta datasets submitted each year, grouped by extracted molecule and assay category. B) Cumulative number of datasets over time for each assay category.
* **Figure 4.** Availability of study information and pregnancy and fetal characteristics in our database from GEO placenta datasets submitted between 2002 and 2025.
* **Figure 5.** Pregnancy complications and maternal risk conditions in GEO placenta datasets submitted between 2002 and 2025.
* **Figure 6.** A) Organisms represented in placenta-related datasets. B) Location of the institution that submitted each dataset.

## Supplementary

The `supplementary/` directory contains the supplementary figures and tables for the paper.

**Supplementary figures**

* *Supplementary Figure 2* (.ai, .pdf, .png) compares the number of human and non-human studies for placenta and other tissues in PRIDE, Metabolomics Workbench, MassIVE, dbGaP, and MetaboLights. It was assembled in Illustrator from the raw plots *\<repository\>_tissue_comparison_raw* (.pdf, .png), which are made by `placenta_vs_other_tissues.R`.
* *Supplementary Figure 3* (.ai, .pdf, .png) is the completeness summary for the non-GEO repositories: the information available in each repository, and the information assessed using AI. It was assembled in Illustrator from the raw plots *repositories_bar_summary_raw* and *ai_repositories_bar_summary_raw* (.pdf, .png), which are made by `summary_geo_ai_bar.R`.

**Supplementary tables** (.xlsx)

* *Supplementary Table 1* gives the number of datasets for each assay type and molecule type (from `genomic_assays_over_time.R`, *placenta_omics_assay_counts*).
* *Supplementary Table 2* gives the number of datasets in each repository for each molecular category (from `genomic_assays_over_time.R`, *placenta_omics_assay_counts_repositories*).
* *Supplementary Table 3* lists the organisms shown in the organism pie chart, with the number of datasets and the percent of total datasets (from `organism_placenta_research.R`, *2_or_more_organisms*).
* *Supplementary Table 4* lists the species grouped as "Other" in the organism pie chart, with the number of datasets and placenta type (from `organism_placenta_research.R`, *other_counts*).

The tables written by the scripts (names in parentheses above) were formatted and renamed by hand to make the numbered supplementary tables.
