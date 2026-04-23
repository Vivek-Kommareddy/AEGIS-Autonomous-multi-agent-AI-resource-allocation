"""
Vector Memory — Semantic search over agent decision history.

Instead of only retrieving the N most recent decisions (recency bias),
Vector Memory lets agents find SEMANTICALLY SIMILAR past decisions —
"find decisions where I was under budget pressure and had to negotiate"

Implementation uses TF-IDF style sparse vectors (no external embeddings needed).
In production, swap for ChromaDB / OpenSearch with sentence-transformers.

This is what separates simple memory from genuinely intelligent recall.
"""

from __future__ import annotations

import logging
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class MemoryVector:
    """A vectorized memory entry."""
    agent_id: str
    tick: int
    text: str                    # Human-readable description of the decision
    vector: dict[str, float]     # TF-IDF sparse vector
    metadata: dict               # Original structured data
    satisfaction_pct: float = 0.0
    strategy: str = ""


@dataclass
class SemanticSearchResult:
    entry: MemoryVector
    similarity: float            # Cosine similarity 0-1
    rank: int


class VectorMemory:
    """
    Semantic memory store using TF-IDF sparse vectors.

    Stores agent decisions as text descriptions and enables
    similarity search to recall contextually relevant past experiences.

    Example queries:
        "budget crunch negotiation"      → finds past tough-budget decisions
        "fraud detection SLA violation"  → finds past SLA breach incidents
        "coalition GPU sharing"          → finds past coalition successes
    """

    def __init__(self):
        self._store: dict[str, list[MemoryVector]] = defaultdict(list)
        self._idf_cache: dict[str, float] = {}
        self._doc_count: int = 0
        self._term_doc_freq: Counter = Counter()
        logger.info("Vector Memory initialized (TF-IDF semantic search)")

    def _tokenize(self, text: str) -> list[str]:
        """Simple tokenizer — lowercase, strip punctuation, split."""
        text = text.lower()
        text = re.sub(r"[^\w\s]", " ", text)
        return [t for t in text.split() if len(t) > 2]

    def _compute_tf(self, tokens: list[str]) -> dict[str, float]:
        """Term frequency (log-normalized)."""
        counts = Counter(tokens)
        max_count = max(counts.values(), default=1)
        return {term: 1 + math.log(count / max_count + 1) for term, count in counts.items()}

    def _update_idf(self, tokens: set[str]) -> None:
        """Update inverse document frequency for new document terms."""
        self._doc_count += 1
        for term in tokens:
            self._term_doc_freq[term] += 1
        # Invalidate IDF cache
        self._idf_cache = {}

    def _get_idf(self, term: str) -> float:
        """IDF with smoothing."""
        if term not in self._idf_cache:
            df = self._term_doc_freq.get(term, 0)
            self._idf_cache[term] = math.log((self._doc_count + 1) / (df + 1)) + 1
        return self._idf_cache[term]

    def _vectorize(self, text: str) -> dict[str, float]:
        """Convert text to TF-IDF vector."""
        tokens = self._tokenize(text)
        if not tokens:
            return {}
        tf = self._compute_tf(tokens)
        return {term: tf_val * self._get_idf(term) for term, tf_val in tf.items()}

    def _cosine_similarity(self, vec_a: dict[str, float], vec_b: dict[str, float]) -> float:
        """Cosine similarity between two sparse vectors."""
        if not vec_a or not vec_b:
            return 0.0
        common = set(vec_a.keys()) & set(vec_b.keys())
        if not common:
            return 0.0
        dot = sum(vec_a[t] * vec_b[t] for t in common)
        norm_a = math.sqrt(sum(v * v for v in vec_a.values()))
        norm_b = math.sqrt(sum(v * v for v in vec_b.values()))
        return dot / (norm_a * norm_b + 1e-9)

    def _decision_to_text(self, agent_id: str, decision: dict) -> str:
        """Convert a structured decision into a searchable text description."""
        tick = decision.get("tick", 0)
        sat = decision.get("satisfaction_pct", 0)
        strategy = decision.get("strategy", "")
        mult = decision.get("bid_multiplier", 1.0)

        # Enrich with contextual keywords for better semantic search
        keywords = [agent_id.replace("_", " "), f"tick {tick}", strategy.lower()]

        if sat < 60:
            keywords.extend(["severe under allocation", "resource starvation", "poor outcome"])
        elif sat < 80:
            keywords.extend(["under allocation", "partial resources", "negotiation needed"])
        elif sat > 95:
            keywords.extend(["full allocation", "excellent outcome", "sufficient resources"])

        if mult > 1.1:
            keywords.extend(["aggressive bidding", "high bid multiplier", "increased bid"])
        elif mult < 0.9:
            keywords.extend(["conservative bidding", "reduced bid", "cost saving"])

        return " ".join(keywords) + f" satisfaction {sat:.0f} percent {strategy}"

    def store(self, agent_id: str, decision: dict) -> None:
        """Store a decision as a vector in semantic memory."""
        text = self._decision_to_text(agent_id, decision)
        tokens = self._tokenize(text)
        self._update_idf(set(tokens))
        vector = self._vectorize(text)

        entry = MemoryVector(
            agent_id=agent_id,
            tick=decision.get("tick", 0),
            text=text,
            vector=vector,
            metadata=decision,
            satisfaction_pct=decision.get("satisfaction_pct", 0),
            strategy=decision.get("strategy", ""),
        )
        self._store[agent_id].append(entry)

        # Keep max 200 entries per agent
        if len(self._store[agent_id]) > 200:
            self._store[agent_id] = self._store[agent_id][-200:]

    def search(
        self,
        agent_id: str,
        query: str,
        top_k: int = 5,
        min_similarity: float = 0.1,
    ) -> list[SemanticSearchResult]:
        """
        Semantic search — find past decisions most similar to the query.

        Example queries:
            "budget crunch under allocation negotiation"
            "SLA violation critical service"
            "coalition formation GPU"
        """
        entries = self._store.get(agent_id, [])
        if not entries:
            return []

        query_vec = self._vectorize(query)
        if not query_vec:
            return []

        scored = [
            (entry, self._cosine_similarity(query_vec, entry.vector))
            for entry in entries
        ]
        scored = [(e, s) for e, s in scored if s >= min_similarity]
        scored.sort(key=lambda x: x[1], reverse=True)

        return [
            SemanticSearchResult(entry=e, similarity=round(s, 3), rank=i + 1)
            for i, (e, s) in enumerate(scored[:top_k])
        ]

    def recall_similar_situations(
        self, agent_id: str, current_context: dict, top_k: int = 3
    ) -> list[dict]:
        """
        Build a query from current context and return similar past decisions
        formatted for use as memory_context in SkillContext.
        """
        budget_remaining = current_context.get("budget_remaining", 1000)
        budget_total = current_context.get("budget_total", 1000)
        budget_pct = (budget_remaining / max(budget_total, 1)) * 100

        # Build semantic query from current situation
        query_parts = []
        if budget_pct < 25:
            query_parts.append("budget crunch tight resources")
        if budget_pct < 50:
            query_parts.append("budget pressure")
        query_parts.append(f"agent {agent_id.replace('_', ' ')}")
        query_parts.append("allocation negotiation strategy")

        query = " ".join(query_parts)
        results = self.search(agent_id, query, top_k=top_k)

        return [
            {
                "tick": r.entry.tick,
                "satisfaction_pct": r.entry.satisfaction_pct,
                "strategy": r.entry.strategy,
                "bid_multiplier": r.entry.metadata.get("bid_multiplier", 1.0),
                "similarity": r.similarity,
                "context": r.entry.text[:80],
            }
            for r in results
        ]

    def get_stats(self) -> dict:
        total_entries = sum(len(v) for v in self._store.values())
        return {
            "total_entries": total_entries,
            "agents_tracked": len(self._store),
            "vocabulary_size": len(self._term_doc_freq),
            "documents_indexed": self._doc_count,
        }
