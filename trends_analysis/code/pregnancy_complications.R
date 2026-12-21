# ------------------------------------------------------------------------------
# Horizontal stacked bar charts of the pregnancy complications and maternal
# conditions that could increase risk for pregnancy complications studied in GEO
# placenta datasets (human vs non-human), between 2002 and 2025.
#
# Contents
#   1) Read in data & label human vs non-human studies
#   2) Split the complications list into one row per complication
#   3) First-pass dictionary to normalize the complication terms
#   4) Read in the manually categorized terms & count datasets per category
#   5) Bar plots
#     a) Maternal conditions that could increase risk for pregnancy complications
#     b) Pregnancy complications

# Author: Kiana Mitchell
# Last edited: 12-18-2026
# ------------------------------------------------------------------------------

# Data sheet last downloaded:
## geo_completed_sheet.xlsx 11-04-2026

# Install and load packages
library(readxl)
library(dplyr)
library(tidyr)
library(stringr)
library(forcats)
library(ggplot2)
library(lubridate)

# Set working directory
## Change to the folder containing the data files
setwd("~/Desktop/Placenta_Genomics_Database/trends_analysis")

# Create folders if they do not already exist
dir.create("figures", showWarnings = FALSE)
dir.create("supplementary", showWarnings = FALSE)
dir.create("code/files_used_in_code", showWarnings = FALSE, recursive = TRUE)

# ==============================================================================
#  1) Read in data & label human vs non-human studies
# ==============================================================================
# Read in the completed geo excel file
data <- read_excel("geo_completed_sheet.xlsx")
colnames(data) #"Pregnancy complications in data set (list)"

# Restrict to studies submitted 2002-2025 to match the other figures (2026 is not complete yet)
# Clean up dates (same steps as summary_geo_ai_bar.R)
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
  filter(!is.na(year), year >= 2002, year <= 2025)

# Check -- should be 1537 GEO entries (1563 minus 25 from 2026 and GSE14 from 2001)
nrow(data)

# Keep only studies marked as having samples from pregnancy complications
# (so these plots show the same studies as the "Samples from pregnancy complications"
# bar in the GEO/LLM summary figure)
data <- data %>%
  filter(`Samples from pregnancy complications collected (yes/no)` == "Yes")

# Check -- should be 370 studies (369 of these list at least one complication)
nrow(data)

# Read in the organism table
organisms <- read_excel("code/files_used_in_code/data_organism.xlsx")

# Label each GSE as Human if any of its organisms is human, otherwise Non-human
organisms_grouped <- organisms %>%
  group_by(`GEO Series ID (GSE___)`) %>%
  summarise(
    Organism_group = case_when(
      any(common_name == "Human", na.rm = TRUE) ~ "Human",
      TRUE ~ "Non-human"
    ),
    .groups = "drop"
  )

# Join to original dataset
data <- data %>% 
  left_join(organisms_grouped, by = "GEO Series ID (GSE___)")

# ==============================================================================
#  2) Split the complications list into one row per complication
# ==============================================================================
# One row per GSE and complication (the list is comma-separated)
# Remove duplicate complications within the same GSE
preg_comp_long <- data %>%
  separate_rows(
    `Pregnancy complications in data set (list)`,
    sep = ","
  ) %>%
  mutate(
    `Pregnancy complications in data set (list)` =
      str_trim(`Pregnancy complications in data set (list)`)
  ) %>% 
  distinct(
    `GEO Series ID (GSE___)`,
    `Pregnancy complications in data set (list)`,
    .keep_all = TRUE
  )

# Total number of rows
nrow(preg_comp_long)

# Number of unique GSEs
n_distinct(preg_comp_long$`GEO Series ID (GSE___)`)

# Number of unique GSE-complication combinations
preg_comp_long %>%
  distinct(
    `GEO Series ID (GSE___)`,
    `Pregnancy complications in data set (list)`
  ) %>%
  nrow()

unique(preg_comp_long$`Pregnancy complications in data set (list)`)
# Put this list into ChatGPT to make a dictionary to normalize the terms
unique(preg_comp_long$`Pregnancy complications in data set (list)`)

