"""Capa de intención: convierte consultas de género/estado de ánimo/actividad en pesos por género.

El TF-IDF puro es literal: "rock" también aparece en "they rock me". Esta capa mira la consulta
completa y, si detecta una intención clara, restringe/prioriza los géneros adecuados. Se usa solo
en el modo híbrido para no contaminar la evaluación del coseno puro (`tfidf`).
"""
import re
from dataclasses import dataclass, field

from .nlp import normalize


@dataclass
class Intent:
    name: str
    genres: dict = field(default_factory=dict)
    moods: tuple = ()
    expand: str = ""
    matched: tuple = ()

    @property
    def active(self) -> bool:
        return bool(self.genres or self.moods)

    def as_dict(self):
        return {
            "name": self.name,
            "genres": self.genres,
            "moods": list(self.moods),
            "matched": list(self.matched),
        }


# phrases se comparan sobre texto normalizado (sin acentos, minúsculas).
# genres: peso 1.0 = género principal; 0.2 = permitido pero no dominante.
RULES = [
    {
        "name": "musica_ligera",
        "phrases": ("musica ligera", "musica suave", "ligera", "ligero", "suave", "soft",
                    "easy listening", "relajante", "relajado", "acustico", "acustica", "chill",
                    "calma", "tranquilo", "tranquila"),
        "genres": {"pop": 1.0, "balada": 1.0, "acoustic": 1.0, "indie": 0.6, "rock": 0.2},
        "moods": ("ligero", "suave", "romantico", "relajado"),
        "expand": "pop balada suave acustico soft pop ballad acoustic easy listening",
    },
    {
        "name": "rock",
        "phrases": ("rock", "rocanrol", "rock and roll", "rockero", "rockera",
                    "guitarra electrica", "guitarra", "distorsion"),
        "genres": {"rock": 1.0},
        "moods": ("energetico", "rebelde"),
        "expand": "rock guitarra electrica banda rock and roll",
    },
    {
        "name": "pop",
        "phrases": ("pop", "popero", "popera"),
        "genres": {"pop": 1.0, "balada": 0.6},
        "moods": ("alegre", "romantico", "ligero"),
        "expand": "pop musica pop exito pop ballad",
    },
    {
        "name": "romantico",
        "phrases": ("romantico", "romantica", "romance", "amor", "enamorado", "enamorada",
                    "corazon", "corazones", "beso", "besos"),
        "genres": {"balada": 1.0, "pop": 0.8, "latin": 0.4},
        "moods": ("romantico",),
        "expand": "romantico balada amor corazon love ballad romantic",
    },
    {
        "name": "triste",
        "phrases": ("triste", "tristeza", "melancolico", "melancolica", "deprimente",
                    "sad", "melancholic", "desamor", "despecho"),
        "genres": {"balada": 1.0, "indie": 0.8, "pop": 0.4},
        "moods": ("triste", "melancolico"),
        "expand": "triste melancolico desamor balada sad melancholy",
    },
    {
        "name": "fiesta",
        "phrases": ("fiesta", "party", "bailar", "baile", "dance", "rumba", "celebrar",
                    "celebracion", "perreo", "discoteca"),
        "genres": {"reggaeton": 1.0, "latin": 1.0, "pop": 0.6, "electronic": 0.8},
        "moods": ("fiesta", "baile", "energetico"),
        "expand": "fiesta bailar baile dance party reggaeton latin",
    },
    {
        "name": "reggaeton",
        "phrases": ("reggaeton", "reggaetonero", "urbano", "urbana", "perreo", "trap latino"),
        "genres": {"reggaeton": 1.0, "latin": 1.0},
        "moods": ("fiesta", "baile", "urbano"),
        "expand": "reggaeton urbano latin perreo",
    },
    {
        "name": "electronica",
        "phrases": ("electronica", "electronico", "edm", "techno", "house", "trance",
                    "club", "electronic"),
        "genres": {"electronic": 1.0},
        "moods": ("fiesta", "energetico"),
        "expand": "electronica edm techno house dance club",
    },
    {
        "name": "hiphop",
        "phrases": ("hip hop", "hiphop", "rap", "trap", "freestyle"),
        "genres": {"hiphop": 1.0},
        "moods": ("urbano", "energetico"),
        "expand": "hip hop rap trap urbano",
    },
    {
        "name": "indie",
        "phrases": ("indie", "alternativo", "alternativa", "indie rock"),
        "genres": {"indie": 1.0, "rock": 0.5, "pop": 0.4},
        "moods": ("melancolico", "relajado"),
        "expand": "indie alternativo indie rock",
    },
    {
        "name": "acustico",
        "phrases": ("acustico", "acustica", "unplugged", "guitarra acustica", "acoustic"),
        "genres": {"acoustic": 1.0, "balada": 0.8, "indie": 0.5},
        "moods": ("suave", "relajado"),
        "expand": "acustico acoustic guitarra suave unplugged",
    },
    {
        "name": "salsa",
        "phrases": ("salsa", "salsero", "salsera"),
        "genres": {"salsa": 1.0, "latin": 1.0},
        "moods": ("fiesta", "baile"),
        "expand": "salsa latina baile",
    },
    {
        "name": "cumbia",
        "phrases": ("cumbia", "cumbiero", "cumbiera"),
        "genres": {"cumbia": 1.0, "latin": 1.0},
        "moods": ("fiesta", "baile"),
        "expand": "cumbia latina baile",
    },
    {
        "name": "jazz",
        "phrases": ("jazz", "blues", "swing", "bossa nova"),
        "genres": {"jazz": 1.0},
        "moods": ("relajado", "elegante"),
        "expand": "jazz blues swing bossa nova",
    },
    {
        "name": "clasica",
        "phrases": ("clasica", "clasico", "orquesta", "sinfonica", "sinfonico", "piano"),
        "genres": {"clasica": 1.0, "acoustic": 0.4},
        "moods": ("relajado", "elegante"),
        "expand": "clasica orquesta sinfonica piano instrumental",
    },
    {
        "name": "estudiar",
        "phrases": ("estudiar", "estudio", "concentrar", "concentracion", "trabajar",
                    "focus", "study", "lofi", "instrumental"),
        "genres": {"acoustic": 0.8, "indie": 0.8, "clasica": 0.8, "electronic": 0.4,
                   "balada": 0.4},
        "moods": ("relajado", "instrumental"),
        "expand": "musica para estudiar concentracion relajante instrumental lofi",
    },
    {
        "name": "dormir",
        "phrases": ("dormir", "sleep", "descansar", "relajacion", "meditar"),
        "genres": {"acoustic": 1.0, "balada": 0.6, "clasica": 0.6, "indie": 0.4},
        "moods": ("relajado", "suave"),
        "expand": "dormir descansar relajante suave instrumental",
    },
    {
        "name": "ejercicio",
        "phrases": ("ejercicio", "gym", "correr", "entrenar", "entrenamiento", "workout",
                    "energia", "power"),
        "genres": {"electronic": 1.0, "rock": 1.0, "hiphop": 0.8, "pop": 0.4},
        "moods": ("energetico",),
        "expand": "ejercicio gym energia workout power",
    },
    {
        "name": "verano",
        "phrases": ("verano", "summer", "playa", "beach"),
        "genres": {"pop": 1.0, "reggaeton": 0.8, "electronic": 0.6, "latin": 0.6},
        "moods": ("alegre", "fiesta"),
        "expand": "verano summer playa alegre",
    },
    {
        "name": "navidad",
        "phrases": ("navidad", "christmas", "navidena", "navideno"),
        "genres": {"pop": 1.0, "balada": 0.8},
        "moods": ("navidad",),
        "expand": "navidad christmas villancicos",
    },
]


