# References for the report

The original sources of the methods this project uses or compared. Title, authors, venue and year were checked against web search results on 12 December 2026; **the full texts were not read**. Read a source before the report says anything about its findings.

## Event detection and news clustering

| Source | Supports in this project |
|---|---|
| Allan, J., Papka, R., Lavrenko, V. (1998). On-line new event detection and tracking. *SIGIR '98*, 37-45. [doi:10.1145/290941.290954](https://doi.org/10.1145/290941.290954) | The task: deciding for each arriving story whether it is a new event (the incremental, single-pass setting) |
| Yang, Y., Pierce, T., Carbonell, J. (1998). A study of retrospective and on-line event detection. *SIGIR '98*, 28-36. [doi:10.1145/290941.290953](https://doi.org/10.1145/290941.290953) | Clustering for event detection, batch against on-line; its abstract reports on-line detection to be much harder |
| Miranda, S., Znotiņš, A., Cohen, S. B., Barzdins, G. (2018). Multilingual clustering of streaming news. *EMNLP 2018*. [aclanthology.org/D18-1483](https://aclanthology.org/D18-1483/) | Clustering news into stories as they arrive |
| Campello, R. J. G. B., Moulavi, D., Sander, J. (2013). Density-based clustering based on hierarchical density estimates. *PAKDD 2013*, LNCS 7819, 160-172. [doi:10.1007/978-3-642-37456-2_14](https://doi.org/10.1007/978-3-642-37456-2_14) | HDBSCAN, in the method comparison |

## Text representation

| Source | Supports in this project |
|---|---|
| Salton, G., Buckley, C. (1988). Term-weighting approaches in automatic text retrieval. *Information Processing & Management* 24(5), 513-523. [doi:10.1016/0306-4573(88)90021-0](https://doi.org/10.1016/0306-4573(88)90021-0) | TF-IDF weighting (keywords and clustering vectors) |
| Reimers, N., Gurevych, I. (2019). Sentence-BERT: sentence embeddings using Siamese BERT-networks. *EMNLP-IJCNLP 2019*, 3982-3992. [aclanthology.org/D19-1410](https://aclanthology.org/D19-1410) | Sentence embeddings compared by cosine similarity (the embedding variant, P4-7) |
| Nguyen, D. Q., Nguyen, A. T. (2020). PhoBERT: pre-trained language models for Vietnamese. *Findings of EMNLP 2020*, 1037-1042. [aclanthology.org/2020.findings-emnlp.92](https://aclanthology.org/2020.findings-emnlp.92) | The Vietnamese language model family behind the embedding tried |

## Trend detection

| Source | Supports in this project |
|---|---|
| Kleinberg, J. (2002). Bursty and hierarchical structure in streams. *KDD 2002*, 91-101. [bibtex](https://bibtex.github.io/KDD-2002-Kleinberg.html) | Burst detection: listed as an optional comparison, not built |
| Boutaleb, A., Picault, J., Grosjean, G. (2024). BERTrend: neural topic modeling for emerging trends detection. [arXiv:2411.05930](https://arxiv.org/abs/2411.05930) | Related work on emerging trends (noise, weak and strong signals), not built |
| Grootendorst, M. (2022). BERTopic: neural topic modeling with a class-based TF-IDF procedure. [arXiv:2203.05794](https://arxiv.org/abs/2203.05794) | Related work, not built |

## Evaluation

| Source | Supports in this project |
|---|---|
| Amigó, E., Gonzalo, J., Artiles, J., Verdejo, F. (2009). A comparison of extrinsic clustering evaluation metrics based on formal constraints. *Information Retrieval* 12(4), 461-486. [doi:10.1007/s10791-008-9066-8](https://doi.org/10.1007/s10791-008-9066-8) | Choice of clustering metrics. It argues for BCubed; this project reports pairwise precision on sampled pairs, so say why |
| Cohen, J. (1960). A coefficient of agreement for nominal scales. *Educational and Psychological Measurement* 20, 37-46. | Cohen's kappa between the two raters |
| Landis, J. R., Koch, G. G. (1977). The measurement of observer agreement for categorical data. *Biometrics* 33, 159-174. [PubMed 843571](https://pubmed.ncbi.nlm.nih.gov/843571/) | Reading kappa 0.18 as "slight" agreement; the scale is a convention, not a proven threshold |

## Software

| Source | Note |
|---|---|
| [underthesea](https://github.com/undertheseanlp/underthesea), Vietnamese NLP toolkit | Word segmentation. Published under GPL-3.0 according to the search result: check what that means if the project is distributed |
| [keepitreal/vietnamese-sbert](https://huggingface.co/keepitreal/vietnamese-sbert) | Embedding model of the comparison only; its model card declares no licence |

## Other sources read while planning

Engineering posts and repositories, useful for ideas and not evidence: [vuminhhoa.com news trend tracker](https://vuminhhoa.com/en/blog/vietnamese-news-trend-tracker), [Vietnamese-News-Topic-Modeling](https://github.com/maithanhphuc2004/Vietnamese-News-Topic-Modeling); see [METHOD_COMPARISON.md](METHOD_COMPARISON.md).