# ==============================================================================
#  3) First-pass dictionary to normalize the complication terms
# ==============================================================================
#VERSION 1 OF NORMALIZATION 
#Normalize these terms 
dict <- c(
  # PREECLAMPSIA
  "preeclampsia" = "gestational hypertension/preeclampsia",
  "pre-eclampsia" = "gestational hypertension/preeclampsia",
  "preeclampsia with severe features" = "gestational hypertension/preeclampsia",
  "early-onset preeclampsia" = "gestational hypertension/preeclampsia",
  "late-onset preeclampsia" = "gestational hypertension/preeclampsia",
  "early onset preeclampsia" = "gestational hypertension/preeclampsia",
  "early onset pre-eclampsia" = "gestational hypertension/preeclampsia",
  "early-onset pre-eclampsia" = "gestational hypertension/preeclampsia",
  "late-onset pre-eclampsia" = "gestational hypertension/preeclampsia",
  "severe preeclampsia" = "gestational hypertension/preeclampsia",
  "severe pre-eclampsia" = "gestational hypertension/preeclampsia",
  "preeclampsia sinusoids" = "gestational hypertension/preeclampsia",
  "pe" = "gestational hypertension/preeclampsia",
  "severe pe" = "gestational hypertension/preeclampsia",
  "severe pe/fgr" = "gestational hypertension/preeclampsia",
  "preterm preeclampsia" = "gestational hypertension/preeclampsia",
  "term preeclampsia" = "gestational hypertension/preeclampsia",
  "superimposed preeclampsia" = "gestational hypertension/preeclampsia",
  "preeclampsia superimposed on chronic hypertension" =
    "gestational hypertension/preeclampsia",
  "postpartum preeclampsia" = "gestational hypertension/preeclampsia",
  "postpartum preeclampsia with severe features" =
    "gestational hypertension/preeclampsia",
  "preeclampsia (pe)" = "gestational hypertension/preeclampsia",
  
  # HYPERTENSIVE DISORDERS
  #"hypertension" = "Hypertensive disorders",
  "chronic hypertension" = "Chronic Hypertension",
  "gestational hypertension" = "gestational hypertension/preeclampsia",
  "pregnancy-induced hypertension" = "gestational hypertension/preeclampsia",
  "hypertensive disorders of pregnancy" = "gestational hypertension/preeclampsia",
  "hypertensive disorder of pregnancy" = "gestational hypertension/preeclampsia",
  #"hypertensive disorder" = "Hypertensive disorders",
  "hypertension (not pre-existing)" = "gestational hypertension/preeclampsia",
  #"abnormal maternal blood pressure" = "Hypertensive disorders",
  #"abnormal late-gestation maternal blood pressure" =
    #"Hypertensive disorders",
  "eclampsia" = "gestational hypertension/preeclampsia",
  "eclamptic seizure" = "gestational hypertension/preeclampsia",
  "hellp syndrome" = "HELLP syndrome",
  #"proteinuria" = "Hypertensive disorders",
  #"pulmonary edema" = "Hypertensive disorders",
  
  # FETAL GROWTH ABNORMALITIES 
  "iugr" = "Fetal growth restriction",
  "intrauterine growth restriction" = "Fetal growth restriction",
  "intrauterine growth restriction (iugr)" =
    "Fetal growth restriction",
  "fetal growth restriction" = "Fetal growth restriction",
  "fetal growth restriction (fgr)" =
    "Fetal growth restriction",
  "foetal growth restriction" = "Fetal growth restriction",
  "fetal growth retardation" = "Fetal growth restriction",
  "intrauterine growth retardation" =
    "Fetal growth restriction",
  "intrauterine growth retardation (iugr)" =
    "Fetal growth restriction",
  "selective intrauterine growth restriction (siugr)" =
    "Fetal growth restriction",
  "selective fetal growth restriction (sfgr)" =
    "Fetal growth restriction",
  "selective iugr" = "Fetal growth restriction",
  "asymmetric fetal growth restriction" =
    "Fetal growth restriction",
  "idiopathic fetal growth restriction" =
    "Fetal growth restriction",
  "severe iugr" = "Fetal growth restriction",
  "fetal iugr" = "Fetal growth restriction",
  "small for gestational age (sga)" =
    "Fetal growth abnormalities",
  "small for gestational age" =
    "Fetal growth abnormalities",
  "small-for-gestational age" =
    "Fetal growth abnormalities",
  "growth retardations" = "Fetal growth restriction",
  "low birth weight" = "Fetal growth abnormalities",
  
  # DIABETES
  #"gestational diabetes" = "Gestational Diabetes",
  #"gestational diabetes mellitus" = "Gestational Diabetes",
  #"gestational diabetes mellitus (gdm)" = "Gestational Diabetes",
  #"gestational diabetes mellitus class a1 (gdma1)" = "Gestational Diabetes",
  #"gestational diabetes mellitus class a2 (gdma2)" = "Gestational Diabetes",
  #"diabetes gravidarum" = "Gestational Diabetes",
  #"pre-gestational diabetes" = "Chronic Diabetes",
  #"pregestational diabetes" = "Chronic Diabetes",
  #"type 1 diabetes mellitus" = "Chronic Diabetes",
  #"type 2 diabetes mellitus" = "Chronic Diabetes",
  #"type 1 diabetes" = "Chronic Diabetes",
  #"type 2 diabetes" = "Chronic Diabetes",
  #"diabetes mellitus" = "Chronic Diabetes",
  #"maternal diabetes" = "Chronic Diabetes",
  #"glucose intolerance" = "Chronic Diabetes",
  #"insulin resistance" = "Chronic Diabetes",
  #"hyperglycemia" = "Chronic Diabetes",
  #"poorly controlled diabetes mellitus" = "Chronic Diabetes",
  #"poorly controlled diabetes" = "Chronic Diabetes",
  #"diabetes" = "Chronic Diabetes",
  
  # PRETERM BIRTH
  "preterm labor" = "Preterm birth",
  "preterm labour" = "Preterm birth",
  "preterm birth" = "Preterm birth",
  "spontaneous preterm birth" = "Preterm birth",
  "spontaneous idiopathic preterm birth" = "Preterm birth",
  "idiopathic preterm birth" = "Preterm birth",
  "preterm delivery" = "Preterm birth",
  "idiopathic preterm delivery" = "Preterm birth",
  "idiopathic ptb" = "Preterm birth",
  "preterm labor and birth" = "Preterm birth",
  "premature birth" = "Preterm birth",
  "premature labor" = "Preterm birth",
  "prematurity" = "Preterm birth",
  "medically indicated preterm birth" = "Preterm birth",
  "iatrogenic preterm delivery" = "Preterm birth",
  "extreme preterm birth" = "Preterm birth",
  "extremely preterm birth" = "Preterm birth",
  "very preterm birth" = "Preterm birth",

  # PROM / PPROM
  "prom" = "PROM/PPROM",
  "pprom" = "PROM/PPROM",
  "pt-prom" = "PROM/PPROM",
  "premature rupture of membranes" = "PROM/PPROM",
  "preterm premature rupture of membranes" = "PROM/PPROM",
  "preterm premature rupture of membranes (pprom)" =
    "PROM/PPROM",
  "preterm premature rupture of the membranes (pprom)" =
    "PROM/PPROM",
  "preterm premature rupture of membrane" = "PROM/PPROM",
  "preterm membrane rupture" = "PROM/PPROM",
  "idiopathic premature rupture of the membrane" =
    "PROM/PPROM",
  "spontaneous premature preterm rupture of the membranes" =
    "PROM/PPROM",
  "spontaneous rupture of membranes" = "PROM/PPROM",
  "bacterial vaginosis-induced prom" = "PROM/PPROM",

  # PREGNANCY LOSS
  "recurrent miscarriage" = "Pregnancy loss",
  "recurrent spontaneous abortions" = "Pregnancy loss",
  "recurrent spontaneous abortion (rsa)" = "Pregnancy loss",
  "recurrent spontaneous abortion" = "Pregnancy loss",
  "recurrent pregnancy loss" = "Pregnancy loss",
  "idiopathic recurrent pregnancy loss" = "Pregnancy loss",
  "unexplained recurrent pregnancy loss" = "Pregnancy loss",
  "recurrent implantation failure" = "Pregnancy loss",
  "implantation failure" = "Pregnancy loss",
  "sporadic miscarriage" = "Pregnancy loss",
  "miscarriage" = "Pregnancy loss",
  "miscarriages" = "Pregnancy loss",
  "spontaneous abortion" = "Pregnancy loss",
  "abortion" = "Pregnancy loss",
  "missed abortion" = "Pregnancy loss",
  "early missed abortion" = "Pregnancy loss",
  "early pregnancy loss" = "Pregnancy loss",
  "pregnancy loss" = "Pregnancy loss",
  "gestational loss" = "Pregnancy loss",
  "spontaneous pregnancy loss" = "Pregnancy loss",
  "biochemical pregnancy loss" = "Pregnancy loss",
  "pregnancy failure" = "Pregnancy loss",
  "post-implantation loss" = "Pregnancy loss",
  "post-implantation developmental arrest/abortion" =
    "Pregnancy loss",
  "pre-implantation loss" = "Pregnancy loss",
  "partial embryo loss" = "Pregnancy loss",
  "spontaneous conceptus loss" = "Pregnancy loss",
  "anembryonic pregnancy" = "Pregnancy loss",
  "ectopic pregnancy" = "Pregnancy loss",
  "tubal pregnancy" = "Pregnancy loss",
  "fetal resorption" = "Pregnancy loss",
  "fetal absorption" = "Pregnancy loss",
  "embryo resorption" = "Pregnancy loss",
  "pregnancy resorption" = "Pregnancy loss",
  "resorption" = "Pregnancy loss",
  "resorptions" = "Pregnancy loss",
  "embryonic lethality" = "Pregnancy loss",
  "embryonic death" = "Pregnancy loss",
  "embryonic arrest" = "Pregnancy loss",
  "complete hydatidiform mole" = "Pregnancy loss",
  "hydatidiform mole" = "Pregnancy loss",
  "androgenetic hydatidiform moles" = "Pregnancy loss",
  "biparental hydatidiform mole" = "Pregnancy loss",
  "aborted cloning" = "Pregnancy loss",
  "dead clones" = "Pregnancy loss",
  "decreased litter size" = "Pregnancy loss",
  "reproductive failure" = "Pregnancy loss",
  "ru486-induced pregnancy termination" = "Pregnancy loss",
  
  # FETAL DEATH / STILLBIRTH
  "fetal death" = "Fetal demise/Stillbirth",
  "fetal demise" = "Fetal demise/Stillbirth",
  "intrauterine fetal demise" = "Fetal demise/Stillbirth",
  "intrauterine foetal death" = "Fetal demise/Stillbirth",
  "intrauterine fetal death" = "Fetal demise/Stillbirth",
  "iufd" = "Fetal demise/Stillbirth",
  "stillbirth" = "Fetal demise/Stillbirth",
  "stillbirths" = "Fetal demise/Stillbirth",
  "late gestational mortality" = "Fetal demise/Stillbirth",

  # Placental abnormalities
  "placenta accreta" = "Placenta accreta spectrum",
  "placenta accreta spectrum" = "Placenta accreta spectrum",
  "placenta accreta spectrum disorders" = "Placenta accreta spectrum",
  "placenta increta" = "Placenta accreta spectrum",
  "placenta percreta" = "Placenta accreta spectrum",
  "abnormally invasive placenta" = "Abnormal placentation",
  "adherent placenta" = "Adherent placenta",
  "retained placenta" = "Retained placenta",
  "retention of the placenta" = "Retained placenta",
  "placenta previa" = "Placenta previa",
  "placenta praevia" = "Placenta previa",
  "placental previa" = "Placenta previa",
  "low-lying placenta" = "Low-lying placenta",
  "placental abruption" = "Placental abruption",
  "abruption" = "Placental abruption",
  "placental insufficiency" = "Placental insufficiency",
  "placental dysfunction" = "Placental abnormalities",
  "placental damage" = "Placental abnormalities",
  "placental injury" = "Placental abnormalities",
  "placental defects" = "Abnormal placentation",
  "placental hypoxia" = "Placental abnormalities",
  "placental oxidative stress" = "Placental abnormalities",
  "reduced placental perfusion" = "Placental perfusion defects",
  "uteroplacental underperfusion" = "Placental perfusion defects",
  "maternal vascular malperfusion" = "Impaired decidualization",
  "foetal vascular malperfusion" = "Placental perfusion defects",
  "fetal vascular malperfusion" = "Placental abnormalities",
  "placental hyperplasia" = "Abnormal placenta size",
  "placenta hyperplasia" = "Abnormal placenta size",
  "placentomegaly" = "Abnormal placenta size",
  "abnormal placental enlargement" = "Abnormal placenta size",
  "placental hypoplasia" = "Abnormal placenta size",
  "placental calcification" = " Placental calcification",
  "placental microinfarctions" = "Placental microinfarctions",
  "abnormal placentation" = "Abnormal placentation",
  "impaired placentation" = "Abnormal placentation",
  "placentation defects" = "Abnormal placentation",
  "abnormal placental development" = "Abnormal placenta size",
  "placental labyrinth defects" = "Placental abnormalities",
  "placental growth restriction" = "Abnormal placenta size",
  "labyrinth degeneration" = "Abnormal placentation",
  "thickened labyrinth" = "Abnormal placenta size",
  "thickened trophospongium" = "Abnormal placenta size",
  "trophospongium necrosis" = "Abnormal placentation",
  "placental inflammation" = "Placental infection/inflammation",
  "chronic placental inflammation" = "Placental infection/inflammation",
  "placentitis" = "Placental infection/inflammation",
  "villitis" = "Placental abnormalities",
  "villitis of unknown etiology" = "Placental infection/inflammation",
  "chronic villitis" = "Placental abnormalities",
  "intervillositis" = "Placental abnormalities",
  "chronic intervillositis of unknown etiology" =
    "Placental infection/inflammation",
  "chronic histiocytic intervillositis" = "Placenta accreta spectrum",
  "deciduitis" = "Placental abnormalities",
  "decidualization defects" = "Placental abnormalities",
  "defective decidualization" = "Placental abnormalities",
  "impaired decidualization" = "Placental abnormalities",
  "decidual fibrosis" = "Placental abnormalities",
  "decidual hemorrhage" = "Placental abnormalities",
  "decidual vascular abnormalities" = "Placental abnormalities",
  "decidual nk-cell dysfunction" = "Placental abnormalities",
  "trophoblast abnormalities" = "Placental abnormalities",
  "trophoblast developmental defects" = "Placental abnormalities",
  "abnormal trophectoderm invasion" = "Abnormal placentation",
  "deficient spiral artery remodeling" = "Impaired decidualization",
  "defective vascular sinus folds formation" =
    "Placental abnormalities",
  "perivillous fibrin deposition" = " Perivillous fibrin deposition",
  "oligohydramnios" = "Placental abnormalities",
  "polyhydramnios" = "Placental abnormalities",
  
  # CHORIOAMNIONITIS
  "chorioamnionitis" = "Chorioaminionitis",
  "acute chorioamnionitis" = "Chorioaminionitis",
  "clinical chorioamnionitis" = "Chorioaminionitis",
  "chronic chorioamnionitis" = "Chorioaminionitis",
  "histological chorioamnionitis" = "Chorioaminionitis",
  
  # MATERNAL INFECTIONS
  "infection" = "Maternal infections",
  "intrauterine infection" = "Maternal infections",
  "intra-amniotic infection" = "Maternal infections",
  "bacterial vaginitis" = "Maternal infections",
  "bacterial vaginosis" = "Maternal infections",
  "miac" = "Maternal infections",
  "uti" = "Maternal infections",
  "urinary tract infection" = "Maternal infections",
  "cystitis" = "Maternal infections",
  "upec cystitis" = "Maternal infections",
  "covid-19" = "Maternal infections",
  "sars-cov-2 infection" = "Maternal infections",
  "maternal acute sars-cov-2 infection" = "Maternal infections",
  "gestational sars-cov-2 infection" = "Maternal infections",
  "severe covid-19" = "Maternal infections",
  "zika virus infection" = "Maternal infections",
  "zika virus infection during pregnancy" =
    "Maternal infections",
  "cytomegalovirus infection" = "Maternal infections",
  "cmv infection" = "Maternal infections",
  "hiv infection" = "Maternal infections",
  "hepatitis b infection" = "Maternal infections",
  "acute hepatitis e" = "Maternal infections",
  "influenza infection" = "Maternal infections",
  "malaria" = "Maternal infections",
  "placental malaria" = "Maternal infections",
  "syphilis" = "Maternal infections",
  "syphilis co-infection" = "Maternal infections",
  "trypanosoma cruzi infection" = "Maternal infections",
  "group b streptococcus infection" = "Maternal infections",
  "brucellosis" = "Maternal infections",
  "chagas disease" = "Maternal infections",
  "metritis" = "Maternal infections",
  
  # Maternal disorders
  #Obesity
  "maternal obesity" = "	Maternal metabolic disorder/obesity",
  "gestational obesity" = "	Maternal metabolic disorder/obesity",
  "obesity" = "	Maternal metabolic disorder/obesity",
  "high-fat diet-induced obesity" =
    "	Maternal metabolic disorder/obesity",
  #Thyroid disorders
  "thyroid disease" = "Maternal thyroid disorders",
  "thyroid disorder" = "Maternal thyroid disorder",
  "hypothyroidism" = "Maternal thyroid disorder",
  "subclinical hypothyroidism" =
    "Maternal thyroid disorder",
  "hypothyroid" = "Maternal thyroid disorder",
  "gestational hypercalcemia" = "	Maternal metabolic disorder/obesity",
  "hypoglycemia" = "	Maternal metabolic disorder/obesity",
  "hepatic steatosis" = "	Maternal metabolic disorder/obesity",
  "cardio-metabolic pregnancy complications" =
    "Maternal medical disorders",
  #Reproductive disorders
  "polycystic ovary syndrome (pcos)" =
    "Maternal reproductive disorder (PCOS)",
  "polycystic ovary syndrome (pcos-like phenotype)" =
    "Maternal reproductive disorder (PCOS)",
  #Anemia
   "anemia" = "Maternal anemia",
  "maternal anemia" = "Maternal anemia",
  "maternal iron deficiency" =
    "Maternal anemia",
  "maternal iron deficiency anemia" =
    "Maternal anemia",
  "iron deficiency anemia" =
    "Maternal anemia",
  "thrombocytopenia" =
    "	Maternal hematologic disorder",
  "immune thrombocytopenia" =
    "Maternal hematologic disorder",
  "sickle cell disease" =
    "Maternal hematologic disorders",
  "coagulation disorder" =
    "Maternal hematologic disorders",
  "acute chest syndrome" =
    "Maternal hematologic disorders",
  "deep vein thrombosis" =
    "Maternal hematologic disorders",
  "pulmonary embolus" =
    "Maternal hematologic disorders",
  "vaso-occlusive crises" =
    "Maternal hematologic disorders",
  "inflammation" =
    "inflammation",
  "inflamation" =
    "inflammation",
  "maternal inflammation" =
    "inflammation",
  "maternal inflammatory response" =
    "inflammation",
  "maternal immune activation" =
    "Maternal medical disorders",
  "systemic inflammation" =
    "inflammation",
  "autoimmune disease" =
    "Maternal autoimmune disorders",
  "systemic lupus erythematosus" =
    "Maternal autoimmune disorders",
  "systemic lupus erythematosus nephritis" =
    "Maternal autoimmune disorders",
  "lupus" =
    "Maternal autoimmune disorders",
  "antiphospholipid syndrome" =
    "Maternal autoimmune disorders",
  "asthma" =
    "Maternal Asthma",
  "maternal asthma" =
    "Maternal Asthma",
  "crohn's disease" =
    "Crohn's disease",
  
  # FETAL CHROMOSOMAL/CONGENITAL ABNORMALITIES
  "down syndrome" =
    "Fetal chromosomal/congenital abnormalities",
  "down syndrome pregnancy" =
    "Fetal chromosomal/congenital abnormalities",
  "trisomy13" =
    "Fetal chromosomal/congenital abnormalities",
  "trisomy 13" =
    "Fetal chromosomal/congenital abnormalities",
  "trisomy 18" =
    "Fetal chromosomal/congenital abnormalities",
  "trisomy 21" =
    "Fetal chromosomal/congenital abnormalities",
  "triploidy" =
    "Fetal chromosomal/congenital abnormalities",
  "fetal chromosomal abnormality" =
    "Fetal chromosomal/congenital abnormalities",
  "chromosomal abnormality" =
    "Fetal chromosomal/congenital abnormalities",
  "congenital anomaly" =
    "Fetal chromosomal/congenital abnormalities",
  "congenital anomalies" =
    "Fetal chromosomal/congenital abnormalities",
  "anencephaly" =
    "Fetal chromosomal/congenital abnormalities",
  "genome-wide maternal uniparental disomy" =
    "Fetal chromosomal/congenital abnormalities",
  "genome-wide paternal uniparental disomy" =
    "Fetal chromosomal/congenital abnormalities",
  "abnormal ultrasound findings" =
    "Fetal chromosomal/congenital abnormalities",
  "developmental delays" =
    "Fetal chromosomal/congenital abnormalities",
  "hypoplastic left heart syndrome" =
    "Fetal chromosomal/congenital abnormalities",
  "increased nuchal translucency" =
    "Fetal chromosomal/congenital abnormalities",
  "suspicious first trimester screening" =
    "Fetal chromosomal/congenital abnormalities",

  # NUTRIENT RESTRICTION
  "maternal nutrient restriction" = "Nutrient restriction",
  "nutrient restriction" = "Nutrient restriction",
  "maternal food restriction" = "Nutrient restriction",
  "maternal calorie restriction" = "Nutrient restriction",
  "maternal caloric restriction" = "Nutrient restriction",
  "maternal dietary protein restriction" =
    "Nutrient restriction",
  "maternal low-protein diet" = "Nutrient restriction",
  "dietary restriction" = "Nutrient restriction",
  "undernutrition" = "Nutrient restriction",
  "chronic maternal malnutrition" = "Nutrient restriction",
  "inadequate gestational weight gain" =
    "Nutrient restriction",
  "maternal weight loss" = "Nutrient restriction",
  "maternal zinc deficiency" = "Nutrient restriction"
  )

