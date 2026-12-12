"""Packet protocol: Python and TypeScript must compute identical checksums/signatures."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.core.canonical import (
    canonical_json,
    checksum_body,
    compute_checksum,
    js_number,
    sign_checksum,
    verify_signature,
)

VECTORS = Path(__file__).resolve().parents[3] / "packages" / "shared" / "test-vectors" / "packets.json"


def test_golden_vectors_match_typescript() -> None:
    data = json.loads(VECTORS.read_text(encoding="utf-8"))
    assert data["packets"], "no vectors"
    for v in data["packets"]:
        assert canonical_json(checksum_body(v["packet"])) == v["canonical"]
        assert compute_checksum(v["packet"]) == v["checksum"]
        assert sign_checksum(v["deviceKey"], v["checksum"]) == v["signature"]
        assert verify_signature(v["deviceKey"], v["checksum"], v["signature"])
        assert not verify_signature("wrong-key", v["checksum"], v["signature"])


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (0, "0"),
        (4.0, "4"),
        (30.699, "30.699"),
        (-12.25, "-12.25"),
        (0.5, "0.5"),
        (1e-7, "1e-7"),
        (1e-6, "0.000001"),
        (1e21, "1e+21"),
        (123456789012, "123456789012"),
        (76.8148, "76.8148"),
    ],
)
def test_js_number_format(value: float, expected: str) -> None:
    assert js_number(value) == expected


def test_canonical_json_rules() -> None:
    assert canonical_json({"b": 1, "a": {"d": [1, "x", None], "c": True}}) == '{"a":{"c":true,"d":[1,"x",null]},"b":1}'
    assert canonical_json({"t": "पानी"}) == '{"t":"पानी"}'
    with pytest.raises(ValueError):
        canonical_json({"x": float("nan")})
