import numpy as np
import pytest

from app.domain.models import Query, SongRecord
from app.infra.repositories import InMemorySongRepository
from app.nlp.preprocess import TextPreprocessor, char_ngrams
from app.retrieval.embeddings import EmbeddingIndex
from app.retrieval.hybrid import HybridRetriever, load_exact_texts, save_exact_texts
from app.retrieval.recommender import TfidfRecommender
from app.retrieval.snippet import SnippetExtractor
from app.retrieval.tfidf import TfidfIndex
from app.services.search_service import SearchService, detect_genre_intent

pp = TextPreprocessor()


def _query(text: str) -> Query:
    return Query(text=text, terms=pp.query(text), full_terms=pp.query_all(text))


def test_char_ngrams_handles_accents_and_typos():
    assert "jay" in char_ngrams("JAŸ-Z")
    a = set(char_ngrams("The Chemical Brothers"))
    b = set(char_ngrams("quimical broters"))
    assert len(a & b) >= 5  # comparte suficientes subcadenas pese a errores de tipeo


def test_scores_by_language_does_not_dilute_spanish_norm_with_english_terms():
    # Canción en español con 'es:corazon' y canción en inglés con 'en:heart'
    idx = TfidfIndex.fit([["es:corazon", "es:rot"], ["en:heart", "en:broken"]], [1, 2])
    terms = ["es:corazon", "en:corazon"]
    # Separando por idioma, la consulta en español no se diluye por términos ingleses
    s_sep = idx.scores_by_language(terms)
    s_mix = idx.scores(terms)
    assert s_sep[0] >= s_mix[0]
    assert s_sep[0] == pytest.approx(idx.scores(["es:corazon"])[0])


def test_hybrid_retriever_combines_word_char_and_exact_phrase():
    songs = [
        (1, "De Música Ligera", "Soda Stereo", "De música ligera nada nos libra", "es"),
        (2, "Music:Response", "The Chemical Brothers", "Music response all night", "en"),
        (3, "Vida De Perros", "Los Bunkers", "Todos ligeros de mentes", "es"),
    ]
    ids = [s[0] for s in songs]
    doc_idx = TfidfIndex.fit([pp.song_document(t, a, l, lang) for _, t, a, l, lang in songs], ids)
    char_idx = TfidfIndex.fit([char_ngrams(f"{t} {a}") for _, t, a, _, _ in songs], ids)
    exact = [f"{t} {a} {l}" for _, t, a, l, _ in songs]

    retriever = HybridRetriever(doc_idx, char_idx, exact_texts=exact)
    scores = retriever.scores(_query("musica ligera"))

    assert scores.argmax() == 0  # De Música Ligera #1 indiscutible
    assert scores[0] > scores[1] + 0.2
    assert all(0.0 <= s <= 1.0 for s in scores)


def test_hybrid_retriever_rescues_typos_in_artist_name_via_char_ngrams():
    songs = [
        (1, "Come Inside", "The Chemical Brothers", "Would you like to come inside", "en"),
        (2, "99 Problems", "JAŸ-Z", "I got ninety nine problems", "en"),
    ]
    ids = [s[0] for s in songs]
    doc_idx = TfidfIndex.fit([pp.song_document(t, a, l, lang) for _, t, a, l, lang in songs], ids)
    char_idx = TfidfIndex.fit([char_ngrams(f"{t} {a}") for _, t, a, _, _ in songs], ids)
    retriever = HybridRetriever(doc_idx, char_idx, exact_texts=[f"{t} {a} {l}" for _, t, a, l, _ in songs])

    # Con typo, TF-IDF de palabras daría 0, pero char 3-5 gramas rescata a The Chemical Brothers
    scores = retriever.scores(_query("quimical broters"))
    assert scores[0] > scores[1] and scores[0] > 0


def test_exact_texts_round_trip(tmp_path):
    save_exact_texts(tmp_path, [10, 20], ["musica ligera", "come inside"], corpus_sha256="abc")
    ids, texts = load_exact_texts(tmp_path)
    assert ids == [10, 20] and texts == ["musica ligera", "come inside"]


