"""Preprocesado NLP: limpieza, normalización, stopwords, stemming por idioma y términos con prefijo.

Mejoras sobre la versión inicial:
- Limpia encabezados de sección ([Verse], [Chorus]), anotaciones de producción y URLs.
- Normaliza contracciones/slang (don't -> do not, pa' -> para, lookin' -> looking).
- Elimina muletillas musicales (uh, yeah, oh, ...).
- Detecta el idioma por línea para letras bilingües (muchas canciones mezclan es/en).
- Genera unigramas y bigramas: "música ligera" se convierte en un término compuesto.
- La consulta pasa exactamente por el mismo pipeline que los documentos.
"""
import re
import unicodedata
from functools import lru_cache

from langdetect import DetectorFactory, detect, detect_langs
from nltk.stem import PorterStemmer, SnowballStemmer

from . import config

DetectorFactory.seed = 0
LANGS = ("es", "en")
_stem = {"es": SnowballStemmer("spanish").stem, "en": PorterStemmer().stem}

_ES_BASIC = ("de la que el en y a los se del las un por con no una su para es al lo como mas pero sus le ya o "
             "este si porque esta entre cuando muy sin sobre tambien me hasta hay donde quien desde todo nos "
             "todos uno les ni contra otros ese eso ante ellos e esto antes algunos que unos yo otro otras otra "
             "el tanto esa estos mucho nada muchos cual poco ella estar estas algo nosotros mi mis tu te ti tus")

# Muletillas y vocalizaciones que no aportan significado musical.
MUSIC_FILLERS = {
    "uh", "oh", "ah", "eh", "ey", "hey", "yeah", "yea", "woah", "whoa", "mmm", "hmm",
    "na", "la", "laa", "da", "dum", "sh", "shh", "ay", "uy", "wow", "ok", "okay",
    "uhh", "ahh", "ohh", "ehh", "yuh", "ya", "yah", "huh", "mm", "hm",
    "num", "bum", "ba", "be", "doo", "bu", "dee", "dah", "nana", "lala", "ra", "ta",
}

# Contracciones y jerga. Se aplican después de quitar apóstrofos.
SLANG = {
    "es": {
        "pa": "para", "pal": "para", "pala": "para", "toa": "toda", "to": "todo",
        "na": "nada", "pue": "pues", "tons": "entonces", "mija": "mi hija",
        "mijo": "mi hijo", "toy": "estoy", "tas": "estas", "ta": "esta",
        "quio": "quiero", "pa'lla": "para alla",
    },
    "en": {
        "cause": "because", "cuz": "because", "em": "them", "dont": "do not",
        "cant": "can not", "wont": "will not", "aint": "is not", "im": "i am",
        "ive": "i have", "gonna": "going to", "wanna": "want to", "gotta": "got to",
        "lookin": "looking", "tryin": "trying", "givin": "giving", "livin": "living",
        "lovin": "loving", "feelin": "feeling", "nothin": "nothing", "somethin": "something",
    },
}

_SECTION = re.compile(r"^\s*\[[^\]]+\]\s*$", re.M)
_ANNOT = re.compile(
    r"\((?:x\d+|\d+x|feat\.?[^)]*|ft\.?[^)]*|remaster[^)]*|live[^)]*|version[^)]*|"
    r"official[^)]*|audio[^)]*|video[^)]*|lyrics?[^)]*|spotify[^)]*)\)",
    re.I,
)
_URL = re.compile(r"https?://\S+|www\.\S+|\S+@\S+")
_REPEAT = re.compile(r"(.)\1{2,}")


def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def normalize(text: str) -> str:
    """Minúsculas, sin acentos, apóstrofos unificados y letras repetidas colapsadas (amoooor -> amor)."""
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.lower().replace("’", "'").replace("`", "'")
    return _REPEAT.sub(r"\1", text)


