from benchmark.evaluate import evaluate


def test_benchmark_fixtures_are_all_classified_correctly():
    rows = evaluate()
    assert len(rows) >= 8
    wrong = [(r["file"], r["expected"], r["got"]) for r in rows if not r["ok"]]
    assert wrong == []
