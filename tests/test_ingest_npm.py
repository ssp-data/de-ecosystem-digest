from datetime import date

from de_ecosystem.ingest.npm import date_chunks
from de_ecosystem.stack import load_stack


def test_date_chunks_cover_range_without_gaps_or_overlap():
    chunks = date_chunks(date(2025, 1, 1), date(2026, 12, 1), days=365)
    assert chunks[0][0] == date(2025, 1, 1) and chunks[-1][1] == date(2026, 12, 1)
    assert all((b - a).days < 365 for a, b in chunks)              # under the API's 18-month cap
    assert all((n[0] - p[1]).days == 1 for p, n in zip(chunks, chunks[1:]))


def test_npm_only_tools_are_not_pypi_packages(tmp_path):
    f = tmp_path / "stack.yaml"
    f.write_text(
        "sources:\n  npm:\n    start: 2024-06-01\n"
        "momentum:\n  tools:\n    bi:\n      apache-superset:\n"
        "      evidence: {npm: '@evidence-dev/evidence', pypi: false}\n"
    )
    s = load_stack(str(f))
    assert s.tools == ["apache-superset"]                        # what pypistats is asked for
    assert s.all_tools == ["apache-superset", "evidence"]
    assert s.npm_packages == {"evidence": "@evidence-dev/evidence"}
    assert s.category("evidence") == "bi"
    assert s.npm_start == date(2024, 6, 1)
