"""Unit tests for Pandas analysis helpers and JSON safety."""

from app.utils.validators import json_safe


def test_json_safe_numpy_and_nested() -> None:
    import numpy as np

    payload = json_safe(
        {
            "count": np.int64(350),
            "rate": np.float64(12.5),
            "flags": [np.bool_(True)],
        }
    )
    assert payload["count"] == 350
    assert payload["rate"] == 12.5
    assert payload["flags"] == [True]


def test_source_counts_match_assessment_mix() -> None:
    from app.db.seed import SOURCE_COUNTS, STATUS_COUNTS

    assert sum(SOURCE_COUNTS.values()) == 350
    assert sum(STATUS_COUNTS.values()) == 350
    assert SOURCE_COUNTS["Google Ads"] == 150
    assert STATUS_COUNTS["New"] == 180
