"""Canonical JSON + packet checksum/signature.

Byte-for-byte compatible with packages/shared/src/protocol/canonical.ts. Both
implementations are verified against packages/shared/test-vectors/packets.json.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import math
from decimal import Decimal
from typing import Any

CHECKSUM_FIELDS = (
    "protocol",
    "id",
    "type",
    "sourceDeviceId",
    "sourceUserId",
    "createdAt",
    "updatedAt",
    "expiresAt",
    "latitude",
    "longitude",
    "priority",
    "version",
    "payload",
)


def js_number(value: float | int) -> str:
    """Format a number exactly like ECMAScript Number#toString (what JSON.stringify emits)."""
    if isinstance(value, int):
        return str(value)
    if not math.isfinite(value):
        raise ValueError("canonical JSON does not allow non-finite numbers")
    if value == 0:
        return "0"
    if value.is_integer() and abs(value) < 1e21:
        return str(int(value))
    sign, digit_tuple, exponent = Decimal(repr(value)).as_tuple()
    assert isinstance(exponent, int)
    digits = "".join(map(str, digit_tuple)).lstrip("0")
    while len(digits) > 1 and digits.endswith("0"):
        digits = digits[:-1]
        exponent += 1
    k = len(digits)
    n = exponent + k  # value = 0.d1..dk * 10^n
    prefix = "-" if sign else ""
    if k <= n <= 21:
        return prefix + digits + "0" * (n - k)
    if 0 < n <= 21:
        return prefix + digits[:n] + "." + digits[n:]
    if -6 < n <= 0:
        return prefix + "0." + "0" * (-n) + digits
    e = n - 1
    mantissa = digits[0] + ("." + digits[1:] if k > 1 else "")
    return f"{prefix}{mantissa}e{'+' if e >= 0 else '-'}{abs(e)}"


def canonical_json(value: Any) -> str:
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, (int, float)):
        return js_number(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, (list, tuple)):
        return "[" + ",".join(canonical_json(v) for v in value) + "]"
    if isinstance(value, dict):
        return (
            "{"
            + ",".join(f"{json.dumps(k, ensure_ascii=False)}:{canonical_json(value[k])}" for k in sorted(value))
            + "}"
        )
    raise TypeError(f"canonical_json: unsupported type {type(value).__name__}")


def checksum_body(packet: dict[str, Any]) -> dict[str, Any]:
    # Absent keys are skipped, mirroring JS dropping `undefined` members.
    return {k: packet[k] for k in CHECKSUM_FIELDS if k in packet}


def compute_checksum(packet: dict[str, Any]) -> str:
    return hashlib.sha256(canonical_json(checksum_body(packet)).encode("utf-8")).hexdigest()


def sign_checksum(device_key: str, checksum: str) -> str:
    return hmac.new(device_key.encode("utf-8"), checksum.encode("utf-8"), hashlib.sha256).hexdigest()


def verify_signature(device_key: str, checksum: str, signature: str | None) -> bool:
    if not signature:
        return False
    return hmac.compare_digest(sign_checksum(device_key, checksum), signature)