def _norm(s: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", normalize(s)))


def detect_intent(query: str) -> Intent:
    q = _norm(query)
    if not q:
        return Intent(name="")
    padded = f" {q} "
    genres, moods, matched, expand = {}, set(), [], []
    for rule in RULES:
        hit = next((p for p in rule["phrases"] if f" {p} " in padded), None)
        if not hit:
            continue
        matched.append(hit)
        for g, w in rule["genres"].items():
            genres[g] = max(genres.get(g, 0.0), w)
        moods.update(rule["moods"])
        expand.append(rule["expand"])
        # "musica ligera" no debe perder el matiz de "ligera" si también aparece "musica"
    if not genres and not moods:
        return Intent(name="")
    return Intent(
        name="+".join(r["name"] for r in RULES if any(p in matched for p in r["phrases"])),
        genres=genres,
        moods=tuple(sorted(moods)),
        expand=" ".join(dict.fromkeys(expand)),
        matched=tuple(matched),
    )


def allowed_genres(intent: Intent, threshold: float = 0.5):
    return {g for g, w in intent.genres.items() if w >= threshold}


def genre_prior(genre: str, intent: Intent) -> float:
    return float(intent.genres.get(genre, 0.0)) if intent.active else 0.0


def mood_prior(mood: str, intent: Intent) -> float:
    """`mood` es el campo opcional del CSV (p. ej. 'romantico,ligero')."""
    if not intent.active or not mood:
        return 0.0
    tags = {m.strip() for m in re.split(r"[,;|]", str(mood).lower()) if m.strip()}
    return 1.0 if tags & set(intent.moods) else 0.0


def expand_query(query: str, intent: Intent) -> str:
    if not intent.active or not intent.expand:
        return query
    return f"{query} {intent.expand}"
