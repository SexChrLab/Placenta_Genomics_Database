# ------------------------------------------------------------------------------
# Horizontal bar charts summarizing the availability of study information and
# pregnancy and fetal characteristics in GEO placenta studies, plus supplementary
# completeness bars and publication table for the other repositories
# (between 2002 and 2025).
#
# Contents
#   1) Read in, check, and clean data
#   2) Make tables for information pulled from GEO and information pulled from AI
#     a) GEO information
#     b) AI information
#   3) Bar plots
#     a) GEO completeness bars
#     b) AI completeness bars
#   4) Supplementary figure: completeness bars for the other repositories
#   5) Supplementary figure: AI completeness bars for the other repositories

# Author: Nora Shefferman
# Last edited: 12-18-2026
# ------------------------------------------------------------------------------

# Data sheets last downloaded:
## geo_completed_sheet.xlsx 11-04-2026
## Final_repository_metadata_combined_dbs.xlsx 11-06-2026

# Install and load packages
library(readxl)
library(openxlsx)
library(tidyverse)

# Set working directory
## Change to the folder containing the data files
setwd("~/Desktop/Placenta_Genomics_Database/trends_analysis")

# Create folders if they do not already exist
dir.create("figures", showWarnings = FALSE)
dir.create("supplementary", showWarnings = FALSE)

# ==============================================================================
#  1) Read in, check, and clean data
# ==============================================================================
# Read in the data freeze files
## Use only the Answers tab, the Evidence tab does not have data entries
data <- read_excel("geo_completed_sheet.xlsx", sheet = "Answers")

# Restrict to studies submitted 2002-2025 to match the other figures (2026 is not complete yet)
# Clean up dates (same steps as studies_by_year.R)
data <- data %>%
  mutate(submission_date = as.character(`Submission date`)) %>%
  # Excel dates imported as text can appear as numbers such as "45860"
  # Convert those numbers to dates
  mutate(submission_date = case_when(
    str_detect(submission_date, "^[0-9]{5}(\\.[0-9]+)?$") ~
      as.character(as.Date(suppressWarnings(as.numeric(submission_date)),
                           origin = "1899-12-30")),
    TRUE ~ submission_date)) %>%
  # Handle dates such as 03/27/2021, Feb 23 2012, and 2025-07-22
  mutate(submission_date = as.Date(parse_date_time(
    submission_date, orders = c("mdy", "ymd", "ymd HMS", "mdy HMS"),
    locale = "C", tz = "UTC", quiet = TRUE))) %>%
  mutate(year = year(submission_date)) %>%
  filter(!is.na(year), year >= 2002, year <= 2025) %>%
  # Remove the helper columns so they are not counted as GEO/AI columns below
  select(-submission_date, -year)

# Check -- should be 1537 GEO entries (1563 minus 25 from 2026 and GSE14 from 2001)
nrow(data)

# First, check if all the NAs in the AI columns come from the AI not being able
# to read the paper, or if the AI isn't pulling some columns for some reason.
## Find all columns after the AI paper ID column
start_col <- match("Paper ID used for AI (PMCID or DOI-derived key)", names(data))
post_cols <- names(data)[(start_col + 1):ncol(data)]

is_filled <- function(x) {
  !is.na(x) & str_squish(as.character(x)) != ""
}

row_check <- data %>%
  rowwise() %>%
  mutate(
    n_filled_post = sum(is_filled(c_across(all_of(post_cols)))),
    n_post_cols = length(post_cols),
    post_status = case_when(
      n_filled_post == 0 ~ "all blank",
      n_filled_post == n_post_cols ~ "all filled",
      TRUE ~ "partially filled")) %>%
  ungroup()

# Summarize
row_check %>%
  count(post_status)

# Check to see if the "partially filled" columns are the ones that are "list" and not "yes/no"
## Columns that are allowed to be blank (not yes/no)
allowed_blank <- c(
  "Pregnancy complications in data set (list)",
  "Fetal complications in data set (list)")

## Columns that should always be filled if AI extraction worked
check_cols <- setdiff(post_cols, allowed_blank)

row_check_v2 <- data %>%
  rowwise() %>%
  mutate(
    n_filled = sum(is_filled(c_across(all_of(check_cols)))),
    n_cols = length(check_cols),
    status = case_when(
      n_filled == 0 ~ "All blank",
      n_filled == n_cols ~ "All filled",
      TRUE ~ "Partially filled")) %>%
  ungroup()

# Check how many rows are filled/not filled
row_check_v2 %>%
  count(status)
# The incomplete filling did come from AI not being able to access entire papers!

