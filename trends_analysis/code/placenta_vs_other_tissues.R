# ------------------------------------------------------------------------------
# Stacked bar chart of human and non-human GEO studies for placenta, other vital
# organs, and other reproductive tissues, labeled with the percent of human studies.
#
# Contents
#   1) Read in & clean up data
#   2) Count human and non-human studies for each tissue
#   3) Stacked bar chart of human vs non-human GEO studies by tissue
#   4) Supplementary figures

# Author: MacKenzie Wells
# Last edited: 12-11-2026
# ------------------------------------------------------------------------------

# GEO searches last downloaded: 07-30-2026

# Placenta search terms:
## ("placenta"[MeSH Terms] OR placenta[All Fields]) OR ("trophoblasts"[MeSH Terms] OR
## trophoblast[All Fields]) OR "chorionic villi"[All Fields]
## AND ("Expression profiling by array"[Filter] OR "Expression profiling by high
## throughput sequencing"[Filter] OR "Methylation profiling by array"[Filter] OR
## "Methylation profiling by high throughput sequencing"[Filter] OR "Protein profiling
## by Mass Spec"[Filter] OR "Protein profiling by protein array"[Filter])
## AND "mammals"[porgn]
# The other tissues were pulled with the same search, swapping in the tissue name.
# Each search was saved from GEO as a summary text file.

# Install and load packages
library(tidyverse)

# Set working directory
setwd("~/Desktop/placenta_db")

# Folder with the GEO summary text files
geo_sum_dir <- "code/files_used_in_code/geo_tissue_summaries"

# Create folders if they do not already exist
dir.create("figures", showWarnings = FALSE)
dir.create("supplementary", showWarnings = FALSE)
dir.create(geo_sum_dir, showWarnings = FALSE)

# ==============================================================================
#  1) Read in & clean up data
# ==============================================================================
# Function to pull the GSE accession and organism out of a GEO summary text file
# (one row per study)
extract_GEO_summary <- function(file, tissue_name) {

  # Read GEO summary file
  lines <- readLines(file)

  # Extract GSE accession
  gse <- grep("Accession:", lines, value = TRUE)
  gse <- sub(".*Accession: (GSE[0-9]+).*", "\\1", gse)

  # Extract organism
  organism <- grep("Organism:", lines, value = TRUE)
  organism <- sub("Organism:\\s*", "", organism)

  # Make table
  tibble(GSE = gse,
         Organism = organism[1:length(gse)],
         Tissue = tissue_name)
}

# GEO summary file for each tissue
tissue_files <- c(
  "Placenta" = "Placenta GEO Sum.txt",
  "Heart" = "Heart GEO Sum.txt",
  "Liver" = "Liver GEO Sum.txt",
  "Lung" = "Lung GEO sum.txt",
  "Kidney" = "Kidney GEO Sum.txt",
  "Brain" = "Brain GEO Sum.txt",
  "Ovary" = "GEO Ovary.txt",
  "Uterus" = "GEO Uterus.txt",
  "Testis" = "GEO Testis.txt",
  "Prostate" = "GEO Prostate.txt")

# Read in every tissue and combine into one table
all_studies <- tissue_files %>%
  imap(~ extract_GEO_summary(file.path(geo_sum_dir, .x), .y)) %>%
  bind_rows() %>%
  # Remove extra spaces around organism names
  mutate(Organism = str_trim(Organism)) %>%
  # Count a study as human if Homo sapiens is one of its organisms
  # (studies with multiple organisms that include human are counted as human)
  mutate(Species = if_else(str_detect(Organism, regex("Homo sapiens", ignore_case = TRUE)),
                           "Human", "Non-human"))

# ==============================================================================
#  2) Count human and non-human studies for each tissue
# ==============================================================================
species_counts <- all_studies %>%
  count(Tissue, Species) %>%
  # Human listed first in the levels so the non-human part of each bar starts at 0
  mutate(Species = factor(Species, levels = c("Human", "Non-human")))

