"""Embeddings: SBERT multilingüe, API compatible OpenAI, Ollama o LSA (respaldo offline)."""
import numpy as np
import requests
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize


class SBertEmbedder:
    kind = "sbert"

    def __init__(self, model_name: str):
        from sentence_transformers import SentenceTransformer
        self.model_name = model_name
        self.model = SentenceTransformer(model_name)

    def fit_transform(self, texts):
        return self.encode(texts)

    def encode(self, texts):
        v = self.model.encode(list(texts), normalize_embeddings=True, show_progress_bar=False)
        return np.asarray(v, dtype=np.float32)


class APIEmbedder:
    """Embeddings vía API compatible con OpenAI (OpenAI, DeepSeek-compatible, vLLM, LM Studio...).

    Ejemplo:
      UPS_EMBEDDER=api UPS_EMBED_URL=https://api.openai.com/v1 UPS_EMBED_KEY=sk-...
      UPS_EMBED_MODEL=text-embedding-3-small
    """
    kind = "api"

    def __init__(self, model: str, base_url: str, api_key: str, batch_size: int = 64):
        if not api_key:
            raise RuntimeError("UPS_EMBED_KEY/OPENAI_API_KEY no está definida")
        self.model_name = model
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.batch_size = batch_size

    def fit_transform(self, texts):
        return self.encode(texts)

    def encode(self, texts):
        texts = list(texts)
        out = []
        for i in range(0, len(texts), self.batch_size):
            batch = texts[i:i + self.batch_size]
            r = requests.post(
                f"{self.base_url}/embeddings",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={"model": self.model_name, "input": batch},
                timeout=120,
            )
            r.raise_for_status()
            data = sorted(r.json()["data"], key=lambda x: x.get("index", 0))
            out.extend(x["embedding"] for x in data)
        return normalize(np.asarray(out, dtype=np.float32))


class OllamaEmbedder:
    """Embeddings locales con Ollama. Ejemplo: `ollama pull nomic-embed-text`.

    UPS_EMBEDDER=ollama UPS_EMBED_URL=http://localhost:11434 UPS_EMBED_MODEL=nomic-embed-text
    """
    kind = "ollama"

    def __init__(self, model: str, base_url: str = "http://localhost:11434"):
        self.model_name = model
        self.base_url = base_url.rstrip("/")

    def fit_transform(self, texts):
        return self.encode(texts)

    def encode(self, texts):
        texts = list(texts)
        try:
            r = requests.post(f"{self.base_url}/api/embed",
                              json={"model": self.model_name, "input": texts}, timeout=120)
            r.raise_for_status()
            return normalize(np.asarray(r.json()["embeddings"], dtype=np.float32))
        except Exception:
            out = []
            for text in texts:
                r = requests.post(f"{self.base_url}/api/embeddings",
                                  json={"model": self.model_name, "prompt": text}, timeout=120)
                r.raise_for_status()
                out.append(r.json()["embedding"])
            return normalize(np.asarray(out, dtype=np.float32))


class LSAEmbedder:
    """TF-IDF + SVD. No es un LLM, pero captura co-ocurrencias y permite probar todo el flujo sin internet."""
    kind = "lsa"

    def __init__(self, dims: int = 100):
        self.dims = dims

    def fit_transform(self, texts):
        self.vec = TfidfVectorizer(sublinear_tf=True, strip_accents="unicode", max_df=0.9)
        X = self.vec.fit_transform(texts)
        self.svd = TruncatedSVD(
            n_components=max(2, min(self.dims, X.shape[1] - 1, X.shape[0] - 1)),
            random_state=0,
        )
        return normalize(self.svd.fit_transform(X)).astype(np.float32)

    def encode(self, texts):
        return normalize(self.svd.transform(self.vec.transform(list(texts)))).astype(np.float32)


def make_embedder(kind: str, model_name: str, url: str = "", api_key: str = ""):
    kind = (kind or "auto").lower()
    if kind in ("auto", "sbert"):
        try:
            return SBertEmbedder(model_name)
        except Exception as e:
            if kind == "sbert":
                raise
            print(f"[aviso] SBERT no disponible ({type(e).__name__}); uso LSA como respaldo")
    if kind == "api":
        try:
            return APIEmbedder(model_name, url or "https://api.openai.com/v1", api_key)
        except Exception as e:
            print(f"[aviso] API embeddings no disponible ({type(e).__name__}); uso LSA como respaldo")
    if kind == "ollama":
        try:
            emb = OllamaEmbedder(model_name, url or "http://localhost:11434")
            emb.encode(["prueba"])  # verificación temprana
            return emb
        except Exception as e:
            print(f"[aviso] Ollama no disponible ({type(e).__name__}); uso LSA como respaldo")
    return LSAEmbedder()
