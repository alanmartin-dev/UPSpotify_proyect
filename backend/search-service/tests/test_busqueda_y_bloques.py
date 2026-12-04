"""Pruebas de regresión para los 3 bloques, casos de consola y lógica de Fase 4."""

from app.nlp.preprocess import TextPreprocessor
from app.retrieval.engine import SearchEngine, SongMeta
from app.retrieval.inverted_index import HashInvertedIndex, polynomial_hash
from app.retrieval.kmeans import LyricsClusterModel
from app.retrieval.snippet import extract_snippet
from app.retrieval.tfidf import TfidfIndex


def _sample_engine() -> SearchEngine:
    pp = TextPreprocessor()
    songs = [
        SongMeta(
            id=1, title="99 Problems", artist="JAY-Z", album="The Black Album",
            genre="hiphop", language="en", cover_url=None, preview_url=None, external_url=None,
            lyrics="If you're having girl problems I feel bad for you son\nI got ninety-nine problems\nBut a bitch ain't one",
        ),
        SongMeta(
            id=2, title="De Música Ligera", artist="Soda Stereo", album="Canción Animal",
            genre="rock", language="es", cover_url=None, preview_url=None, external_url=None,
            lyrics="De música ligera\nNada nos libra\nNada más queda",
        ),
        SongMeta(
            id=3, title="Come Inside", artist="The Chemical Brothers", album="Dig Your Own Hole",
            genre="electronic", language="en", cover_url=None, preview_url=None, external_url=None,
            lyrics="Would you like to come in now?\nWould you like to come inside?\nCome inside",
        ),
        SongMeta(
            id=4, title="Fountains", artist="The Chemical Brothers", album="No Geography",
            genre="electronic", language="en", cover_url=None, preview_url=None, external_url=None,
            lyrics="Fountains flowing in the night\nDancing under neon light\nCome inside the rhythm",
        ),
        SongMeta(
            id=5, title="La Voz", artist="Canserbero", album="Muerte",
            genre="hiphop", language="es", cover_url=None, preview_url=None, external_url=None,
            lyrics="Nada queda en la ciudad\nLa voz resuena en la noche\nSin nada que perder",
        ),
        SongMeta(
            id=6, title="Coral", artist="Soda Stereo", album="Dynamo",
            genre="rock", language="es", cover_url=None, preview_url=None, external_url=None,
            lyrics="Nada nos separa hoy\nLigera brisa sobre el mar\nQueda solo el tiempo",
        ),
        SongMeta(
            id=7, title="Alone", artist="Alan Walker", album="Different World",
            genre="electronic", language="en", cover_url=None, preview_url=None, external_url=None,
            lyrics="Lost in your mind\nI wanna know\nAm I losing my mind?",
        ),
    ]

    song_ids = [s.id for s in songs]
    search_docs = [
        pp.add_bigrams(pp.song_document(s.title, s.artist, s.lyrics, s.language))
        for s in songs
    ]
    rec_docs = [
        pp.lyrics_recommendation_doc(s.title, s.lyrics, s.language)
        for s in songs
    ]

    search_idx = TfidfIndex.fit(search_docs, song_ids)
    rec_idx = TfidfIndex.fit(rec_docs, song_ids)
    clusters = LyricsClusterModel.fit(rec_idx.matrix, song_ids, n_clusters=2, seed=42)
    catalog = {s.id: s for s in songs}
    return SearchEngine(search_idx, rec_idx, clusters, catalog, preprocessor=pp)


def test_caso_123_sin_resultados_falsos():
    engine = _sample_engine()
    res = engine.search("123")
    assert res["results"] == []


def test_caso_99_solo_coincidencias_reales():
    engine = _sample_engine()
    res = engine.search("99")
    assert len(res["results"]) == 1
    assert res["results"][0]["title"] == "99 Problems"
    assert res["results"][0]["score"] > 0.0


def test_caso_musica_ligera_y_recomendaciones_excluidas():
    engine = _sample_engine()
    res = engine.search("musica ligera", top_k=10)
    assert len(res["results"]) > 0
    top_ids = {item["id"] for item in res["results"]}
    assert res["results"][0]["title"] == "De Música Ligera"

    for item in res["results"]:
        rec_ids = {r["id"] for r in item["recommendations"]}
        assert rec_ids.isdisjoint(top_ids)
        assert len(item["recommendations"]) <= 3


def test_caso_chemical_brothers_limita_misma_banda():
    engine = _sample_engine()
    res = engine.search("Chemical brothers")
    assert len(res["results"]) >= 1
    first = res["results"][0]
    same_artist_recs = [r for r in first["recommendations"] if r["artist"] == first["artist"]]
    assert len(same_artist_recs) <= 1


def test_hash_polinomial_y_jaccard():
    assert polynomial_hash("amor") == polynomial_hash("amor")
    idx = HashInvertedIndex(num_buckets=101)
    idx.add_document(10, ["amor", "corazon", "noche"])
    idx.add_document(20, ["amor", "noche", "fuego"])
    idx.add_document(30, ["guitarra", "rock"])

    postings = idx.get_postings("amor")
    assert [p.song_id for p in postings] == [10, 20]
    assert postings[0].positions == [0]

    jac = idx.jaccard_search(["amor", "noche"])
    assert jac[0][0] in (10, 20)
    assert abs(jac[0][1] - 2 / 3) < 1e-6


def test_snippet_y_idioma_desconocido():
    pp = TextPreprocessor()
    # Idioma no previsto ('pt') no debe lanzar KeyError
    stems_pt = pp.document("coração da noite", "pt")
    assert len(stems_pt) > 0

    snippet = extract_snippet(
        "[Verse 1]\nPrimera línea\nI got ninety-nine problems\nBut a bitch ain't one\nÚltima línea",
        pp.query_with_bigrams("99"),
        pp,
        language="en",
        window_lines=2,
    )
    assert "ninety-nine problems" in snippet