# Check counts (07-30-2026 download), human / non-human:
## Brain 12631/21443, Heart 3294/6052, Kidney 5258/3885, Liver 14943/16199,
## Lung 7850/6965, Ovary 2509/2182, Placenta 1141/1026, Prostate 3255/678,
## Testis 576/1767, Uterus 1532/1545
species_counts

# Total studies and percent human for each tissue (for the bar labels)
tissue_totals <- all_studies %>%
  group_by(Tissue) %>%
  summarise(Studies = n(),
            Human_Percent = sum(Species == "Human") / n() * 100)
tissue_totals

# ==============================================================================
#  3) Stacked bar chart of human vs non-human GEO studies by tissue
# ==============================================================================
geo_tissue_bar <- ggplot(species_counts,
                         aes(x = reorder(Tissue, n, FUN = sum), y = n, fill = Species)) +
  geom_col(color = "black", linewidth = 0.5) +
  # Percent of human studies at the end of each bar
  geom_text(data = tissue_totals,
            aes(x = Tissue, y = Studies, label = paste0(round(Human_Percent, 1), "%")),
            inherit.aes = FALSE, hjust = -0.2, size = 4) +
  coord_flip() +
  scale_fill_manual(breaks = c("Non-human", "Human"),
                    values = c("Non-human" = "#91AFD4", "Human" = "#225ea8")) +
  # Extra room on the right for the percent labels
  scale_y_continuous(expand = expansion(mult = c(0, 0.15))) +
  theme_classic(base_size = 14) +
  labs(title = "Human and Non-human GEO Studies by Tissue",
       x = "Tissue", y = "Number of GEO Studies", fill = "Study Organism")
geo_tissue_bar

# Save
ggsave("figures/geo_tissue_comparison_raw.png", plot = geo_tissue_bar, width = 10, height = 7, dpi = 300)
ggsave("figures/geo_tissue_comparison_raw.pdf", plot = geo_tissue_bar, width = 10, height = 7)

# ==============================================================================
#  4) Supplementary figures
# ==============================================================================
# Stacked bar charts of human vs non-human studies by tissue for the other
# repositories (dbGaP, PRIDE, MassIVE, Metabolomics Workbench, MetaboLights).
# Each one uses the cleaned study list for each tissue in each repository.

# Repository searches last downloaded: 11-24-2026

# Folder with the cleaned repository files
tissue_dir <- "code/files_used_in_code/tissue_repository_database"
dir.create(tissue_dir, showWarnings = FALSE)

# Tissues (top to bottom in the plots) and repositories
tissues <- c("Brain", "Liver", "Lung", "Heart", "Kidney",
             "Ovary", "Prostate", "Uterus", "Testis", "Placenta")

repositories <- c("dbGaP", "PRIDE", "MassIVE", "Metabolomics Workbench", "MetaboLights")

# Colors: the human color is the repository color, non-human is a lighter shade
lighten_color <- function(color, amount = 0.35) {
  rgb_values <- col2rgb(color) / 255
  light_values <- rgb_values + (1 - rgb_values) * amount
  rgb(light_values[1], light_values[2], light_values[3])
}

repository_colors <- list(
  "dbGaP" = c("Non-human" = lighten_color("#e9c46a"), "Human" = "#e9c46a"),
  "PRIDE" = c("Non-human" = lighten_color("#2a9d8f"), "Human" = "#2a9d8f"),
  "MassIVE" = c("Non-human" = lighten_color("#f4a261"), "Human" = "#f4a261"),
  "Metabolomics Workbench" = c("Non-human" = lighten_color("#e76f51"), "Human" = "#e76f51"),
  "MetaboLights" = c("Non-human" = lighten_color("#7570b3"), "Human" = "#7570b3"))

# Classify a species as human or non-human
classify_species <- function(species) {
  species <- as.character(species)
  case_when(
    is.na(species) | str_trim(species) == "" ~ "Unknown",
    str_detect(species, regex("Homo sapiens|human", ignore_case = TRUE)) ~ "Human",
    TRUE ~ "Non-human")
}

