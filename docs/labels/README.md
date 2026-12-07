# Labelling 300 article pairs

Used for P4-4 and P4-6 (are topics wrongly merged or split?) and to pick the cosine thresholds. Proposal, like the rest of [METHOD_COMPARISON.md](../METHOD_COMPARISON.md).

## What to do

1. Open `pairs_to_label.xlsx` in Excel (the same pairs laid out for reading: label and note next to the pair number, titles and descriptions side by side, `label` has a 1 / 0 / u drop-down; made by `python -m backend.experiments.pairs_to_xlsx`). It replaces the old `pairs_to_label.csv`. To rebuild it, run `python -m backend.experiments.make_label_pairs` (fixed seed, same pairs, writes the CSV again) and then `pairs_to_xlsx` (it refuses to overwrite an existing sheet). Do **not** open `pairs_key.csv` until you have finished: it shows what the system decided.
2. For each pair, read the two titles (and descriptions if the title is not enough). Fill the `label` column:

| Label | Meaning | Example |
|---|---|---|
| `1` | Same event: the same thing happening, or two developments of one story | "Jensen Huang rời Nvidia" and "CEO tạm quyền Nvidia là ai" |
| `0` | Different event, even if the subject is the same | "Giá vàng 23/11" and "Giá vàng 28/11"; two different matches of one tournament |
| `u` | Cannot tell from the title and description | |

3. Use `note` for anything odd. Do not open the article links unless you must: the system only sees the title and RSS description, so judge from those.

For agreement between raters (Cohen's kappa), a second person labels a copy of the file (`pairs_to_label_rater2.csv`) without looking at the first person's answers.

## How the pairs were chosen

300 pairs from the 4,833 trial articles (first seen before 28 Nov 2026 08:47 UTC), made by `python -m backend.experiments.make_label_pairs` with a fixed seed. Random pairs are almost all "different event", so the sample is stratified:

| Stratum | Pairs | What it tests |
|---|---|---|
| `merged` | 100 | Pairs the system put in the same topic (at most 3 per topic): wrong merges |
| `split` | 120 | Pairs in different topics (or one unassigned) with cosine 0.30–0.80: wrong splits |
| `random` | 80 | Random pairs in different topics: easy "different event" cases |

Report precision and recall **per stratum**; the strata are not equally common in the real data, so one pooled number would mislead. The labels of 1 = same event are the ground truth for the clustering; the key file (`pairs_key.csv`) is used only after labelling.