# CLEAN AND CATEGORIZE RAW TERMS
raw_comp <- preg_comp_long$`Pregnancy complications in data set (list)`
clean <- tolower(trimws(raw_comp))

preg_comp_norm <- clean %in% names(dict)
clean[preg_comp_norm] <- dict[clean[preg_comp_norm]]

preg_comp_long$complication_normalized <- str_trim(clean)

# REMOVE DUPLICATE NORMALIZED CATEGORIES PER GSE
complication_categories <- preg_comp_long %>%
  transmute(
    GSE = `GEO Series ID (GSE___)`,
    raw_term = `Pregnancy complications in data set (list)`,
    normalized_term = as.character(complication_normalized),
    organism = as.character(Organism_group)
  ) %>%
  filter(
    !is.na(raw_term),
    raw_term != "",
    !is.na(normalized_term),
    normalized_term != ""
  ) %>%
  distinct(GSE, normalized_term, .keep_all = TRUE) %>%
  arrange(normalized_term, raw_term)

# Export the terms for manual categorizing
## Commented out so it does not overwrite the file that was used for the manual categorizing
#write.csv(complication_categories,"code/files_used_in_code/complication_categories.csv",row.names = FALSE)

# ==============================================================================
#  4) Read in the manually categorized terms & count datasets per category
# ==============================================================================
# Manually assign the complications into one of the categories if applicable 
# Import cleaned .csv with normalized categories
complications_categories <-read.csv("code/files_used_in_code/complication_categories_human_nothuman.csv")

