"""Estructuras clásicas de IR vistas en clase: Hash Polinomial, Tabla Hash, Full Inverted Index y Jaccard."""

from dataclasses import dataclass, field


def polynomial_hash(token: str, base: int = 31, prime: int = 1_000_000_007) -> int:
    """Rolling hash polinomial determinístico: sum(ord(c) * base^i) mod prime."""
    h = 0
    for ch in token:
        h = (h * base + ord(ch)) % prime
    return h


@dataclass
class Posting:
    song_id: int
    tf: int = 0
    positions: list[int] = field(default_factory=list)


class HashInvertedIndex:
    """Tabla Hash con encadenamiento que almacena un Full Inverted Index (con posiciones)."""

    def __init__(self, num_buckets: int = 16_381) -> None:  # primo cercano a 2^14
        self.num_buckets = num_buckets
        # Cada casilla guarda una lista de tuplas: (term, hash_full, dict[song_id, Posting])
        self.buckets: list[list[tuple[str, int, dict[int, Posting]]]] = [[] for _ in range(num_buckets)]
        self.doc_terms: dict[int, set[str]] = {}

    def _bucket_index(self, token: str) -> tuple[int, int]:
        h = polynomial_hash(token)
        return h % self.num_buckets, h

    def add_document(self, song_id: int, tokens: list[str]) -> None:
        self.doc_terms[song_id] = set(tokens)
        for pos, token in enumerate(tokens):
            b_idx, h_full = self._bucket_index(token)
            bucket = self.buckets[b_idx]

            postings_map = None
            for term, _, p_map in bucket:
                if term == token:
                    postings_map = p_map
                    break

            if postings_map is None:
                postings_map = {}
                bucket.append((token, h_full, postings_map))

            if song_id not in postings_map:
                postings_map[song_id] = Posting(song_id=song_id, tf=1, positions=[pos])
            else:
                entry = postings_map[song_id]
                entry.tf += 1
                entry.positions.append(pos)

    def get_postings(self, token: str) -> list[Posting]:
        b_idx, _ = self._bucket_index(token)
        for term, _, postings_map in self.buckets[b_idx]:
            if term == token:
                return list(postings_map.values())
        return []

    def candidate_song_ids(self, query_tokens: list[str]) -> set[int]:
        """Recupera en O(1) por término solo las canciones que contienen al menos un token."""
        candidates: set[int] = set()
        for token in query_tokens:
            for posting in self.get_postings(token):
                candidates.add(posting.song_id)
        return candidates

    def jaccard_search(self, query_tokens: list[str], top_k: int = 10) -> list[tuple[int, float]]:
        """Ranking binario con coeficiente de Jaccard |Q ∩ D| / |Q ∪ D| solo sobre candidatos del índice."""
        q_set = set(query_tokens)
        if not q_set:
            return []

        scored: list[tuple[int, float]] = []
        for song_id in self.candidate_song_ids(query_tokens):
            d_set = self.doc_terms[song_id]
            inter = len(q_set & d_set)
            union = len(q_set | d_set)
            if union > 0 and inter > 0:
                scored.append((song_id, inter / union))

        scored.sort(key=lambda x: (-x[1], x[0]))
        return scored[:top_k]

    def stats(self) -> dict[str, int | float]:
        """Métricas de ocupación y colisiones de la Tabla Hash para el informe LaTeX."""
        used_buckets = sum(1 for b in self.buckets if len(b) > 0)
        collision_buckets = sum(1 for b in self.buckets if len(b) > 1)
        total_terms = sum(len(b) for b in self.buckets)
        extra_chained_items = sum(max(0, len(b) - 1) for b in self.buckets)
        return {
            "num_buckets": self.num_buckets,
            "total_terms": total_terms,
            "load_factor": round(total_terms / self.num_buckets, 4),
            "used_buckets": used_buckets,
            "collision_buckets": collision_buckets,
            "extra_chained_items": extra_chained_items,
        }