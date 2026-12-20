"""Hybrid retrieval: Pinecone dense + BM25 sparse, fused with RRF, optional rerank.

Dense search catches meaning ("AI chip sales" ~ "Data Center revenue"); BM25
catches exact tokens that embeddings blur (segment names like "DCAI" or "CCPG",
line items like "diluted EPS"). Reciprocal Rank Fusion merges the two ranked
lists without needing their scores to be comparable. The Pinecone-hosted
bge-reranker-v2-m3 cross-encoder then re-orders the fused candidates.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from functools import lru_cache

from rank_bm25 import BM25Okapi

from chip_10k_rag import config

RRF_K = 60
TOKEN_RE = re.compile(r"[a-z0-9]+(?:[.,][0-9]+)*")


def tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall(text.lower())


@dataclass
class Hit:
    id: str
    text: str
    metadata: dict
    scores: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {"id": self.id, "text": self.text, "metadata": self.metadata, "scores": self.scores}


def _matches(meta: dict, filters: dict) -> bool:
    for k, v in filters.items():
        if isinstance(v, (list, tuple, set)):
            if meta.get(k) not in v:
                return False
        elif meta.get(k) != v:
            return False
    return True


def _pinecone_filter(filters: dict) -> dict | None:
    if not filters:
        return None
    return {k: ({"$in": list(v)} if isinstance(v, (list, tuple, set)) else {"$eq": v}) for k, v in filters.items()}


class HybridRetriever:
    def __init__(self, strategy: str):
        from langchain_pinecone import PineconeVectorStore
        from pinecone import Pinecone

        self.strategy = strategy
        path = config.PROJECT_ROOT / "data" / "chunks" / f"{strategy}.jsonl"
        self.docs = [json.loads(line) for line in path.open()]
        self.by_id = {d["id"]: d for d in self.docs}
        self.bm25 = BM25Okapi([tokenize(d["text"]) for d in self.docs])

        self.pc = Pinecone(api_key=config.require("PINECONE_API_KEY"))
        self.store = PineconeVectorStore(
            index=self.pc.Index(config.INDEX_NAME),
            embedding=config.get_embeddings(),
            namespace=config.NAMESPACES[strategy],
        )

    def dense(self, query: str, k: int, filters: dict) -> list[str]:
        results = self.store.similarity_search_with_score(query, k=k, filter=_pinecone_filter(filters))
        return [doc.id for doc, _ in results]

    def sparse(self, query: str, k: int, filters: dict) -> list[str]:
        scores = self.bm25.get_scores(tokenize(query))
        ranked = sorted(
            (i for i, d in enumerate(self.docs) if _matches(d["metadata"], filters)),
            key=lambda i: scores[i],
            reverse=True,
        )
        return [self.docs[i]["id"] for i in ranked[:k] if scores[i] > 0]

    def rerank(self, query: str, hits: list[Hit], top_n: int) -> list[Hit]:
        out = self.pc.inference.rerank(
            model=config.RERANK_MODEL,
            query=query,
            documents=[{"id": h.id, "text": h.text} for h in hits],
            rank_fields=["text"],
            top_n=top_n,
            return_documents=False,
            parameters={"truncate": "END"},
        )
        ranked = []
        for r in out.data:
            h = hits[r.index]
            h.scores["rerank"] = round(float(r.score), 4)
            ranked.append(h)
        return ranked

    def search(
        self,
        query: str,
        filters: dict | None = None,
        top_n: int = 5,
        candidates: int = 20,
        rerank: bool = True,
        mode: str = "hybrid",  # "hybrid" | "dense" | "sparse"
    ) -> tuple[list[Hit], dict]:
        filters = {k: v for k, v in (filters or {}).items() if v not in (None, [], "")}
        t = {}
        t0 = time.perf_counter()
        dense_ids = self.dense(query, candidates, filters) if mode in ("hybrid", "dense") else []
        t["dense_ms"] = round((time.perf_counter() - t0) * 1000)
        t0 = time.perf_counter()
        sparse_ids = self.sparse(query, candidates, filters) if mode in ("hybrid", "sparse") else []
        t["sparse_ms"] = round((time.perf_counter() - t0) * 1000)

        fused: dict[str, float] = {}
        ranks: dict[str, dict] = {}
        for name, ids in (("dense_rank", dense_ids), ("bm25_rank", sparse_ids)):
            for r, i in enumerate(ids):
                fused[i] = fused.get(i, 0.0) + 1.0 / (RRF_K + r + 1)
                ranks.setdefault(i, {})[name] = r + 1
        order = sorted(fused, key=fused.get, reverse=True)[:candidates]
        hits = [
            Hit(i, self.by_id[i]["text"], self.by_id[i]["metadata"], {**ranks[i], "rrf": round(fused[i], 5)})
            for i in order
            if i in self.by_id
        ]
        if rerank and hits:
            t0 = time.perf_counter()
            hits = self.rerank(query, hits, top_n)
            t["rerank_ms"] = round((time.perf_counter() - t0) * 1000)
        else:
            hits = hits[:top_n]
        return hits, t


@lru_cache(maxsize=4)
def get_retriever(strategy: str = "semantic") -> HybridRetriever:
    return HybridRetriever(strategy)