# Read in and standardize the study list for one repository and tissue
# (one row per study, with the species class)
read_tissue_data <- function(repository, tissue) {
  
  # File location and accession column for each repository
  if (repository == "dbGaP") {
    # Use the keyword-matched dbGaP files
    file_path <- file.path(tissue_dir, "DbGap", tissue,
                           paste0("dbGaP_", tissue, "_Matches.csv"))
    accession_column <- "accession"
    
  } else if (repository == "PRIDE") {
    file_path <- file.path(tissue_dir, "PRIDE_Rebuilt",
                           paste0(tissue, "_PRIDE.csv"))
    accession_column <- "accession"
    message("PRIDE file path: ", file_path)
    
  } else if (repository == "MassIVE") {
    file_path <- file.path(tissue_dir, "MassIVE_Cleaned_Results",
                           paste0(tissue, "_MassIVE_Cleaned.csv"))
    accession_column <- "dataset_id"
    
  } else if (repository == "Metabolomics Workbench") {
    file_path <- file.path(tissue_dir, "Metabolomics Workbench",
                           paste0("Metabolomics_Workbench_Final_", tissue, ".csv"))
    accession_column <- "study_id"
    
  } else if (repository == "MetaboLights") {
    file_path <- file.path(tissue_dir, "MetaboLights", tissue,
                           paste0(tissue, "_Cleaned.csv"))
    accession_column <- "studyId"
  }
  
  if (!file.exists(file_path)) {
    warning("Missing file: ", repository, " - ", tissue, "\n", file_path)
    return(NULL)
  }
  
  data <- read.csv(file_path, stringsAsFactors = FALSE, check.names = FALSE)
  
  if (!accession_column %in% names(data)) {
    warning("Missing accession column in: ", file_path)
    return(NULL)
  }
  
  # Species class for each study
  if (repository == "dbGaP") {
    # dbGaP studies are all counted as human
    species_class <- rep("Human", nrow(data))
    
  } else if (repository == "PRIDE") {
    # Use the existing classification in the PRIDE files
    if ("Species_Class" %in% names(data)) {
      species_class <- as.character(data$Species_Class)
    } else {
      species <- if ("organisms" %in% names(data)) {
        data$organisms
      } else {
        rep(NA_character_, nrow(data))
      }
      species_class <- classify_species(species)
    }
    
    # Studies with human and other species ("Mixed") are counted as human
    species_class <- case_when(
      str_detect(species_class, regex("^human$|^mixed$", ignore_case = TRUE)) ~ "Human",
      str_detect(species_class, regex("^non[- ]?human$", ignore_case = TRUE)) ~ "Non-human",
      TRUE ~ "Unknown")
    
  } else if (repository == "MassIVE") {
    species <- if ("species_resolved" %in% names(data)) {
      data$species_resolved
    } else {
      rep(NA_character_, nrow(data))
    }
    
    # Use the original species when the resolved species is missing
    if ("species" %in% names(data)) {
      missing_species <- is.na(species) | str_trim(as.character(species)) == ""
      species[missing_species] <- data$species[missing_species]
    }
    species_class <- classify_species(species)
    
  } else {
    # Metabolomics Workbench and MetaboLights
    if ("species_class" %in% names(data)) {
      species_class <- as.character(data$species_class)
      species_class <- case_when(
        str_detect(species_class, regex("^human$", ignore_case = TRUE)) ~ "Human",
        str_detect(species_class, regex("^non[- ]?human$", ignore_case = TRUE)) ~ "Non-human",
        TRUE ~ "Unknown")
    } else if ("species" %in% names(data)) {
      species_class <- classify_species(data$species)
    } else {
      species_class <- rep("Unknown", nrow(data))
    }
  }
  
  # One row per study
  data.frame(Accession = as.character(data[[accession_column]]),
             Species_Class = species_class,
             stringsAsFactors = FALSE) %>%
    filter(!is.na(Accession), str_trim(Accession) != "") %>%
    distinct(Accession, .keep_all = TRUE)
}