# ==============================================================================
#  2) Make tables for information pulled from GEO and information pulled from AI
# ==============================================================================
# Now, split up into two tables: one for information pulled from GEO and one for
# information pulled from AI
# For the AI table, also filter out any rows that are completely blank
is_blank <- function(x) {
  is.na(x) | str_squish(as.character(x)) == ""
}

# ------------------------------------------------------------------------------
# 2a) GEO information
# ------------------------------------------------------------------------------
# Set GEO table to include everything in the datasheet up to PMID
# (this was the last column that was pulled from GEO)
geo_end <- match("PMID", names(data))
geo_cols <- names(data)[1:geo_end]

# Make table of just GEO-pulled columns
data_geo <- data %>%
  select(all_of(geo_cols))

# ------------------------------------------------------------------------------
# 2b) AI information
# ------------------------------------------------------------------------------
# Set AI table to include everything in the datasheet after MatchedPaperKey
# (everything after MatchedPaperKey was pulled by AI)
ai_start <- match("MatchedPaperKey", names(data)) + 1
ai_cols <- names(data)[ai_start:ncol(data)]

data_ai <- data %>%
  # Remove any blank rows (paper was not read by AI)
  filter(!is_blank(MatchedPaperKey)) %>%
  select(
    `GEO Series ID (GSE___)`,
    `Paper ID used for AI (PMCID or DOI-derived key)`,
    all_of(ai_cols))

# ==============================================================================
#  3) Bar plots
# ==============================================================================
# ------------------------------------------------------------------------------
# 3a) GEO completeness bars
# ------------------------------------------------------------------------------
geo_summary <- data_geo %>%
  summarise(across(everything(), ~ sum(!is_blank(.)))) %>%
  pivot_longer(everything(), names_to = "Column", values_to = "Count") %>%
  mutate(Percent = Count / nrow(data_geo) * 100) %>%
  arrange(desc(Percent))

geo_bars <- ggplot(geo_summary, aes(x = reorder(Column, Percent), y = Percent)) +
  geom_col(fill = "#225ea8", color = "black", width = 0.7) +
  geom_text(aes(label = paste0(round(Percent, 1), "%")), hjust = -0.1, size = 3) +
  coord_flip() +
  scale_y_continuous(limits = c(0, 105), expand = c(0, 0)) +
  labs(title = "GEO data completeness", x = NULL, y = "Percent complete") +
  theme_classic()
geo_bars

# Save
ggsave("figures/geo_bar_summary_raw.png", plot = geo_bars, width = 12, height = 8, dpi = 300)
ggsave("figures/geo_bar_summary_raw.pdf", plot = geo_bars, width = 12, height = 8)

# ------------------------------------------------------------------------------
# 3b) AI completeness bars
# ------------------------------------------------------------------------------
ai_summary <- data_ai %>%
  # Remove any columns that are not yes/no (except for GSE, to group studies together)
  select(-`Paper ID used for AI (PMCID or DOI-derived key)`,
         -`Supervisor/Contact/Corresponding author name`,
         -`Supervisor/Contact/Corresponding author email`,
         -`Main topic of the publication`,
         -`Sampling timing during pregnancy`,
         -`Pregnancy complications in data set (list)`,
         -`Fetal complications in data set (list)`,
         -`Hospital/Center where samples were collected`,
         -`Country where samples were collected`) %>%
  pivot_longer(-c(`GEO Series ID (GSE___)`),
               names_to = "Variable",
               values_to = "Value") %>%
  mutate(Value = case_when(
    is.na(Value) | str_trim(as.character(Value)) == "" ~ "NA",
    TRUE ~ as.character(Value))) %>%
  count(Variable, Value) %>%
  group_by(Variable) %>%
  mutate(Percent = n / sum(n) * 100)

ai_bars <- ggplot(ai_summary, aes(x = Percent, y = fct_rev(Variable), fill = Value)) +
  geom_col(position = "fill", color = "black", width = 0.7) +
  scale_x_continuous(labels = scales::percent) +
  scale_fill_manual(values = c("Yes" = "#1d91c0", "No" = "#1d61c0", "NA" = "grey85")) +
  labs(title = "Availability of information pulled by AI", x = "Percent of studies",
       y = NULL, fill = NULL) +
  theme_classic()
ai_bars

# Save
ggsave("figures/ai_bar_summary_raw.png", plot = ai_bars, width = 12, height = 8, dpi = 300)
ggsave("figures/ai_bar_summary_raw.pdf", plot = ai_bars, width = 12, height = 8)

# Combine the GEO and AI graphs and edit in Illustrator