# Lookup from each raw term to its manually assigned category
complications_mapping <- complications_categories %>%
  mutate(
    raw_term_clean = str_to_lower(str_trim(raw_term))
  ) %>%
  filter(
    !is.na(raw_term_clean),
    !is.na(normalized_term),
    normalized_term != ""
  ) %>%
  distinct(raw_term_clean, .keep_all = TRUE)

# Assign the manual category to every complication in the long table
raw_term_clean <- str_to_lower(
  str_trim(
    preg_comp_long$`Pregnancy complications in data set (list)`
  )
)
preg_comp_long$complication_normalized <-
  complications_mapping$normalized_term[
    match(raw_term_clean,complications_mapping$raw_term_clean)
  ]

# Count datasets per category and organism group
# Order categories from most to fewest datasets ("Other" last)
complications_counts <- preg_comp_long %>% 
  filter(
    !is.na(complication_normalized),
    complication_normalized != "") %>%
  mutate(complication_normalized = str_trim(complication_normalized)) %>%
  distinct(
    `GEO Series ID (GSE___)`,
    complication_normalized,
    .keep_all = TRUE
  ) %>%
  count(complication_normalized, Organism_group, sort = TRUE) %>%
  group_by(complication_normalized) %>%
  mutate(total_n = sum(n)) %>%
  ungroup() %>%
  arrange(
    complication_normalized == "Other",
    desc(total_n)
  ) %>%
  mutate(
    Complications = factor(
      complication_normalized,
      levels = rev(unique(complication_normalized))
    ),
    Organism_group = factor(
      Organism_group,
      levels = c("Human", "Non-human")
    )
  )
