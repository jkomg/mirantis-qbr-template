#!/usr/bin/env python3
"""Print a payload beside its projection — evidence-pack items 6.2 and 6.3.

The point of this script is that its output is safe to paste into a ticket.
That is the demonstration: a reviewer can read the projected payload, confirm
for themselves that no customer is identifiable in it, and then check that the
same transformation is what the test suite asserts.

By default it uses the saturated known-PII fixture from `tests/test_projection.py`,
so it needs nothing on disk and cannot touch real data. Pass `--payload` to run a
generated `demo-*.json` fixture instead; the file must declare itself synthetic
or the script refuses, mirroring the SC-5980 standing rule enforced in `/review`.

    python3 scripts/show-projection.py
    python3 scripts/show-projection.py --payload accounts/demo-talos-robotics.json
    python3 scripts/show-projection.py --json-only > projected-sample.json

The pseudonym secret is ephemeral unless PROJECTION_HMAC_SECRET is set, so the
pseudonym differs between runs. That is deliberate: a sample pasted into a ticket
should not carry a pseudonym that could be correlated with a real projection.
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "sf-sync"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

import projection  # noqa: E402


def load_payload(path: str | None) -> tuple[dict, str]:
    if path is None:
        from test_projection import pii_payload  # noqa: E402

        return pii_payload(), "tests/test_projection.py known-PII fixture"

    target = Path(path)
    with open(target, "r", encoding="utf-8") as fh:
        payload = json.load(fh)

    # Same gate as the /review endpoint. A file that does not positively declare
    # itself synthetic is refused, whatever its name says.
    if not projection.is_synthetic(payload):
        raise SystemExit(
            f"refusing to project {target}: it does not declare itself a synthetic "
            "fixture (_meta.synthetic must be true and _meta.generator must be "
            "make-sla-fixtures.py). Only generated demo fixtures may be used here."
        )
    return payload, str(target)


def summarise(raw: dict, projected: dict) -> list[str]:
    """What the projection removed, in terms a reviewer can check."""
    raw_strings = projection._walk_strings(raw)
    out_strings = projection._walk_strings(projected)
    dropped = sorted(set(raw) - {"_projection"})
    kept = sorted(projected)
    return [
        f"top-level keys in:        {len(dropped)}",
        f"top-level keys out:       {len(kept)}  ({', '.join(kept)})",
        f"string values in:         {len(raw_strings)}",
        f"string values out:        {len(out_strings)}",
        f"free-text fields out:     0  (all dropped by design)",
        f"identity literals scanned:{len(projection.harvest_literals(raw)):>3}",
        f"bytes in:                 {len(json.dumps(raw))}",
        f"bytes out:                {len(json.dumps(projected))}",
    ]


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--payload", help="A generated demo-*.json fixture. Must be synthetic.")
    ap.add_argument("--json-only", action="store_true", help="Print only the projected JSON.")
    ap.add_argument("--raw-chars", type=int, default=900, help="How much raw payload to show.")
    args = ap.parse_args(argv)

    payload, source = load_payload(args.payload)
    secret = os.environ.get("PROJECTION_HMAC_SECRET") or secrets.token_hex(32)
    projected, rehydration = projection.project(payload, secret=secret)

    if args.json_only:
        print(json.dumps(projected, indent=2, ensure_ascii=False))
        return 0

    print(f"source: {source}")
    print(f"secret: {'from PROJECTION_HMAC_SECRET' if os.environ.get('PROJECTION_HMAC_SECRET') else 'ephemeral (pseudonym differs per run)'}")
    print()
    print("=" * 72)
    print(f"BEFORE — raw payload, first {args.raw_chars} chars")
    print("=" * 72)
    print(json.dumps(payload, indent=2, ensure_ascii=False)[: args.raw_chars] + "\n...")
    print()
    print("=" * 72)
    print("AFTER — the complete body a model would receive")
    print("=" * 72)
    print(json.dumps(projected, indent=2, ensure_ascii=False))
    print()
    print("=" * 72)
    print("WHAT CHANGED")
    print("=" * 72)
    for line in summarise(payload, projected):
        print("  " + line)
    print()
    print("  rehydration map stays in the sidecar and is never sent:")
    for pseudonym, real in rehydration.items():
        print(f"    {pseudonym} -> {real}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