# ==============================================================================
#  4) Supplementary figure: completeness bars for the other repositories
# ==============================================================================
# The other repositories use the same column names as GEO, but AI was not used to
# read their papers, so only the GEO-style completeness bars (3b) are made here.
# Many columns will be 0% because that field does not exist in the repository
# (e.g., Library strategy for mass spectrometry data)

# Read in the other repositories (one tab per repository) and label the source tab
## .id goes in bind_rows (not map) so the tab names become source_sheet
repo_file <- "Final_repository_metadata_combined_dbs.xlsx"
data_repos <- excel_sheets(repo_file) %>%
  set_names() %>%
  purrr::map(~ read_excel(repo_file, sheet = .x, col_types = "text")) %>%
  bind_rows(.id = "source_sheet")

# Restrict to 2002-2025 (same date steps as section 1)
## Entries with no submission date are also dropped (1 MassIVE entry)
data_repos <- data_repos %>%
  mutate(submission_date = case_when(
    str_detect(`Submission date`, "^[0-9]{5}(\\.[0-9]+)?$") ~
      as.character(as.Date(suppressWarnings(as.numeric(`Submission date`)),
                           origin = "1899-12-30")),
    TRUE ~ `Submission date`)) %>%
  mutate(submission_date = as.Date(parse_date_time(
    submission_date, orders = c("mdy", "ymd", "ymd HMS", "mdy HMS"),
    locale = "C", tz = "UTC", quiet = TRUE))) %>%
  mutate(year = year(submission_date)) %>%
  filter(!is.na(year), year >= 2002, year <= 2025) %>%
  select(-submission_date, -year)

# Check number of entries per repository
# Should be PRIDE 197, Metabolomics Workbench 45, MassIVE 41, dbGaP 25, MetaboLights 16
data_repos %>%
  count(source_sheet)

# Percent of entries with each column filled in, per repository
## Use the same columns as the GEO bars (geo_cols from 2a) so the panels match the main figure
repo_summary <- data_repos %>%
  select(source_sheet, all_of(geo_cols)) %>%
  group_by(source_sheet) %>%
  summarise(n_entries = n(),
            across(all_of(geo_cols), ~ sum(!is_blank(.))),
            .groups = "drop") %>%
  pivot_longer(all_of(geo_cols), names_to = "Column", values_to = "Count") %>%
  mutate(Percent = Count / n_entries * 100,
         # Keep the same row order as the GEO bars (most complete in GEO at the top)
         Column = factor(Column, levels = levels(reorder(geo_summary$Column, geo_summary$Percent))),
         # Panel titles with the number of entries, ordered from most to fewest entries
         repository = paste0(source_sheet, " (n = ", n_entries, ")"),
         repository = fct_reorder(repository, n_entries, .desc = TRUE)) %>% 
  arrange(desc(Percent))


# Colors for each repository (matches the summary pie chart and studies by year)
repo_colors <- c("PRIDE" = "#2a9d8f",
                 "MassIVE" = "#f4a261",
                 "Metabolomics Workbench" = "#e76f51",
                 "dbGaP" = "#e9c46a",
                 "MetaboLights" = "#7570b3")

# One panel per repository, side by side so they share the column names on the left
repo_bars <- ggplot(repo_summary, aes(x = Percent, y = Column, fill = source_sheet)) +
  geom_col(color = "black", width = 0.7) +
  geom_text(aes(label = paste0(round(Percent, 1), "%")), hjust = -0.1, size = 3) +
  facet_wrap(~ repository, nrow = 1) +
  
  scale_fill_manual(values = repo_colors, guide = "none") +
  # Extra room past 100% so the percent labels don't run into the next panel
  scale_x_continuous(limits = c(0, 130), breaks = c(0, 50, 100), expand = c(0, 0)) +
  labs(title = "Data completeness in the other repositories", x = "Percent complete", y = NULL) +
  theme_classic()
repo_bars

# Save
ggsave("supplementary/repositories_bar_summary_raw.png", plot = repo_bars, width = 16, height = 8, dpi = 300)
ggsave("supplementary/repositories_bar_summary_raw.pdf", plot = repo_bars, width = 16, height = 8)

# ==============================================================================
#  5) Supplementary figure: AI completeness bars for the other repositories
# ==============================================================================
# AI (Gemini) also read the papers linked to entries in the other repositories.
# Only entries with Gemini Status "Answered" have AI results (same as entries
# with a MatchedPaperKey in GEO).