# Make and save one figure for each repository
for (repository in repositories) {
  
  message("\n====================================")
  message("Processing: ", repository)
  message("====================================")
  
  # Read in all ten tissue files
  tissue_data <- list()
  for (tissue in tissues) {
    message("Reading ", tissue, "...")
    tissue_data[[tissue]] <- read_tissue_data(repository, tissue)
  }
  
  # Count human and non-human studies for each tissue
  count_data <- map_dfr(names(tissue_data), function(tissue) {
    data <- tissue_data[[tissue]]
    if (is.null(data)) {
      return(tibble())
    }
    data %>%
      count(Species_Class, name = "Studies") %>%
      mutate(Tissue = tissue)
  })
  
  # Include all ten tissues and both species classes (0 if there are no studies)
  plot_data <- expand_grid(Tissue = tissues,
                           Species_Class = c("Non-human", "Human")) %>%
    left_join(count_data, by = c("Tissue", "Species_Class")) %>%
    mutate(Studies = replace_na(Studies, 0),
           Tissue = factor(Tissue, levels = rev(tissues)),
           Species_Class = factor(Species_Class, levels = c("Non-human", "Human")))
  
  # Total studies and percent human for each tissue (for the bar labels)
  percentage_data <- plot_data %>%
    group_by(Tissue) %>%
    summarise(Total = sum(Studies),
              Human = sum(Studies[Species_Class == "Human"]),
              .groups = "drop") %>%
    filter(Total > 0) %>%
    mutate(Human_Percentage = 100 * Human / Total,
           Percentage_Label = paste0(round(Human_Percentage, 1), "%"))
  
  # Stacked bar chart
  p <- ggplot(plot_data, aes(x = Studies, y = Tissue, fill = Species_Class)) +
    geom_col(position = position_stack(reverse = TRUE),
             color = "black", linewidth = 0.3, width = 0.8)
  
  # Percent of human studies at the end of each bar (not for dbGaP)
  if (repository != "dbGaP") {
    p <- p +
      geom_text(data = percentage_data,
                aes(x = Total, y = Tissue, label = Percentage_Label),
                inherit.aes = FALSE, hjust = -0.15, size = 3.5)
  }
  
  p <- p +
    scale_fill_manual(values = repository_colors[[repository]],
                      breaks = c("Non-human", "Human"),
                      name = "Study Organism") +
    scale_y_discrete(limits = rev(tissues)) +
    # Extra room on the right for the percent labels
    scale_x_continuous(expand = expansion(mult = c(0, 0.18))) +
    labs(title = paste("Human and Non-human", repository, "Studies by Tissue"),
         x = paste("Number of", repository, "Studies"),
         y = "Tissue") +
    theme_classic(base_size = 12) +
    theme(plot.title = element_text(hjust = 0.5, size = 14),
          axis.title = element_text(size = 12),
          axis.text = element_text(color = "black", size = 10),
          legend.title = element_text(size = 11),
          legend.text = element_text(size = 10),
          legend.position = "right",
          plot.margin = margin(8, 35, 8, 8))
  
  # Figure size (wider for the two metabolomics repositories)
  if (repository %in% c("Metabolomics Workbench", "MetaboLights")) {
    figure_width <- 14
    figure_height <- 7
  } else {
    figure_width <- 11
    figure_height <- 7
  }
  
  print(p)
  
  # Save
  repo_name <- str_replace_all(repository, " ", "_")
  ggsave(paste0("supplementary/", repo_name, "_tissue_comparison_raw.png"),
         plot = p, width = figure_width, height = figure_height, dpi = 300, bg = "white")
  ggsave(paste0("supplementary/", repo_name, "_tissue_comparison_raw.pdf"),
         plot = p, width = figure_width, height = figure_height, bg = "white")
  
  # Check total human and non-human studies in this repository
  message("\nSpecies counts for ", repository, ":")
  print(plot_data %>%
          group_by(Species_Class) %>%
          summarise(Total_Studies = sum(Studies), .groups = "drop"))
}
