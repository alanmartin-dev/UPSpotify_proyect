"""Configuración. Todo se puede cambiar con variables de entorno (útil para ablaciones en el informe)."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SONGS_CSV = Path(os.getenv("UPS_SONGS", ROOT / "data" / "songs.csv"))
INDEX_PATH = Path(os.getenv("UPS_INDEX", ROOT / "data" / "index.joblib"))

EMBEDDER = os.getenv("UPS_EMBEDDER", "auto")  # auto | sbert | lsa | api | ollama
SBERT_MODEL = os.getenv("UPS_SBERT_MODEL", "paraphrase-multilingual-MiniLM-L12-v2")
EMBED_MODEL = os.getenv("UPS_EMBED_MODEL", "text-embedding-3-small")
EMBED_URL = os.getenv("UPS_EMBED_URL", "https://api.openai.com/v1")
EMBED_KEY = os.getenv("UPS_EMBED_KEY", os.getenv("OPENAI_API_KEY", ""))

ALPHA = float(os.getenv("UPS_ALPHA", 0.6))    # peso de título+artista frente a la letra (modo tfidf)
LAMBDA = float(os.getenv("UPS_LAMBDA", 0.5))  # peso de TF-IDF frente a embeddings (modo híbrido)
MAX_PER_ARTIST = int(os.getenv("UPS_MAX_PER_ARTIST", 2))  # tope por artista en las recomendaciones
MAX_PER_GENRE = int(os.getenv("UPS_MAX_PER_GENRE", 0))    # 0 = sin tope

LANG_PREFIX = os.getenv("UPS_PREFIX", "1") == "1"      # 0 = vocabulario compartido (para comparar)
SUBLINEAR = os.getenv("UPS_SUBLINEAR", "1") == "1"     # 0 = tf lineal (para comparar)
NGRAM = os.getenv("UPS_NGRAM", "1") == "1"             # bigramas para frases ("musica ligera")
LINE_LANG = os.getenv("UPS_LINE_LANG", "1") == "1"     # idioma por línea para letras bilingües

INTENT = os.getenv("UPS_INTENT", "1") == "1"           # capa de intención género/estado de ánimo
GENRE_BOOST = float(os.getenv("UPS_GENRE_BOOST", 0.35))  # peso del prior de género en el híbrido
MIN_SCORE = float(os.getenv("UPS_MIN_SCORE", 0.05))      # umbral para no rellenar con ruido
MIN_REC_SCORE = float(os.getenv("UPS_MIN_REC_SCORE", 0.04))
EXACT_TITLE_BOOST = float(os.getenv("UPS_EXACT_TITLE_BOOST", 0.25))
REC_META_WEIGHT = float(os.getenv("UPS_REC_META_WEIGHT", 0.35))
REC_BODY_WEIGHT = float(os.getenv("UPS_REC_BODY_WEIGHT", 0.55))
REC_EMB_WEIGHT = float(os.getenv("UPS_REC_EMB_WEIGHT", 0.10))
REC_GENRE_BOOST = float(os.getenv("UPS_REC_GENRE_BOOST", 0.08))
