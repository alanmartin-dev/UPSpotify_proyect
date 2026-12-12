"""F8 — Modelos de embeddings (sentence-transformers, CPU, float32).

- `qwen3`: Qwen/Qwen3-Embedding-0.6B, embedding derivado del LLM Qwen3 (el del bono). 1024 dims, 32 k tokens,
  multilingüe. Las consultas llevan una instrucción (formato de Qwen: "Instruct: …\\nQuery:"), los documentos no.
- `minilm`: paraphrase-multilingual-MiniLM-L12-v2 (SBERT, familia BERT; el de la rama feat/hybrid-ensemble-search).
  Solo como comparación: no es un LLM y lee hasta 128 tokens.
float32 a propósito: en esta CPU bfloat16 fue 2,5× más lento (medido en la F8).
"""

from dataclasses import dataclass

import numpy as np

# Experimento embed-fragmentos (300 versos + 300 títulos, seed 42), con máx(canción, estrofas): esta instrucción
# dio verso R@1 0.640 / título 0.820, frente a 0.577 / 0.793 con la anterior ("Given a song title, an artist, a
# fragment of lyrics or a description, retrieve the song it refers to").
SONG_TASK = "Given a fragment of song lyrics, retrieve the song whose lyrics contain this fragment"


@dataclass(frozen=True)
class EmbeddingModelSpec:
    key: str
    hf_id: str
    query_prompt: str | None  # se antepone a la consulta; None = sin instrucción
    revision: str             # commit de Hugging Face: otra PC descarga los mismos pesos que dieron los vectores
    min_score: float = 0.0    # coseno mínimo; medido en la F8: con embeddings ningún umbral separa ruido de consultas reales


MODELS = {
    "qwen3": EmbeddingModelSpec("qwen3", "Qwen/Qwen3-Embedding-0.6B", f"Instruct: {SONG_TASK}\nQuery:",
                                "97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3"),
    "minilm": EmbeddingModelSpec("minilm", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2", None,
                                 "e8f8c211226b894fcb81acc59f3b34ba3efd5f42"),
}


class SentenceTransformerEmbedder:
    def __init__(self, spec: EmbeddingModelSpec, query_prompt: str | None = ...):
        import torch
        from sentence_transformers import SentenceTransformer

        self.spec = spec
        self.model_name = spec.hf_id
        self.query_prompt = spec.query_prompt if query_prompt is ... else query_prompt
        self._model = SentenceTransformer(spec.hf_id, revision=spec.revision, device="cpu", model_kwargs={"dtype": torch.float32})

    @property
    def max_tokens(self) -> int:
        return int(self._model.max_seq_length)

    def encode_documents(self, texts: list[str], batch_size: int = 4) -> np.ndarray:
        return self._model.encode(texts, batch_size=batch_size, normalize_embeddings=True, convert_to_numpy=True)

    def encode_query(self, text: str) -> np.ndarray:
        return self._model.encode([text], prompt=self.query_prompt, normalize_embeddings=True,
                                  convert_to_numpy=True)[0]


def load_embedder(key: str) -> SentenceTransformerEmbedder:
    if key not in MODELS:
        raise ValueError(f"modelo de embeddings desconocido {key!r}; válidos: {', '.join(MODELS)}")
    return SentenceTransformerEmbedder(MODELS[key])
