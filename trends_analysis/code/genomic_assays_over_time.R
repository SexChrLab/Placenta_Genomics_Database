# ------------------------------------------------------------------------------
# Bar charts and cumulative line plot of placenta datasets by molecular category
# and assay type in public data repositories (between 2002 and 2025).
#
# Contents
#   1) Read in & clean up data
#   2) Make the lookup tables for manual labeling
#   3) Read in the labeled lookup tables & build the plot data
#   4) Datasets per year, one panel per molecular category
#   5) Cumulative datasets over time by molecular category
#   6) Count datasets for the supplementary tables

# Author: Nora Shefferman
# Last edited: 12-18-2026
# ------------------------------------------------------------------------------

# Data sheets last downloaded:
## geo_completed_sheet.xlsx 11-04-2026
## Final_repository_metadata_combined_dbs.xlsx 11-06-2026

# Install and load packages
library(readxl)
#install.packages("openxlsx")
library(openxlsx)
library(tidyverse)
#install.packages("ggrepel")
library(ggrepel)

# Set working directory
## Change to the folder containing the data files
setwd("~/Desktop/Placenta_Genomics_Database/trends_analysis")

# Create folders if they do not already exist
dir.create("figures", showWarnings = FALSE)
dir.create("supplementary", showWarnings = FALSE)
dir.create("code/files_used_in_code", showWarnings = FALSE, recursive = TRUE)

# ==============================================================================
#  1) Read in & clean up data
# ==============================================================================
# Read in the data freeze files
# GEO
## Use only the Answers tab, the Evidence tab does not have data entries
data_geo <- read_excel("geo_completed_sheet.xlsx", sheet = "Answers",
                       col_types = "text")
# Proteomics and other repositories
## Combine the different tabs into one data table and label the source tab
sheet_names <- excel_sheets("Final_repository_metadata_combined_dbs.xlsx")
data_protein <- sheet_names %>%
  set_names() %>%
  purrr::map(~ read_excel("Final_repository_metadata_combined_dbs.xlsx", sheet = .x,
                          col_types = "text")) %>%
  bind_rows(.id = "source_sheet")
# Combine the GEO and additional repository tables for downstream analysis
data_geo_clean <- data_geo %>%
  mutate(source_sheet = "geo", across(everything(), as.character))
data <- bind_rows(data_geo_clean, data_protein) %>%
  relocate(source_sheet, .before = everything())

# Clean up dates (same steps as studies_by_year.R)
data <- data %>%
  # Excel dates imported as text can appear as numbers such as "45860"
  # Convert those numbers to dates
  # Keep the original Submission date column for reference
  mutate(submission_date = case_when(
    str_detect(`Submission date`, "^[0-9]{5}(\\.[0-9]+)?$") ~
      as.character(as.Date(suppressWarnings(as.numeric(`Submission date`)),
                           origin = "1899-12-30")),
    TRUE ~ `Submission date`)) %>%
  # Handle dates such as 03/27/2021, Feb 23 2012, and 2025-07-22
  # Missing dates and literal ######## values become NA
  mutate(submission_date = as.Date(parse_date_time(
    submission_date, orders = c("mdy", "ymd", "ymd HMS", "mdy HMS"),
    locale = "C", tz = "UTC", quiet = TRUE))) %>%
  mutate(year = year(submission_date))

# ==============================================================================
#  2) Make the lookup tables for manual labeling
# ==============================================================================
# Each entry can list multiple data types, molecules, and library strategies.
# Split these fields to make candidate combinations for manual review.
# This makes all possible combinations within an entry, not confirmed pairs.
# Keep = FALSE should be used for combinations that are not supported.
expanded <- data %>%
  separate_rows(`Data type`, sep = "\\s*[,;|]\\s*") %>%
  separate_rows(`Extracted molecule`, sep = "\\s*[,;|]\\s*") %>%
  separate_rows(`Library Strategy`, sep = "\\s*[,;|]\\s*") %>%
  transmute(source_sheet,
            Entry_ID = `GEO Series ID (GSE___)`,
            year,
            Instrument_Model = `Instrument model`,
            Data_Type = str_squish(`Data type`),
            Extracted_Molecule = str_squish(`Extracted molecule`),
            Library_Strategy = str_squish(`Library Strategy`)) %>%
  # A trailing separator (e.g. "RNA-Seq;") leaves an empty piece, make it NA
  mutate(across(c(Data_Type, Extracted_Molecule, Library_Strategy),
                ~ na_if(.x, ""))) %>%
  distinct()

