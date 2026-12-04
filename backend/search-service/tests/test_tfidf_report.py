from app.retrieval.tfidf import TfidfIndex
from app.retrieval.tfidf_report import distinctive_terms, lowest_idf, write_report

DOCS = [["oh", "amor", "sol"], ["oh", "amor", "vida"], ["oh", "vida", "sol"], ["oh", "rot", "rot"]]


def test_lowest_idf_lists_the_terms_present_in_most_songs():
    idx = TfidfIndex.fit(DOCS, [1, 2, 3, 4])
    lowest = lowest_idf(idx, n=2)
    assert lowest[0] == ("oh", 4, 0.0)
    assert lowest[1][0] == "amor"


def test_distinctive_terms_are_the_ones_with_the_highest_tfidf_weight_in_some_song():
    idx = TfidfIndex.fit(DOCS, [1, 2, 3, 4])
    top = distinctive_terms(idx, n=1, min_df=1)
    # d3 = "oh rot rot": oh tiene idf 0, así que el vector unitario de d3 es solo 'rot' (peso 1)
    assert top == [("rot", 1, 1.0)]
    assert all(df >= 2 for _, df, _ in distinctive_terms(idx, n=5, min_df=2))


def test_write_report_creates_the_idf_charts(tmp_path):
    files = write_report(TfidfIndex.fit(DOCS, [1, 2, 3, 4]), tmp_path, min_df=1)
    assert {f.name for f in files} == {"tfidf-idf-distribucion.png", "tfidf-idf-extremos.png"}
    assert all(f.read_bytes()[:4] == b"\x89PNG" for f in files)
