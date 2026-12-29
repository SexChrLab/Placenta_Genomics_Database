# Placenta GEO entries
GEO_entries.xlsx contains all of the placenta datasets identified with metadata as well as the evidence provided by large learning model tools for information extracted from publications.

The list of GEO entries were generated with this advanced query and any identified false positives were removed using manual inspection: 
```(placenta[Sample Source] OR placental[Sample Source] OR trophoblast[Sample Source] OR cytotrophoblast[Sample Source] OR syncytiotrophoblast[Sample Source] OR chorionic villi[Sample Source] OR chorionic villus[Sample Source] OR decidua[Sample Source] OR decidual[Sample Source] OR extravillous trophoblast[Sample Source]) AND mammalia[Organism]```

# Placenta entries from other data repositories
Other_repositories_entries.xlsx contains all of the available information for the other public data repositories. 

For each repository, the same terms used for the GEO search was used, but fields like 'Sample Source' were not available.  These results were also manually inspected to remove false positives and annotated using repository metadata and information pulled from associated publications. 

# Entries from all repositories for placenta and adult tissues
all_tissue_search_results/ contains search results for other tissues so that we could see how the number of placenta datasets compared to other adult tissues. Results from each repository for all tissues tested are included in their own zip file.  

For GEO, the following advanced searches were used: 
``` 
Prostate:
 
("prostate"[MeSH Terms] OR ("prostate"[MeSH Terms] OR prostate[All Fields]) OR ("prostatic"[All Fields]) OR ("prostate gland"[All Fields])) AND (("Expression profiling by array"[Filter] OR "Expression profiling by high throughput sequencing"[Filter] OR "Methylation profiling by array"[Filter] OR "Methylation profiling by high throughput sequencing"[Filter] OR "Protein profiling by Mass Spec"[Filter] OR "Protein profiling by protein array"[Filter])) AND "mammals"[porgn]
 
 
Ovary:
 
("ovary"[MeSH Terms] OR ovary[All Fields] OR ovarian[All Fields]) AND ( "Expression profiling by array"[Filter] OR "Expression profiling by high throughput sequencing"[Filter] OR "Methylation profiling by array"[Filter] OR "Methylation profiling by high throughput sequencing"[Filter] OR "Protein profiling by Mass Spec"[Filter] OR "Protein profiling by protein array"[Filter] ) AND "mammals"[porgn]
 
Testis:
 
("testis"[MeSH Terms] OR testis[All Fields] OR testes[All Fields] OR testicular[All Fields]) AND ( "Expression profiling by array"[Filter] OR "Expression profiling by high throughput sequencing"[Filter] OR "Methylation profiling by array"[Filter] OR "Methylation profiling by high throughput sequencing"[Filter] OR "Protein profiling by Mass Spec"[Filter] OR "Protein profiling by protein array"[Filter] ) AND "mammals"[porgn]
 
Uterus:
 
("uterus"[MeSH Terms] OR uterus[All Fields] OR uterine[All Fields] OR "endometrium"[MeSH Terms] OR endometrium[All Fields]) AND ( "Expression profiling by array"[Filter] OR "Expression profiling by high throughput sequencing"[Filter] OR "Methylation profiling by array"[Filter] OR "Methylation profiling by high throughput sequencing"[Filter] OR "Protein profiling by Mass Spec"[Filter] OR "Protein profiling by protein array"[Filter] ) AND "mammals"[porgn]
 
Kidney:
 
( "kidney"[MeSH Terms] OR kidney[All Fields] OR "nephrons"[MeSH Terms] OR nephron[All Fields] OR nephrons[All Fields] OR "glomeruli"[MeSH Terms] OR glomerulus[All Fields] OR glomeruli[All Fields] OR "podocytes"[MeSH Terms] OR podocyte[All Fields] OR podocytes[All Fields] OR "proximal tubule"[All Fields] OR "proximal tubules"[All Fields] OR "distal tubule"[All Fields] OR "distal tubules"[All Fields] OR "collecting ducts"[MeSH Terms] OR "collecting duct"[All Fields] OR "renal tubules"[MeSH Terms] OR "renal tubule"[All Fields] OR "loop of Henle"[All Fields] OR "Bowman's capsule"[All Fields] ) AND ( "Expression profiling by array"[Filter] OR "Expression profiling by high throughput sequencing"[Filter] OR "Methylation profiling by array"[Filter] OR "Methylation profiling by high throughput sequencing"[Filter] OR "Protein profiling by Mass Spec"[Filter] OR "Protein profiling by protein array"[Filter] ) AND "mammals"[porgn]
 
 
Heart:
 
( "heart"[MeSH Terms] OR heart[All Fields] OR "myocardium"[MeSH Terms] OR myocardium[All Fields] OR "cardiomyocytes"[MeSH Terms] OR cardiomyocyte[All Fields] OR cardiomyocytes[All Fields] OR "cardiac muscle"[All Fields] OR "cardiac fibroblast"[All Fields] OR "cardiac fibroblasts"[All Fields] OR "endocardium"[MeSH Terms] OR endocardium[All Fields] OR "epicardium"[MeSH Terms] OR epicardium[All Fields] ) AND ( "Expression profiling by array"[Filter] OR "Expression profiling by high throughput sequencing"[Filter] OR "Methylation profiling by array"[Filter] OR "Methylation profiling by high throughput sequencing"[Filter] OR "Protein profiling by Mass Spec"[Filter] OR "Protein profiling by protein array"[Filter] ) AND "mammals"[porgn]
 
Liver:
 
( "liver"[MeSH Terms] OR liver[All Fields] OR "hepatocytes"[MeSH Terms] OR hepatocyte[All Fields] OR hepatocytes[All Fields] OR "Kupffer cells"[MeSH Terms] OR "Kupffer cell"[All Fields] OR "hepatic stellate cells"[MeSH Terms] OR "hepatic stellate cell"[All Fields] OR "cholangiocytes"[MeSH Terms] OR cholangiocyte[All Fields] OR cholangiocytes[All Fields] OR "bile ducts"[MeSH Terms] OR "bile duct"[All Fields] OR "hepatic sinusoid"[All Fields] OR "hepatic sinusoids"[All Fields] ) AND ( "Expression profiling by array"[Filter] OR "Expression profiling by high throughput sequencing"[Filter] OR "Methylation profiling by array"[Filter] OR "Methylation profiling by high throughput sequencing"[Filter] OR "Protein profiling by Mass Spec"[Filter] OR "Protein profiling by protein array"[Filter] ) AND "mammals"[porgn]
 
Lung:
 
( "lung"[MeSH Terms] OR lung[All Fields] OR "alveoli"[MeSH Terms] OR alveolus[All Fields] OR alveoli[All Fields] OR "alveolar epithelial cells"[MeSH Terms] OR "alveolar epithelial cell"[All Fields] OR "type I pneumocytes"[All Fields] OR "type II pneumocytes"[All Fields] OR pneumocyte[All Fields] OR pneumocytes[All Fields] OR "bronchi"[MeSH Terms] OR bronchus[All Fields] OR bronchi[All Fields] OR "bronchioles"[MeSH Terms] OR bronchiole[All Fields] OR bronchioles[All Fields] OR "airway epithelium"[All Fields] OR "airway epithelial cells"[All Fields] OR "club cells"[MeSH Terms] OR "club cell"[All Fields] OR "Clara cells"[All Fields] ) AND ( "Expression profiling by array"[Filter] OR "Expression profiling by high throughput sequencing"[Filter] OR "Methylation profiling by array"[Filter] OR "Methylation profiling by high throughput sequencing"[Filter] OR "Protein profiling by Mass Spec"[Filter] OR "Protein profiling by protein array"[Filter] ) AND "mammals"[porgn]
 
Brain
 
( "brain"[MeSH Terms] OR brain[All Fields] OR "central nervous system"[MeSH Terms] OR "central nervous system"[All Fields] OR "neurons"[MeSH Terms] OR neuron[All Fields] OR neurons[All Fields] OR "astrocytes"[MeSH Terms] OR astrocyte[All Fields] OR astrocytes[All Fields] OR "microglia"[MeSH Terms] OR microglia[All Fields] OR "oligodendroglia"[MeSH Terms] OR oligodendrocyte[All Fields] OR oligodendrocytes[All Fields] OR "ependymal cells"[MeSH Terms] OR "ependymal cell"[All Fields] OR "cerebral cortex"[MeSH Terms] OR "cerebral cortex"[All Fields] OR "hippocampus"[MeSH Terms] OR hippocampus[All Fields] OR "cerebellum"[MeSH Terms] OR cerebellum[All Fields] ) AND ( "Expression profiling by array"[Filter] OR "Expression profiling by high throughput sequencing"[Filter] OR "Methylation profiling by array"[Filter] OR "Methylation profiling by high throughput sequencing"[Filter] OR "Protein profiling by Mass Spec"[Filter] OR "Protein profiling by protein array"[Filter] ) AND "mammals"[porgn]

```