# Manual labeling guidance (both lookup tables):
# Molecule: DNA, RNA, Protein, or Metabolite
# Category: Methylation, Variant analysis, mRNA, smallRNA/miRNA, Protein, or
#           Metabolite
# Assay_Type: Array or Sequencing/spectral
#             (mass spectrometry and NMR count as Sequencing/spectral)
# If the fields (incl. instrument) do not show the assay, use N/A and Keep = FALSE
# Use N/A for Molecule/Category too if the molecule cannot be determined
# Keep: TRUE for supported combinations, FALSE for unsupported combinations
# Rows sharing a lookup combination must support the same assigned labels

# ------------------------------------------------------------------------------
# 2a) Combination lookup (one row per source + data type/molecule/strategy)
# ------------------------------------------------------------------------------
# Helper columns are for reference only while labeling:
#   n_entries   = how many entries have this combination
#   Example_IDs = up to 3 accessions to look up on the repository website
#   Instruments = instrument models listed by those entries (use these to decide
#                 the assay type)
assays_lookup <- expanded %>%
  group_by(source_sheet, Data_Type, Extracted_Molecule, Library_Strategy) %>%
  summarise(n_entries = n_distinct(Entry_ID),
            Example_IDs = paste(head(unique(Entry_ID), 3), collapse = "; "),
            Instruments = str_trunc(
              paste(sort(unique(na.omit(Instrument_Model))), collapse = "; "),
              250),
            .groups = "drop") %>%
  arrange(source_sheet, Data_Type, Extracted_Molecule, Library_Strategy) %>%
  mutate(Molecule = NA_character_,
         Category = NA_character_,
         Assay_Type = NA_character_,
         Keep = NA_character_)

# Export the lookup table for manual editing (only writes it the first time, so
# it won't overwrite anything)
# Save a copy with _filled in the filename
if (!file.exists("code/files_used_in_code/combined_assay_lookup_to_label.xlsx")) {
  write.xlsx(assays_lookup, "code/files_used_in_code/combined_assay_lookup_to_label.xlsx")
}

# ------------------------------------------------------------------------------
# 2b) Entry lookup for entries with no data type, molecule, or strategy
# ------------------------------------------------------------------------------
# These entries cannot be labeled by combination (all blanks look the same),
# so label them one by one using the title, instrument, and repository website.
# Currently this is the 35 MassIVE entries with a blank Data type.
entry_lookup <- data %>%
  filter(is.na(`Data type`), is.na(`Extracted molecule`),
         is.na(`Library Strategy`)) %>%
  transmute(source_sheet,
            Entry_ID = `GEO Series ID (GSE___)`,
            year,
            Title,
            Instrument_Model = `Instrument model`,
            Assay_Description = str_trunc(`Assay description`, 300),
            Molecule = NA_character_,
            Category = NA_character_,
            Assay_Type = NA_character_,
            Keep = NA_character_) %>%
  arrange(source_sheet, Entry_ID)

# Export the lookup table for manual editing (only writes it the first time, so
# it won't overwrite anything)
# Save a copy with _filled in the filename
if (!file.exists("code/files_used_in_code/assay_entry_lookup_to_label.xlsx")) {
  write.xlsx(entry_lookup, "code/files_used_in_code/assay_entry_lookup_to_label.xlsx")
}

# ==============================================================================
#  3) Read in the labeled lookup tables & build the plot data
# ==============================================================================
# Run sections 1-2, fill in both lookup tables in Excel, then run from here.

# Combination lookup
lookup_labeled <- read_excel(
  "code/files_used_in_code/combined_assay_lookup_to_label_filled.xlsx",
  col_types = "text") %>%
  select(source_sheet, Data_Type, Extracted_Molecule, Library_Strategy,
         Molecule, Category, Assay_Type, Keep) %>%
  mutate(across(everything(), ~ na_if(str_squish(.x), ""))) %>%
  distinct()

