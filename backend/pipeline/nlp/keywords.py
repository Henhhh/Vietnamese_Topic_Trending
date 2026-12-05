"""Step 4: per-article keywords with TF-IDF (unigram over segmented tokens)."""
from __future__ import annotations

from sklearn.feature_extraction.text import TfidfVectorizer


def extract_keywords(docs: list[list[str]], k: int = 5) -> list[list[str]]:
    """Top-k TF-IDF terms per document, shown with spaces ("giá vàng", not "giá_vàng").

    IDF is computed over `docs`, so pass the whole batch, not one article at a time.
    """
    if not any(docs):
        return [[] for _ in docs]
    vec = TfidfVectorizer(analyzer=lambda tokens: tokens)
    matrix = vec.fit_transform(docs).tocsr()
    terms = vec.get_feature_names_out()
    result = []
    for i in range(matrix.shape[0]):
        row = matrix.getrow(i)
        top = sorted(zip(row.indices, row.data), key=lambda p: (-p[1], terms[p[0]]))[:k]
        result.append([terms[j].replace("_", " ") for j, _ in top])
    return result
