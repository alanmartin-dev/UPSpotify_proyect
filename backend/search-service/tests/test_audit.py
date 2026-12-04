from app.ingest.audit import audit_rows

GOOD = {"external_id": "1", "title": "Numb", "artist": "LINKIN PARK", "seed_artist": "Linkin Park",
        "source_genre": "Hard Rock", "genre": "rock", "lyrics": "word " * 60, "language": "en",
        "preview_url": "p", "cover_url": "c", "duration_ms": "1", "year": "2003"}


def test_audit_passes_a_clean_dataset():
    rows = [GOOD, {**GOOD, "external_id": "2", "title": "Faint"}]
    assert all(audit_rows(rows).values())


def test_audit_allows_missing_year_but_not_missing_duration():
    result = audit_rows([{**GOOD, "year": ""}])
    assert all(result.values())
    result = audit_rows([{**GOOD, "duration_ms": ""}])
    assert result["todas con duración (durationMs es obligatorio en types.ts)"] is False


def test_audit_flags_each_problem_found_in_the_real_dataset():
    rows = [
        GOOD,
        {**GOOD, "external_id": "2", "title": "Numb (feat. Someone)", "artist": "Linkin Park & Someone"},
        {**GOOD, "external_id": "3", "title": "Faint", "preview_url": ""},
        {**GOOD, "external_id": "4", "title": "Crawling (Live)"},
        {**GOOD, "external_id": "5", "title": "Papercut", "language": "cy"},
    ]
    result = audit_rows(rows)
    assert result["sin duplicados (artista semilla, título)"] is False
    cross = audit_rows([GOOD, {**GOOD, "external_id": "9", "seed_artist": "Otro Linkin Park"}])
    assert cross["sin la misma canción en dos artistas semilla (título + letra)"] is False
    assert result["todas con previewUrl"] is False
    assert result["sin variantes (live/remix/...)"] is False
    assert result["idioma solo en/es"] is False
    assert result["ids únicos"] is True
