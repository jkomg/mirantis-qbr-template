"""
review.py — optional AI color commentary on a QBR payload.

Backend-agnostic by design. There is deliberately no direct-to-provider path
in this module: the previous `_call_openai` / `_call_anthropic` functions posted
account data to api.openai.com / api.anthropic.com using personal API keys,
which contradicts the SC-5980 privacy assessment ("no AI use", "no third party
vendors") and §5.1 of the Mirantis AI Use Policy (corporate accounts only).
They were removed rather than commented out — a dormant path is still the
liability.

Two rules govern anything that re-enables this module:

  1. Backends register into `_BACKENDS`. Until one does, `review_available()`
     is False and `generate_review()` raises. It fails closed.
  2. A backend receives the output of `projection.project()`, never a raw
     payload. The projection layer is the de-identification control; bypassing
     it is what the control exists to prevent.

`_compact_context()` was also removed. It assembled named stakeholders, the
renewal sponsor, and unbounded Salesforce free text into the outbound body.
`projection.project()` supersedes it.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, Callable, Dict

# Populated by a backend module (Phase 4: Ollama over the loopback interface;
# later, the LiteLLM gateway). Signature: (projected: dict) -> (parsed, label).
# Keep this empty in committed code unless the backend is policy-cleared.
_BACKENDS: Dict[str, Callable[[Dict[str, Any]], "tuple[Dict[str, Any], str]"]] = {}


def backend_name() -> str:
    return (os.environ.get("QBR_LLM_BACKEND") or "").strip().lower()


def review_available() -> bool:
    """True only when a registered, policy-cleared backend is selected."""
    return backend_name() in _BACKENDS


SYSTEM_PROMPT = """You are a Mirantis Technical Account Manager coach.
Given de-identified QBR account data, write concise color commentary for an internal prep review.
Be specific to the values provided. Do not invent ARR, NPS, wins, or customer quotes that are not in the data.
Every figure you mention must appear in the input. Do not compute new figures, and do not
convert a band (for example "$1M-2.5M") into a point estimate.
The account is identified only by a pseudonym such as ACCT_7F3A. Refer to it by that pseudonym.
If a field is 0, empty, or missing, say so and treat it as a gap for the TAM — do not fabricate.
Tone: direct, executive-ready, Mirantis-aware (MKE, MOSK, k0rdent, Lens, OpsCare).
Return ONLY valid JSON matching this schema:
{
  "statusLabel": "Healthy | Watch | At risk | Expanding | Thin data",
  "commentary": "2-4 sentences of status color commentary",
  "strengths": ["short bullet", "..."],
  "watchItems": ["short bullet", "..."],
  "suggestedAsks": ["short ask for the next QBR", "..."],
  "suggestedTakeaways": [
    {"kind": "momentum|watch|decide", "label": "01 · FOOTPRINT", "headline": "...", "body": "..."}
  ],
  "confidence": "high|medium|low"
}
Provide 2-4 strengths, 2-4 watch items, 2-3 suggested asks, and 3 suggestedTakeaways when data allows.
"""


def generate_review(projected: Dict[str, Any]) -> Dict[str, Any]:
    """Run the selected backend against an already-projected payload.

    Takes projection output, not a raw QBR payload. Callers must run
    `projection.project()` first; this function will not accept a body that
    lacks the projection stamp.
    """
    name = backend_name()
    if name not in _BACKENDS:
        raise RuntimeError(
            "AI review has no policy-cleared backend configured. Direct-to-provider "
            "calls were removed under SC-5980; set QBR_LLM_BACKEND to a registered "
            "backend once Vendor Onboarding clears one."
        )
    if not isinstance(projected, dict) or "_projection" not in projected:
        raise RuntimeError(
            "refusing to call a model with an unprojected payload — "
            "pass the output of projection.project()"
        )

    parsed, provider = _BACKENDS[name](projected)

    def strlist(key: str, limit: int) -> list:
        value = parsed.get(key)
        return [str(x) for x in value][:limit] if isinstance(value, list) else []

    takeaways = parsed.get("suggestedTakeaways")
    return {
        "statusLabel": parsed.get("statusLabel") or "Watch",
        "commentary": parsed.get("commentary") or "",
        "strengths": strlist("strengths", 6),
        "watchItems": strlist("watchItems", 6),
        "suggestedAsks": strlist("suggestedAsks", 5),
        "suggestedTakeaways": takeaways[:4] if isinstance(takeaways, list) else [],
        "confidence": parsed.get("confidence") or "medium",
        "provider": provider,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
    }