# Read in the AI answers (one tab per repository, skip the Evidence tab)
ai_repo_file <- "Additional_db_ai_answers.xlsx"
data_ai_repos <- setdiff(excel_sheets(ai_repo_file), "Evidence") %>%
  set_names() %>%
  purrr::map(~ read_excel(ai_repo_file, sheet = .x, col_types = "text")) %>%
  bind_rows(.id = "source_sheet") %>%
  # Match the GEO column name so the same columns can be selected
  rename(`Samples from pregnancy complications collected (yes/no)` =
           `Samples from pregnancy complications collected`)

# Restrict to 2002-2025 (same date steps as section 1)
data_ai_repos <- data_ai_repos %>%
  mutate(submission_date = case_when(
    str_detect(`Submission date`, "^[0-9]{5}(\\.[0-9]+)?$") ~
      as.character(as.Date(suppressWarnings(as.numeric(`Submission date`)),
                           origin = "1899-12-30")),
    TRUE ~ `Submission date`)) %>%
  mutate(submission_date = as.Date(parse_date_time(
    submission_date, orders = c("mdy", "ymd", "ymd HMS", "mdy HMS"),
    locale = "C", tz = "UTC", quiet = TRUE))) %>%
  mutate(year = year(submission_date)) %>%
  filter(!is.na(year), year >= 2002, year <= 2025) %>%
  select(-submission_date, -year)

# Check how many entries the AI was able to answer in each repository
# Should be PRIDE 148, dbGaP 15, MassIVE 12, MetaboLights 5, Metabolomics Workbench 2
data_ai_repos %>%
  count(source_sheet, `Gemini Status`)

# Use the same yes/no columns as the GEO AI bars
ai_vars <- unique(ai_summary$Variable)

ai_repo_summary <- data_ai_repos %>%
  # Keep only entries where the AI read a paper
  filter(`Gemini Status` == "Answered") %>%
  select(source_sheet, `Dataset ID`, all_of(ai_vars)) %>%
  pivot_longer(all_of(ai_vars), names_to = "Variable", values_to = "Value") %>%
  # Clean up the extra answer values
  ## "Not Provided" and "Unclear" = the paper did not clearly provide it, so count as No
  ## Fix capitalization of "Not applicable"
  mutate(Value = case_when(
    is_blank(Value) ~ "NA",
    Value %in% c("Not Provided", "Unclear") ~ "No",
    str_to_lower(Value) == "not applicable" ~ "Not applicable",
    TRUE ~ Value)) %>%
  count(source_sheet, Variable, Value) %>%
  group_by(source_sheet, Variable) %>%
  mutate(n_entries = sum(n),
         Percent = n / n_entries * 100) %>%
  ungroup() %>%
  mutate(# Color the "Yes" part with the repository color
    fill_group = if_else(Value == "Yes", source_sheet, Value),
    # Panel titles with the number of papers read, ordered from most to fewest
    repository = paste0(source_sheet, " (n = ", n_entries, ")"),
    repository = fct_reorder(repository, n_entries, .desc = TRUE))

# Check -- every Variable should add up to 100% in each repository
ai_repo_summary %>%
  group_by(source_sheet, Variable) %>%
  summarise(total = sum(Percent), .groups = "drop") %>%
  filter(round(total) != 100)

# One panel per repository, same layout as the GEO AI bars
ai_repo_bars <- ggplot(ai_repo_summary,
                       aes(x = Percent, y = fct_rev(Variable), fill = fill_group)) +
  geom_col(position = "fill", color = "black", width = 0.7) +
  # Percent labels in the middle of each segment (to edit in Illustrator)
  geom_text(aes(label = paste0(round(Percent, 1), "%")),
            position = position_fill(vjust = 0.5), size = 2.5) +
  facet_wrap(~ repository, nrow = 1) +
  # Same repository colors as the other figures; No = white (hatch in Illustrator)
  scale_fill_manual(values = c("PRIDE" = "#2a9d8f", "MassIVE" = "#f4a261",
                               "Metabolomics Workbench" = "#e76f51",
                               "dbGaP" = "#e9c46a", "MetaboLights" = "#7570b3",
                               "No" = "white", "Not applicable" = "grey60",
                               "NA" = "grey85")) +
  scale_x_continuous(labels = scales::percent, breaks = c(0, 0.5, 1)) +
  labs(title = "Availability of information pulled by AI in the other repositories",
       x = "Percent of studies", y = NULL, fill = NULL) +
  theme_classic()
ai_repo_bars

# Save
ggsave("supplementary/ai_repositories_bar_summary_raw.png", plot = ai_repo_bars, width = 18, height = 8, dpi = 300)
ggsave("supplementary/ai_repositories_bar_summary_raw.pdf", plot = ai_repo_bars, width = 18, height = 8)

# Final labels were placed and edited in Illustrator. 