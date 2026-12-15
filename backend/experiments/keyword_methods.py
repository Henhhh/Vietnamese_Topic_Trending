"""Two more common keyword methods, for the comparison only (P3): TextRank and a KeyBERT-style ranking."""
from __future__ import annotations

import networkx as nx
from sentence_transformers import SentenceTransformer

from backend.experiments.compare_embeddings import MODEL, segmented

WINDOW = 4  # TextRank: tokens at most this many places apart are linked


def textrank_terms(docs: list[list[str]], k: int = 5) -> list[list[str]]:
    """TextRank: PageRank on the graph of tokens that occur near each other in one article."""
    result = []
    for tokens in docs:
        graph = nx.Graph()
        graph.add_nodes_from(tokens)
        for i, a in enumerate(tokens):
            for b in tokens[i + 1:i + WINDOW]:
                if a != b:
                    weight = graph.get_edge_data(a, b, {"weight": 0})["weight"]
                    graph.add_edge(a, b, weight=weight + 1)
        score = nx.pagerank(graph) if tokens else {}
        top = sorted(score, key=lambda t: (-score[t], t))[:k]
        result.append([t.replace("_", " ") for t in top])
    return result


def keybert_terms(articles: list[dict], docs: list[list[str]], k: int = 5) -> list[list[str]]:
    """KeyBERT's idea: rank the article's own tokens by how close their embedding is to the article's."""
    model = SentenceTransformer(MODEL, device="cpu")
    encode = lambda texts: model.encode(texts, batch_size=64, normalize_embeddings=True)
    whole = encode([segmented(a["title"], a["description"]) for a in articles])
    words = sorted({t for d in docs for t in d})
    vectors, row = encode(words), {w: i for i, w in enumerate(words)}
    result = []
    for document, tokens in zip(whole, docs):
        own = sorted(set(tokens))
        score = vectors[[row[t] for t in own]] @ document if own else []
        top = sorted(zip(own, score), key=lambda p: (-p[1], p[0]))[:k]
        result.append([t.replace("_", " ") for t, _ in top])
    return result