complications_counts

# ==============================================================================
#  5) Bar plots
# ==============================================================================

# ------------------------------------------------------------------------------
# 5a) Maternal conditions that could increase risk for pregnancy complications
# ------------------------------------------------------------------------------
# Keep only the maternal conditions (risk factors), ordered from most to fewest datasets
risk_factors <- complications_counts %>%
  filter(complication_normalized %in% c(
  "Circadian Rhythm Disruption (CRD-P)",
  "Maternal Clock Mutation (Bmal1 knockout)",
  "Chronic Phase Shifting (CPS)",
  "Multifetal gestation",
  "Maternal reproductive disorder (PCOS)",
  "Reduced fertility",
  "Maternal respiratory disorders",
  "Maternal thyroid disorders",
  "Uterine fibroids, hemorrage,malformations, and scarring",
  "Maternal immune disorders",
  "Chronic Hypertension",
  "Environmental exposures and stressors (alcohol, smoking, hypoxia/low oxygen, social stress)",
  "Nutrient restriction",
  "Maternal bariatric surgery (sleeve gastrectomy)",
  "Chronic diabetes",
  "Advanced or adolescent maternal age")) %>% 
  arrange(desc(total_n)) %>%
  mutate(
    Complications = factor(
      complication_normalized,
      levels = rev(unique(complication_normalized))
    )
  )