def test_detect_genre_intent_and_auto_filter():
    valid = {"rock", "hiphop", "electronic"}
    assert detect_genre_intent("rock triste", valid) == "rock"
    assert detect_genre_intent("hip hop clasico", valid) == "hiphop"
    assert detect_genre_intent("musica electronica", valid) == "electronic"
    assert detect_genre_intent("rock y hiphop", valid) is None  # ambiguo: no filtra
    assert detect_genre_intent("musica ligera", valid) is None

    songs = [
        SongRecord(id=1, title="R1", artist="A1", album=None, genre="rock", year=None,
                   duration_ms=None, cover_url=None, preview_url=None, external_url=None,
                   lyrics="rock and roll", language="en"),
        SongRecord(id=2, title="E1", artist="A2", album=None, genre="electronic", year=None,
                   duration_ms=None, cover_url=None, preview_url=None, external_url=None,
                   lyrics="they rock me", language="en"),
    ]

    class Fixed:
        song_ids = [1, 2]

        def scores(self, query):
            return np.array([0.4, 0.9])

    svc = SearchService(Fixed(), pp, InMemorySongRepository(songs), SnippetExtractor(pp), model_name="fake")
    # Sin genre explícito, 'rock' filtra a rock automáticamente
    assert [r.song.id for r in svc.search("rock").results] == [1]
    # Con genre='all', el usuario desactiva el filtro explícitamente
    assert [r.song.id for r in svc.search("rock", genre="all").results] == [2, 1]


def test_recommender_limits_repetitions_of_same_artist():
    docs = [
        ["en:bang", "en:beat"],  # 1: Chemical Brothers
        ["en:bang", "en:beat"],  # 2: Chemical Brothers
        ["en:bang", "en:beat"],  # 3: Chemical Brothers
        ["en:bang", "en:beat"],  # 4: Daft Punk
        ["en:bang"],             # 5: Disclosure
    ]
    ids = [1, 2, 3, 4, 5]
    artists = {1: "The Chemical Brothers", 2: "The Chemical Brothers", 3: "The Chemical Brothers",
               4: "Daft Punk", 5: "Disclosure"}
    genres = {i: "electronic" for i in ids}
    rec = TfidfRecommender(TfidfIndex.fit(docs, ids), genres=genres, artists=artists, max_per_artist=1)
    picks = [i for i, _ in rec.recommend([1], k=3)[1]]
    assert len(picks) == 3
    picked_artists = [artists[i] for i in picks]
    assert len(set(picked_artists)) == 3  # 3 artistas distintos


class FakeEncoder:
    def __init__(self, table: dict[str, list[float]]):
        self.table = table

    def encode(self, texts: list[str]) -> np.ndarray:
        return np.asarray([self.table.get(t, [0.0, 0.0, 1.0]) for t in texts], dtype=np.float32)


def test_embedding_index_filters_low_similarity_noise_and_ranks_mood_queries():
    # Canción 1 = mood triste [1, 0, 0], canción 2 = fiesta [0, 1, 0]
    matrix = np.asarray([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]], dtype=np.float32)
    enc = FakeEncoder({"musica triste": [0.95, 0.1, 0.0], "123": [0.1, 0.1, 0.98]})
    emb = EmbeddingIndex(matrix, [1, 2], encoder=enc, min_similarity=0.25)

    # '123' queda por debajo del umbral anti-ruido -> todo 0 (no_match)
    assert emb.scores("123").tolist() == [0.0, 0.0]
    # 'musica triste' recupera la canción 1 aunque no comparta palabras
    s = emb.scores("musica triste")
    assert s[0] > 0.9 and s[1] == 0.0


def test_hybrid_retriever_4_branches_finds_semantic_match_without_shared_words():
    songs = [
        (1, "Lágrimas", "Banda Triste", "lloro en silencio cuando te vas", "es"),
        (2, "Party Night", "DJ Feliz", "dance jump celebrate tonight", "en"),
    ]
    ids = [1, 2]
    doc_idx = TfidfIndex.fit([pp.song_document(t, a, l, lang) for _, t, a, l, lang in songs], ids)
    char_idx = TfidfIndex.fit([char_ngrams(f"{t} {a}") for _, t, a, _, _ in songs], ids)
    emb = EmbeddingIndex(
        np.asarray([[1.0, 0.0], [0.0, 1.0]], dtype=np.float32),
        ids,
        encoder=FakeEncoder({"cancion melancolica": [1.0, 0.0]}),
        min_similarity=0.25,
    )
    retriever = HybridRetriever(doc_idx, char_idx, exact_texts=[f"{t} {a} {l}" for _, t, a, l, _ in songs], semantic=emb)
    scores = retriever.scores(_query("cancion melancolica"))
    assert scores[0] == pytest.approx(0.30, abs=1e-4)  # entra por la 4.ª rama semántica (w=0.30)
    assert scores[1] == 0.0


def test_recommender_blends_semantic_and_lexical_similarity():
    docs = [["es:sol"], ["es:luna"], ["es:nube"]]
    ids = [1, 2, 3]
    # Léxicamente no comparten palabras, pero semánticamente 1 y 3 son casi idénticas
    sem_matrix = np.asarray([[1.0, 0.0], [0.0, 1.0], [0.95, 0.31]], dtype=np.float32)
    rec = TfidfRecommender(TfidfIndex.fit(docs, ids), semantic_matrix=sem_matrix, semantic_weight=0.5)
    picks = [i for i, _ in rec.recommend([1], k=2)[1]]
    assert picks[0] == 3
