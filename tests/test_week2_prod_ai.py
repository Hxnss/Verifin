"""Week 2 tests: Golden dataset schema integrity & future cache/MCP/eval tests."""

import json
from pathlib import Path


def test_golden_dataset_is_valid_json_and_covers_all_routes():
    path = Path(__file__).parent.parent / "evals" / "golden_dataset.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert len(data) >= 10

    routes = {item["expected_route"] for item in data}
    assert {"sql", "rag", "hybrid", "abstain"}.issubset(routes)

    for item in data:
        assert "id" in item
        assert "question" in item
        assert "expect_abstain" in item