def clean_text(text: str) -> str:
    """Quita ruido típico de letras: encabezados, créditos, URLs y anotaciones de producción."""
    text = _URL.sub(" ", text or "")
    text = _SECTION.sub(" ", text)
    text = _ANNOT.sub(" ", text)
    return text


def _load_stopwords():
    try:
        import nltk
        from nltk.corpus import stopwords
        try:
            stopwords.words("english")
        except LookupError:
            nltk.download("stopwords", quiet=True)
        raw = {"en": stopwords.words("english"), "es": stopwords.words("spanish")}
    except Exception:  # sin red / sin corpus: lista mínima
        from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS
        raw = {"en": ENGLISH_STOP_WORDS, "es": _ES_BASIC.split()}
    return {k: {strip_accents(w.lower()) for w in v} for k, v in raw.items()}


STOP = _load_stopwords()
STOP_ALL = STOP["es"] | STOP["en"] | MUSIC_FILLERS


def tokenize(text: str):
    return re.findall(r"[a-z0-9]+", normalize(text).replace("'", ""))


@lru_cache(maxsize=8192)
def _line_language(line: str):
    """Idioma de una línea; usa palabras funcionales y, si no, langdetect con confianza alta.

    langdetect falla con frases cortas ("I want a girl like me" -> afrikáans), así que primero
    contamos stopwords ES/EN, que es mucho más robusto para líneas de canciones.
    """
    words = re.findall(r"[a-z]+", normalize(line))
    if not words:
        return None
    es_hits = sum(w in STOP["es"] for w in words)
    en_hits = sum(w in STOP["en"] for w in words)
    if es_hits or en_hits:
        return "es" if es_hits > en_hits else "en" if en_hits > es_hits else None
    if len(words) < 5:
        return None
    try:
        top = detect_langs(line)[0]
    except Exception:
        return None
    return top.lang if top.lang in LANGS and top.prob >= 0.90 else None


def doc_terms(text: str, lang: str, ngrams: bool = True):
    """Términos de un texto. Con LANG_PREFIX cada stem lleva su idioma ('es:music' != 'en:music').

    El idioma se detecta por línea cuando es posible; si no, se usa `lang`. Así una canción
    etiquetada 'es' pero con coro en inglés no mete palabras inglesas en el stemmer español.
    """
    lang = lang if lang in LANGS else "es"
    out = []
    for line in clean_text(text).splitlines():
        line_lang = (_line_language(line) if config.LINE_LANG else None) or lang
        line_terms = []
        for raw in tokenize(line):
            for t in SLANG[line_lang].get(raw, raw).split():
                if t in STOP_ALL or (len(t) < 2 and not t.isdigit()):
                    continue
                s = _stem[line_lang](t)
                line_terms.append(f"{line_lang}:{s}" if config.LANG_PREFIX else s)
        out.extend(line_terms)
        if ngrams and config.NGRAM:  # bigramas dentro de la misma línea, no entre líneas
            out.extend(f"{a}|{b}" for a, b in zip(line_terms, line_terms[1:]))
    return out


def query_terms(query: str):
    """La consulta se expande a ambos idiomas (con 1-2 palabras langdetect no es fiable)."""
    seen, out = set(), []
    for lang in LANGS:
        for t in doc_terms(query, lang):
            if t not in seen:
                seen.add(t)
                out.append(t)
    return out


def dedupe_lines(text: str) -> str:
    """Quita líneas repetidas: evita que un estribillo repetido 20 veces domine el TF-IDF."""
    seen, out = set(), []
    for line in text.splitlines():
        key = " ".join(tokenize(line))
        if key and key not in seen:
            seen.add(key)
            out.append(line.strip())
    return "\n".join(out)


def normalize_title(text: str) -> str:
    """Título normalizado para comparaciones exactas (sin acentos, puntuación ni mayúsculas)."""
    return " ".join(tokenize(text))


def detect_lang(text: str):
    try:
        code = detect(text)
    except Exception:
        return None
    return code if code in LANGS else None