# Plot
chronic_comp_bar <- ggplot(risk_factors, aes(x = Complications, y = n, fill = Organism_group)) +
  geom_col(width = 0.7, color = "black", position = position_stack(reverse = TRUE)) +
  # Label each part of the bar with its count
  geom_text(aes(label = n), position = position_stack(vjust = 0.5, reverse = TRUE), size = 3.5) +
  coord_flip() +
  scale_fill_manual(values = c("Human" = "#E78AC3", "Non-human" = "grey70")) +
  # Wrap long condition names onto two lines
  scale_x_discrete(labels = function(x) str_wrap(x, width = 45)) +
  scale_y_continuous(expand = expansion(mult = c(0, 0.05))) +
  labs(title = "Maternal conditions that could increase risk for pregnancy complications",
       x = NULL, y = "Number of datasets", fill = NULL) +
  theme_classic() +
  theme(legend.position = "top")
chronic_comp_bar

# Save
ggsave("figures/chronic_complications_raw.png", plot = chronic_comp_bar, width = 10, height = 7, dpi = 300)
ggsave("figures/chronic_complications_raw.pdf", plot = chronic_comp_bar, width = 10, height = 7)

# ------------------------------------------------------------------------------
# 5b) Pregnancy complications
# ------------------------------------------------------------------------------
# Everything that is not a maternal risk condition
pregnancy_complications <- complications_counts %>%
  filter(!complication_normalized %in%
           risk_factors$complication_normalized) %>%
  arrange(desc(total_n)) %>%
  mutate(
    Complications = factor(
      complication_normalized,
      levels = rev(unique(complication_normalized))
    )
  )