# Entry lookup
## Rename the label columns so they can override the combination labels below
entry_labeled <- read_excel(
  "code/files_used_in_code/assay_entry_lookup_to_label_filled.xlsx",
  col_types = "text") %>%
  select(source_sheet, Entry_ID, Molecule, Category, Assay_Type, Keep) %>%
  mutate(across(everything(), ~ na_if(str_squish(.x), ""))) %>%
  rename(Molecule_entry = Molecule,
         Category_entry = Category,
         Assay_Type_entry = Assay_Type,
         Keep_entry = Keep)

# Checks before joining -- both should return 0 rows
## Combinations labeled more than once (would duplicate entries in the join)
lookup_labeled %>%
  count(source_sheet, Data_Type, Extracted_Molecule, Library_Strategy) %>%
  filter(n > 1)
## Combinations without a Keep value (not labeled yet)
lookup_labeled %>%
  filter(is.na(Keep))

# Join the labels to every entry
## Entry labels replace the combination labels where they exist
assays <- expanded %>%
  left_join(lookup_labeled,
            by = c("source_sheet", "Data_Type", "Extracted_Molecule",
                   "Library_Strategy")) %>%
  left_join(entry_labeled, by = c("source_sheet", "Entry_ID")) %>%
  mutate(Molecule = coalesce(Molecule_entry, Molecule),
         Category = coalesce(Category_entry, Category),
         Assay_Type = coalesce(Assay_Type_entry, Assay_Type),
         Keep = coalesce(Keep_entry, Keep)) %>%
  select(-ends_with("_entry"))

# Order of the categories in the figure (left to right, top to bottom)
## Row 1: mRNA, Variant analysis, Protein
## Row 2: smallRNA/miRNA, Methylation, Metabolite
## These must match the Category labels in the filled lookup table exactly
category_levels <- c("mRNA", "Variant analysis", "Protein",
                     "smallRNA/miRNA", "Methylation", "Metabolite")

plot_data <- assays %>%
  # Keep only supported combinations (Excel TRUE is read in as "TRUE")
  filter(toupper(Keep) == "TRUE") %>%
  # Restrict years to 2002-2025 to match other figures (2026 is not complete yet)
  # Entries without a date (e.g. PRIDE ########) are dropped here
  filter(year >= 2002, year <= 2025) %>%
  # Remove any duplicates
  # (keeps studies that use different assays within the study)
  distinct(source_sheet, Entry_ID, year, Molecule, Category, Assay_Type) %>%
  filter(Category %in% category_levels) %>%
  mutate(Category = factor(Category, levels = category_levels),
         Assay_Type = factor(Assay_Type,
                             levels = c("Array", "Sequencing/spectral")))

# Calculate how many protein and metabolite datasets were submitted in 2014 or
# later (which is when metabolite datasets start showing up)
plot_data %>%
  filter(Category %in% c("Protein", "Metabolite")) %>%
  distinct(source_sheet, Entry_ID, year) %>%
  summarise(n_total = n(),
            n_2014_plus = sum(year >= 2014),
            pct_2014_plus = round(100 * n_2014_plus / n_total, 1))

# Colors: one color per category (used in the bars and the cumulative lines)
## Sequencing/spectral = full color, Array = lighter shade of the same color
## (the lighter shade is made with alpha in section 4)
category_colors <- c("mRNA" = "#e76f51",
                     "smallRNA/miRNA" = "#dd1c77",
                     "Methylation" = "#7570b3",
                     "Variant analysis" = "#e9c46a",
                     "Protein" = "#2a9d8f",
                     "Metabolite" = "#f4a261")
array_alpha <- 0.45

# Studies per category, year, and assay type
## A year with no studies is a real zero here (not missing data), so fill with 0
## so the bars and cumulative lines have no gaps
counts_year <- plot_data %>%
  count(Category, Assay_Type, year) %>%
  complete(Category, Assay_Type, year = 2002:2025, fill = list(n = 0))

# ==============================================================================
#  4) Datasets per year, one panel per molecular category
# ==============================================================================
# Panel titles include the total n for each category
category_n <- plot_data %>%
  count(Category) %>%
  mutate(Category_label = paste0(Category, " (n = ", n, ")"))

counts_year_panel <- counts_year %>%
  left_join(category_n %>% select(Category, Category_label), by = "Category") %>%
  mutate(Category_label = factor(Category_label,
                                 levels = category_n$Category_label))

