"""Step 5 (P3-3): label each cluster with its top TF-IDF terms."""
from __future__ import annotations

from backend.pipeline.nlp.keywords import extract_keywords


def label_clusters(clusters: list[list[list[str]]], k: int = 3) -> list[list[str]]:
    """clusters[i] = token lists of the articles in cluster i -> top-k labels per cluster.

    Each cluster is read as one document, so IDF counts how many clusters use a term:
    "giá vàng" in one cluster ranks high, "việt nam" in most clusters ranks low.
    Pass every cluster at once, not one at a time.
    """
    return extract_keywords([[t for tokens in articles for t in tokens] for articles in clusters], k)
