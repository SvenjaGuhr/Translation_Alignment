# 36% Gone: Omissions in the German Translation of *The Prince's Secret Baby*

Code and derived data for:

> Guhr, Svenja. "36% Gone: Alignment-Based Detection of Omissions in Romance Novel Translation." Submitted to DH2027, Galway.

The study aligns Christine Rimmer's *The Prince's Secret Baby* (Harlequin 2012) with its German translation *Champagner, Küsse und ein Traumprinz* by Valeska Schorling (Cora Verlag 2013; e-book edition 2017) and with a DeepL API Pro translation of the English original. The sentence alignment was carried out by the COMUTE team with Vecalign and multilingual LASER embeddings (Fischer et al. 2026).

## Copyright and derived formats

The novel and its translations are protected by copyright. All reproductions, including the machine translations, were made for this research under § 60d UrhG and are not published here. Following the concept of derived text formats (Schöch et al. 2020), this repository contains only files from which the texts cannot be reconstructed: alignment indices, counts and measures. The published notebook contains no cell outputs.

## Contents

| Path | Content |
| --- | --- |
| `close_reading_princes_secret_baby.ipynb` | Analysis notebook (outputs cleared) |
| `data/*.alignment` | Vecalign output for the four aligned pairs: source and target sentence indices and alignment cost per unit, no text |
| `data/sentences.sha256` | SHA-256 checksums of the four sentence files used in the study |
| `output/*.csv` | Text-free results: alignment profile, word totals, omissions per chapter, omitted stretches, additions, merges, topic and keyword rates, term counts, German chapter breaks |
| `figures/` | Figures 1 to 3 of the paper and the omissions per chapter |
| `catalog/german_page_counts.py` | Retrieval of page counts for German Cora editions from library catalogs (K10plus and others) |

## Alignment file format

Each line holds one alignment unit: `[source indices]:[target indices]:cost`. Indices are line numbers of the sentence files, counted from 0. An empty target list marks an omission, an empty source list an addition. The cost is 0 for omissions and additions; for aligned units, lower values indicate closer correspondence.

| File | Source | Target |
| --- | --- | --- |
| `…en-…de.alignment` | US-English original | German human translation |
| `…en-…DeepL.de.alignment` | US-English original | DeepL German translation |
| `…de-…DeepL.en.alignment` | German human translation | DeepL English back-translation (robustness check 1) |
| `…DeepL.de-…DeepL.en.alignment` | DeepL German translation | DeepL English back-translation (robustness check 2) |

## Reproducing the results

1. Obtain the texts from lawfully acquired copies and segment them into one sentence per line, matching the files listed in `data/sentences.sha256`:
   `AGF_PrincesSecretBaby.en.sentences`, `AGF_PrincesSecretBaby.de.sentences`, `AGF_PrincesSecretBaby.DeepL.de.sentences`, `AGF_PrincesSecretBaby.DeepL.en.sentences`.
2. Place them in `data/` and check them with `sha256sum -c data/sentences.sha256` (run from inside `data/`). The alignment indices are only valid for identical files.
3. Run the notebook with Python 3, pandas and matplotlib. It writes the text-free CSV files to `output/`.

Sections 3, 4, 8 and 9 of the notebook display passages of the texts for close reading. Use these views locally and do not publish their outputs.

Without the sentence files, all quantitative results can be checked directly in `output/` and recomputed from the alignment files, which carry the alignment types and the position of every omission and addition.

## Generative AI use

Parts of the code were written and debugged with the large language model system Claude (Anthropic). All outputs were checked against the data.

## References

Fischer, F., et al. (2026). COMUTE in Action: Usage Scenarios for Comparing Complex Multilingual Text Variants. *Book of Abstracts of DH 2026*, Daejeon.

Schöch, C., et al. (2020). Abgeleitete Textformate: Text und Data Mining mit urheberrechtlich geschützten Textbeständen. *Zeitschrift für digitale Geisteswissenschaften*.

Thompson, B., & Koehn, P. (2019). Vecalign: Improved Sentence Alignment in Linear Time and Space. *Proceedings of EMNLP-IJCNLP 2019*, 1342–1348.