# Plot
## fill = category color; alpha makes Array a lighter shade of the same color
## position_stack(reverse = TRUE) puts Array at the bottom of each bar
## scales = "free_y" so the smaller categories stay readable
small_multiples <- ggplot(counts_year_panel,
                          aes(x = year, y = n, fill = Category, alpha = Assay_Type)) +
  geom_col(width = 0.8, color = "black", linewidth = 0.2,
           position = position_stack(reverse = TRUE)) +
  facet_wrap(~ Category_label, scales = "free_y", ncol = 3) +
  scale_fill_manual(values = category_colors) +
  scale_alpha_manual(values = c("Array" = array_alpha,
                                "Sequencing/spectral" = 1)) +
  scale_x_continuous(breaks = c(2005, 2015, 2025)) +
  # Category colors are named in the panel titles, so only show the alpha legend
  guides(fill = "none",
         alpha = guide_legend(override.aes = list(fill = "grey30"))) +
  theme_classic(base_size = 14) +
  theme(legend.position = "bottom",
        strip.background = element_blank(),
        strip.text = element_text(hjust = 0, face = "bold")) +
  labs(x = "Year", y = "Number of datasets", alpha = "Assay Type")
small_multiples

# Save
ggsave("figures/placenta_omics_assays_by_year_raw.png", plot = small_multiples, width = 10, height = 6, dpi = 300)
ggsave("figures/placenta_omics_assays_by_year_raw.pdf", plot = small_multiples, width = 10, height = 6)

# ==============================================================================
#  5) Cumulative datasets over time by molecular category
# ==============================================================================
# Add array and sequencing/spectral together, then take the running total
cumulative <- counts_year %>%
  group_by(Category, year) %>%
  summarise(n = sum(n), .groups = "drop") %>%
  arrange(Category, year) %>%
  group_by(Category) %>%
  mutate(cumulative_n = cumsum(n)) %>%
  ungroup()

# End-of-line labels (category + final count)
## ggrepel keeps the labels from overlapping when lines end close together
end_labels <- cumulative %>%
  filter(year == 2025)

# Check that the final counts match the panel titles in Figure A
end_labels %>%
  select(Category, cumulative_n)

# Plot
## Lines use the same category colors as the bars (category_colors, section 3)
cumulative_plot <- ggplot(cumulative,
                          aes(x = year, y = cumulative_n, color = Category)) +
  geom_line(linewidth = 1) +
  geom_point(data = end_labels, size = 2.5) +
  geom_text_repel(data = end_labels,
                  aes(label = paste(Category, cumulative_n)),
                  color = "black", size = 4, hjust = 0, direction = "y",
                  nudge_x = 0.5, xlim = c(2025.5, NA),
                  segment.color = NA, show.legend = FALSE) +
  scale_color_manual(values = category_colors) +
  scale_x_continuous(breaks = seq(2002, 2025, by = 4)) +
  # clip = "off" lets the labels sit to the right of the plot area
  coord_cartesian(xlim = c(2002, 2025), clip = "off") +
  theme_classic(base_size = 14) +
  theme(legend.position = "none",
        plot.margin = margin(5.5, 120, 5.5, 5.5)) +
  labs(x = "Year", y = "Cumulative number of datasets")
cumulative_plot

# Save
ggsave("figures/placenta_omics_assays_cumulative_raw.png", plot = cumulative_plot, width = 10, height = 6, dpi = 300)
ggsave("figures/placenta_omics_assays_cumulative_raw.pdf", plot = cumulative_plot, width = 10, height = 6)

# ==============================================================================
# 6) Count datasets for the supplementary tables
# ==============================================================================
# A dataset with more than one assay is counted once for each assay
# Supplementary Table 1: datasets per molecule, category, and assay type
count_assays <- plot_data %>%
  count(Molecule, Category, Assay_Type)
count_assays

# Save (only writes it the first time, so it won't overwrite anything)
if (!file.exists("supplementary/placenta_omics_assay_counts.xlsx")) {
  write.xlsx(count_assays, "supplementary/placenta_omics_assay_counts.xlsx")
}

# Supplementary Table 2: datasets per repository and category
count_categories <- plot_data %>%
  count(source_sheet, Category)
count_categories

# Save (only writes it the first time, so it won't overwrite anything)
if (!file.exists("supplementary/placenta_omics_assay_counts_repositories.xlsx")) {
  write.xlsx(count_categories, "supplementary/placenta_omics_assay_counts_repositories.xlsx")
}

# Final labels were placed and edited in Illustrator