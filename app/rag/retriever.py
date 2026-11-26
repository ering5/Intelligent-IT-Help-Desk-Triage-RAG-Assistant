"""Hybrid BM25 + TF-IDF (word & character) retriever persisted in models/rag_index.joblib."""

from __future__ import annotations

import math
import re
from collections import Counter
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.config import KB_DIR, KB_UPLOADS_DIR, MODELS_DIR, RAG_INDEX_PATH
from app.rag.chunker import KBChunk, load_kb_directory

_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9._/-]*")
_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "for", "from",
    "has", "have", "how", "i", "if", "in", "is", "it", "my", "of", "on", "or",
    "our", "that", "the", "their", "them", "this", "to", "us", "was", "we",
    "what", "when", "where", "which", "who", "why", "will", "with", "you", "your",
}


def tokenize(text: str) -> list[str]:
    """Tokenize technical IT text while retaining error codes, paths, and flags."""
    tokens = _TOKEN_RE.findall((text or "").lower())
    return [t for t in tokens if len(t) > 1 and t not in _STOPWORDS]


class HybridRetriever:
    """Combines Okapi BM25, Word TF-IDF Cosine, and Char TF-IDF Cosine scoring."""

    def __init__(
        self,
        kb_dir: Path = KB_DIR,
        uploads_dir: Path = KB_UPLOADS_DIR,
        index_path: Path = RAG_INDEX_PATH,
        auto_build: bool = True,
    ) -> None:
        self.kb_dir = kb_dir
        self.uploads_dir = uploads_dir
        self.index_path = index_path

        self.docs_meta: list[dict[str, Any]] = []
        self.chunks: list[KBChunk] = []
        self.word_vectorizer: TfidfVectorizer | None = None
        self.word_matrix: Any = None
        self.char_vectorizer: TfidfVectorizer | None = None
        self.char_matrix: Any = None

        # BM25 state
        self.doc_term_freqs: list[Counter[str]] = []
        self.doc_lengths: np.ndarray = np.array([])
        self.avg_doc_len: float = 1.0
        self.idf: dict[str, float] = {}

        if self.index_path.exists():
            self._load_index()
        elif auto_build:
            self.rebuild_index()

    def rebuild_index(self) -> dict[str, int]:
        """Re-scan KB files, build hybrid BM25 + TF-IDF index, and save to models/."""
        self.docs_meta, self.chunks = load_kb_directory(self.kb_dir, self.uploads_dir)
        corpus = [c.searchable_text for c in self.chunks]

        if not corpus:
            self.word_vectorizer = None
            self.word_matrix = None
            self.char_vectorizer = None
            self.char_matrix = None
            self.doc_term_freqs = []
            self.doc_lengths = np.array([])
            self.avg_doc_len = 1.0
            self.idf = {}
            self._save_index()
            return {"documents": 0, "chunks": 0}

        # Word TF-IDF
        self.word_vectorizer = TfidfVectorizer(
            ngram_range=(1, 2),
            sublinear_tf=True,
            stop_words="english",
            token_pattern=r"(?u)\b[a-zA-Z0-9][a-zA-Z0-9._/-]*\b",
        )
        self.word_matrix = self.word_vectorizer.fit_transform(corpus)

        # Character n-gram TF-IDF for typo/error-code resilience
        self.char_vectorizer = TfidfVectorizer(
            analyzer="char_wb",
            ngram_range=(3, 5),
            min_df=1,
            sublinear_tf=True,
            max_features=12000,
        )
        self.char_matrix = self.char_vectorizer.fit_transform(corpus)

        # Okapi BM25 structures
        self.doc_term_freqs = [Counter(tokenize(text)) for text in corpus]
        self.doc_lengths = np.array([sum(tf.values()) for tf in self.doc_term_freqs], dtype=float)
        self.avg_doc_len = float(np.mean(self.doc_lengths)) if len(self.doc_lengths) else 1.0

        n_docs = len(corpus)
        df: Counter[str] = Counter()
        for tf in self.doc_term_freqs:
            for term in tf:
                df[term] += 1
        self.idf = {
            term: math.log(1.0 + (n_docs - freq + 0.5) / (freq + 0.5))
            for term, freq in df.items()
        }

        self._save_index()
        return {"documents": len(self.docs_meta), "chunks": len(self.chunks)}

    def _save_index(self) -> None:
        MODELS_DIR.mkdir(parents=True, exist_ok=True)
        payload = {
            "docs_meta": self.docs_meta,
            "chunks": self.chunks,
            "word_vectorizer": self.word_vectorizer,
            "word_matrix": self.word_matrix,
            "char_vectorizer": self.char_vectorizer,
            "char_matrix": self.char_matrix,
            "doc_term_freqs": self.doc_term_freqs,
            "doc_lengths": self.doc_lengths,
            "avg_doc_len": self.avg_doc_len,
            "idf": self.idf,
        }
        joblib.dump(payload, self.index_path)

    def _load_index(self) -> None:
        payload = joblib.load(self.index_path)
        self.docs_meta = payload["docs_meta"]
        self.chunks = payload["chunks"]
        self.word_vectorizer = payload["word_vectorizer"]
        self.word_matrix = payload["word_matrix"]
        self.char_vectorizer = payload["char_vectorizer"]
        self.char_matrix = payload["char_matrix"]
        self.doc_term_freqs = payload["doc_term_freqs"]
        self.doc_lengths = payload["doc_lengths"]
        self.avg_doc_len = payload["avg_doc_len"]
        self.idf = payload["idf"]

    def _bm25_scores(self, query_tokens: list[str], k1: float = 1.5, b: float = 0.75) -> np.ndarray:
        n_docs = len(self.chunks)
        scores = np.zeros(n_docs, dtype=float)
        if not query_tokens or n_docs == 0:
            return scores

        for idx, tf in enumerate(self.doc_term_freqs):
            dl = self.doc_lengths[idx]
            norm_denom = k1 * (1.0 - b + b * (dl / max(self.avg_doc_len, 1.0)))
            doc_score = 0.0
            for term in query_tokens:
                freq = tf.get(term, 0)
                if freq > 0:
                    doc_score += self.idf.get(term, 0.0) * (freq * (k1 + 1.0)) / (freq + norm_denom)
            scores[idx] = doc_score
        return scores

    def search(
        self,
        query: str,
        top_k: int = 4,
        min_score: float = 0.08,
        source_filter: str | None = None,
    ) -> list[tuple[KBChunk, float]]:
        """Retrieve top-k chunks scored by fused BM25 + Word/Char TF-IDF similarity."""
        if not self.chunks or self.word_vectorizer is None or self.char_vectorizer is None:
            return []

        query_tokens = tokenize(query)
        bm25_raw = self._bm25_scores(query_tokens)
        bm25_max = float(np.max(bm25_raw)) if len(bm25_raw) else 0.0
        bm25_norm = (bm25_raw / bm25_max) if bm25_max > 0 else bm25_raw

        word_vec = self.word_vectorizer.transform([query])
        word_sim = cosine_similarity(word_vec, self.word_matrix)[0]

        char_vec = self.char_vectorizer.transform([query])
        char_sim = cosine_similarity(char_vec, self.char_matrix)[0]

        # Heading keyword overlap bonus
        heading_bonus = np.zeros(len(self.chunks), dtype=float)
        if query_tokens:
            q_set = set(query_tokens)
            for idx, chunk in enumerate(self.chunks):
                h_tokens = set(tokenize(f"{chunk.doc_title} {chunk.section}"))
                overlap = len(q_set & h_tokens)
                if overlap > 0:
                    heading_bonus[idx] = min(0.15, 0.05 * overlap)

        # Hybrid score fusion: keep absolute semantic strength so unrelated queries score low
        raw_lexical_gate = np.clip(bm25_raw / 4.0, 0.0, 1.0)
        fused = (
            0.40 * (bm25_norm * raw_lexical_gate)
            + 0.40 * word_sim
            + 0.20 * char_sim
            + heading_bonus * raw_lexical_gate
        )

        ranked_indices = np.argsort(fused)[::-1]
        results: list[tuple[KBChunk, float]] = []
        for idx in ranked_indices:
            score = float(fused[idx])
            if score < min_score:
                continue
            chunk = self.chunks[int(idx)]
            if source_filter and source_filter.lower() not in chunk.file_name.lower():
                continue
            results.append((chunk, round(score, 4)))
            if len(results) >= top_k:
                break

        return results


def main() -> None:
    retriever = HybridRetriever(auto_build=False)
    stats = retriever.rebuild_index()
    print(f"Indexed {stats['documents']} KB documents into {stats['chunks']} chunks -> {RAG_INDEX_PATH}")


if __name__ == "__main__":
    main()