# Plot
preg_comp_bar <- ggplot(pregnancy_complications, aes(x = Complications, y = n, fill = Organism_group)) +
  geom_col(width = 0.7, color = "black", position = position_stack(reverse = TRUE)) +
  # Label each part of the bar with its count
  geom_text(aes(label = n), position = position_stack(vjust = 0.5, reverse = TRUE), size = 3) +
  coord_flip() +
  scale_fill_manual(values = c("Human" = "#E78AC3", "Non-human" = "grey70")) +
  # Shorten the long "Placental injury..." name, then wrap long names onto two lines
  scale_x_discrete(labels = function(x) {
    x <- str_replace(x, "^Placental injury.*", "Placental injury")
    str_wrap(x, width = 55)}) +
  scale_y_continuous(expand = expansion(mult = c(0, 0.05))) +
  labs(title = "Pregnancy complications", x = NULL, y = "Number of datasets", fill = NULL) +
  theme_classic() +
  theme(legend.position = "top")
preg_comp_bar

# Save
# Taller than the maternal conditions plot because there are many more categories
ggsave("figures/pregnancy_complications_raw.png", plot = preg_comp_bar, width = 10, height = 10, dpi = 300)
ggsave("figures/pregnancy_complications_raw.pdf", plot = preg_comp_bar, width = 10, height = 10)
