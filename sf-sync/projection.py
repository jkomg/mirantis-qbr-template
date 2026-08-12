"""
projection.py — de-identifying projection of a QBR payload for model input.

Nothing reaches a model except the return value of `project()`. The module is
the compliance control for SC-5980: it converts a payload full of named
contacts, exact ARR, and unbounded Salesforce free text into a body that
carries only pseudonyms, bands, counts, and enums.

Three independent mechanisms, in order:

  1. **Schema audit, fails closed.** `PAYLOAD_SCHEMA` enumerates every field
     this module knows about. A field that is not in the schema raises
     `ProjectionError` rather than passing through, so a new Salesforce column
     cannot silently reach a model. Subtrees marked `DROP` are never descended
     and never emitted — their internals are irrelevant because nothing inside
     them is sent.
  2. **Explicit construction.** The outbound body is built key by key in
     `project()`. It is an allowlist by construction, not a filtered copy of
     the input, so a bug in the audit cannot leak a field the builder never
     reads.
  3. **Pre-flight scan.** The finished body is scanned for emails, phone
     patterns, IPs, URLs, Salesforce ids, long digit runs, and the literal
     identity strings harvested from the source payload. Any hit raises
     `ProjectionRefused` and the call does not happen.

Free text is dropped wholesale — Salesforce-authored (case subject, issue,
resolution) and TAM-authored (win and risk bodies, executive summary,
recommendations) alike. Omission is the only reliable control for an unbounded
field: a scanner cannot recognise a person's name it has never seen. What
survives from those structures is their enum facets and counts, which is enough
for the model to connect signals without reading prose.

Numbers: the model receives bands and rounded counts, never an exact ARR or a
node count. This preserves the deck-wide invariant that every figure on a slide
is computed deterministically upstream — the model has nothing precise enough to
put on a slide even if it tried.

KNOWN GAP: `PAYLOAD_SCHEMA` was enumerated against the synthetic fixtures in
`scripts/make-sla-fixtures.py`, which are the only permitted model input while
Vendor Onboarding is pending. A live `mirantis.py` payload carries fields the
fixtures do not build — `sourceReview.slaScoring` among them — and will raise
`ProjectionError` until they are reconciled against `map_source_review()`. That
is the control behaving correctly, not a defect. Reconcile in Phase 4.1.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
from datetime import date
from typing import Any, Dict, List, Optional, Tuple

PROJECTION_SCHEMA_VERSION = "qbr-projection-1"

# Length of the hex suffix in a pseudonym. Four hex digits is a 65,536-value
# space — ample for a TAM's book of accounts, and collisions are asserted
# against in the test suite rather than assumed away.
PSEUDONYM_HEX = 4


class ProjectionError(ValueError):
    """The payload does not match the known schema. Fail closed, do not send."""


class ProjectionRefused(RuntimeError):
    """The pre-flight scan found identifying content. Refuse the call."""


# --------------------------------------------------------------------------
# Schema
# --------------------------------------------------------------------------
SCALAR = "«scalar»"
DROP = "«drop»"


def LIST(item: Any) -> Tuple[str, Any]:
    return ("«list»", item)


_TICKET = {
    "caseNumber": SCALAR,
    "contact": SCALAR,
    "openedAs": SCALAR,
    "severity": SCALAR,
    "status": SCALAR,
    "created": SCALAR,
    "duration": SCALAR,
    "subject": SCALAR,
    "issue": SCALAR,
    "resolution": SCALAR,
    "owner": SCALAR,
    "slaBound": SCALAR,
    "slaBreach": SCALAR,
    "slaTargetMins": SCALAR,
    "slaActualMins": SCALAR,
    "slaMilestone": SCALAR,
}

PAYLOAD_SCHEMA: Dict[str, Any] = {
    # Carries accountId, warnings that interpolate account and object names, and
    # the generator stamp. Read directly by is_synthetic(); never descended.
    "_meta": DROP,
    "customer": {
        "name": SCALAR,          # pseudonymised
        "tier": SCALAR,          # commercial segment enum
        "industry": SCALAR,      # coarsened to a broad sector
        "stakeholders": DROP,    # named contacts and titles
    },
    "quarter": SCALAR,
    "preparedBy": DROP,
    "preparedByEmail": DROP,
    "presentationDate": SCALAR,  # reference date only; not emitted
    "nextQbr": DROP,
    "commercial": {
        "arr": {"current": SCALAR, "prior": SCALAR, "yoyPct": SCALAR},
        "contractValue": SCALAR,   # dropped: arr x term reveals exact ARR
        "pipelineUSD": SCALAR,
        "renewalDate": SCALAR,     # converted to relative days
        "renewalSponsor": DROP,
        "expansions": DROP,        # opportunity names
        "_recentClosed": DROP,
    },
    "usage": {
        "clusters": SCALAR,
        "clustersDelta": SCALAR,
        "nodes": SCALAR,
        "nodesDelta": SCALAR,
        "workloads": SCALAR,
        "workloadsDelta": SCALAR,
        "environments": SCALAR,
        "uptime": SCALAR,
        "_environmentDetail": DROP,   # environment hostnames
        "_nodeBreakdown": DROP,       # exact per-role node counts
    },
    "support": {
        "ticketsTotal": SCALAR,
        "p1Count": SCALAR,
        "p1Delta": SCALAR,
        "slaMetPct": SCALAR,
        "slaDeltaPp": SCALAR,
        "p1MttrHours": SCALAR,
        "p1MttrTargetHours": SCALAR,
        "csat": SCALAR,
        "ticketsBySeverity": {"p1": SCALAR, "p2": SCALAR, "p3": SCALAR, "p4": SCALAR},
        "timeSpent": DROP,      # label interpolates a cause code; rebuilt from themes
        "_openCases": SCALAR,
        "_closedCases": SCALAR,
        "_slaSampleSize": SCALAR,
        "_recentCases": DROP,   # case subjects
        "_entitlements": DROP,
    },
    "health": {
        "composite": SCALAR,
        "compositeDelta": SCALAR,
        "status": SCALAR,
        "adoption": SCALAR,
        "adoptionDelta": SCALAR,
        "support": SCALAR,
        "supportDelta": SCALAR,
        "sentiment": SCALAR,
        "sentimentDelta": SCALAR,
        "commercial": SCALAR,
        "commercialDelta": SCALAR,
        "history": DROP,
    },
    "nps": {"score": SCALAR, "industry": SCALAR, "delta": SCALAR},
    "products": LIST(SCALAR),     # Mirantis product names, not customer data
    "productMix": LIST(
        {
            "product": SCALAR,
            "entitlement": SCALAR,   # free text embedding node counts
            "inUse": SCALAR,
            "utilizationPct": SCALAR,
            "trend": SCALAR,         # free text
        }
    ),
    "sourceReview": {
        "period": SCALAR,
        "generated": SCALAR,
        "ticketCounts": {"total": SCALAR, "open": SCALAR, "closed": SCALAR},
        "executiveSummary": DROP,
        "overview": DROP,
        "ticketSummary": {"total": SCALAR, "p1": SCALAR, "p2": SCALAR, "p3": SCALAR, "p4": SCALAR},
        "recurringThemes": LIST(SCALAR),   # "Cause Code: <picklist> (n)"
        "notableIncidents": DROP,          # case subjects
        "healthTrajectory": DROP,
        "recommendations": DROP,
        "contacts": DROP,                  # named contacts
        "ticketDetail": LIST(_TICKET),
    },
    "incidents": LIST(
        {
            "id": SCALAR,
            "date": SCALAR,
            "severity": SCALAR,
            "summary": SCALAR,   # case subject
            "duration": SCALAR,
            "rcaStatus": SCALAR,
            "action": SCALAR,    # resolution text
        }
    ),
    "incidentsPattern": DROP,
    "wins": LIST({"kind": SCALAR, "headline": SCALAR, "body": SCALAR}),
    "risks": LIST({"level": SCALAR, "title": SCALAR, "body": SCALAR, "action": SCALAR}),
    "mirantisRoadmap": DROP,
    "customerRoadmap": DROP,
    "training": DROP,
    "execSummaryTakeaways": DROP,
    "asks": DROP,
    "nextActions": DROP,
    "previousActions": DROP,
    "sections": DROP,
}


def spec_digest() -> str:
    """Stable digest of the schema, stamped onto every projection.

    Any change to what this module considers known — a field added, a DROP
    flipped to SCALAR — changes the digest, so a reviewer can tell whether two
    projected payloads were produced under the same rules.
    """
    raw = hashlib.sha256(
        json.dumps(PAYLOAD_SCHEMA, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()[:12]
    # Grouped so the digest can never contain a 7-digit run. The pre-flight scan
    # deliberately covers the whole outbound body including this stamp, and an
    # ungrouped hex digest would trip its own long-digit-run rule about one time
    # in six — a landmine that would fire on an unrelated schema edit.
    return "-".join(raw[i : i + 4] for i in range(0, 12, 4))


def _audit(node: Any, spec: Any, path: str, errors: List[str]) -> None:
    if spec == DROP:
        return
    if spec == SCALAR:
        if isinstance(node, (dict, list)) and node:
            errors.append(f"{path}: expected a scalar, got a non-empty {type(node).__name__}")
        return
    if isinstance(spec, tuple) and spec[0] == "«list»":
        if node is None:
            return
        if not isinstance(node, list):
            errors.append(f"{path}: expected a list, got {type(node).__name__}")
            return
        for i, item in enumerate(node):
            _audit(item, spec[1], f"{path}[{i}]", errors)
        return
    if node is None:
        return
    if not isinstance(node, dict):
        errors.append(f"{path}: expected an object, got {type(node).__name__}")
        return
    for key, value in node.items():
        if key not in spec:
            errors.append(f"{path}.{key}: unknown field, not in the projection schema")
            continue
        _audit(value, spec[key], f"{path}.{key}", errors)


def audit(payload: Dict[str, Any]) -> None:
    """Raise ProjectionError listing every field the schema does not know."""
    errors: List[str] = []
    _audit(payload, PAYLOAD_SCHEMA, "payload", errors)
    if errors:
        raise ProjectionError(
            f"{len(errors)} field(s) outside the projection schema; refusing to project. "
            + "; ".join(errors[:12])
            + ("; ..." if len(errors) > 12 else "")
        )


# --------------------------------------------------------------------------
# Pseudonyms
# --------------------------------------------------------------------------
def resolve_secret(explicit: Optional[str] = None) -> bytes:
    """Container-local HMAC secret.

    Must be stable for the same account to hash identically across quarters,
    so it is never generated on the fly — an absent secret is an error, not a
    silently fresh random value that would break cross-quarter comparison.
    """
    if explicit:
        return explicit.encode("utf-8")
    env = os.environ.get("PROJECTION_HMAC_SECRET")
    if env:
        return env.encode("utf-8")
    path = os.environ.get("PROJECTION_SECRET_FILE")
    if path:
        try:
            with open(path, "rb") as fh:
                data = fh.read().strip()
            if data:
                return data
        except OSError as e:
            raise ProjectionError(f"PROJECTION_SECRET_FILE unreadable: {e}") from e
    raise ProjectionError(
        "no pseudonym secret configured. Set PROJECTION_HMAC_SECRET (or "
        "PROJECTION_SECRET_FILE) — generate with "
        "python3 -c 'import secrets; print(secrets.token_hex(32))'"
    )


def pseudonymize(value: Any, secret: bytes, prefix: str = "ACCT") -> Optional[str]:
    """Deterministic pseudonym, e.g. ACCT_7F3A.

    Normalised so that trivial spelling variance in the Salesforce account name
    ("Acme Corp." vs "acme corp") maps to the same pseudonym across quarters.
    """
    text = str(value or "").strip().lower()
    if not text:
        return None
    text = re.sub(r"[^a-z0-9]+", " ", text).strip()
    digest = hmac.new(secret, text.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{prefix}_{digest[:PSEUDONYM_HEX].upper()}"


# --------------------------------------------------------------------------
# Coarsening
# --------------------------------------------------------------------------
_ARR_BANDS: List[Tuple[float, str]] = [
    (100_000, "<$100K"),
    (250_000, "$100K–250K"),
    (500_000, "$250K–500K"),
    (1_000_000, "$500K–1M"),
    (2_500_000, "$1M–2.5M"),
    (5_000_000, "$2.5M–5M"),
    (10_000_000, "$5M–10M"),
]


def band_usd(value: Any) -> Optional[str]:
    try:
        amount = float(value)
    except (TypeError, ValueError):
        return None
    if amount <= 0:
        return "none recorded"
    for ceiling, label in _ARR_BANDS:
        if amount < ceiling:
            return label
    return ">$10M"


def band_trend(current: Any, prior: Any) -> Optional[str]:
    """Direction and coarse magnitude. The exact percentage is not emitted —
    an exact yoy percentage plus a band narrows ARR to a point estimate."""
    try:
        now, before = float(current), float(prior)
    except (TypeError, ValueError):
        return None
    if before <= 0:
        return "no prior-year figure" if now > 0 else None
    pct = (now - before) / before * 100.0
    direction = "up" if pct > 0 else "down"
    size = abs(pct)
    if size < 2:
        return "flat (within 2%)"
    if size < 10:
        return f"{direction} 2–10%"
    if size < 25:
        return f"{direction} 10–25%"
    return f"{direction} more than 25%"


def round_count(value: Any) -> Optional[int]:
    """Round a footprint count so it cannot serve as a fingerprint."""
    try:
        n = int(round(float(value)))
    except (TypeError, ValueError):
        return None
    if n <= 0:
        return 0
    if n < 50:
        step = 10
    elif n < 200:
        step = 25
    elif n < 1000:
        step = 50
    else:
        step = 100
    return int(round(n / step) * step)


# Narrow verticals are dropped rather than coarsened: a single-industry
# descriptor plus a footprint band and a quarter is a mosaic risk. Anything not
# mapped here becomes None ("undisclosed") instead of passing through.
_SECTOR_MAP = {
    "healthcare": "Healthcare & life sciences",
    "life sciences": "Healthcare & life sciences",
    "pharmaceuticals": "Healthcare & life sciences",
    "energy & utilities": "Energy & utilities",
    "energy": "Energy & utilities",
    "utilities": "Energy & utilities",
    "oil & gas": "Energy & utilities",
    "financial services": "Financial services",
    "banking": "Financial services",
    "insurance": "Financial services",
    "technology": "Technology & telecom",
    "software": "Technology & telecom",
    "telecommunications": "Technology & telecom",
    "media": "Technology & telecom",
    "manufacturing": "Industrial & manufacturing",
    "industrial automation": "Industrial & manufacturing",
    "automotive": "Industrial & manufacturing",
    "aerospace": "Industrial & manufacturing",
    "retail": "Retail & consumer",
    "consumer goods": "Retail & consumer",
    "transportation": "Transport & logistics",
    "logistics": "Transport & logistics",
    "government": "Public sector",
    "public sector": "Public sector",
    "education": "Public sector",
}


def coarsen_sector(industry: Any) -> Optional[str]:
    key = str(industry or "").strip().lower()
    return _SECTOR_MAP.get(key) if key else None


_RENEWAL_WINDOWS = [(0, "lapsed"), (30, "0–30 days"), (90, "31–90 days"), (180, "91–180 days")]


def relative_days(target: Any, reference: Any) -> Optional[int]:
    try:
        then = date.fromisoformat(str(target)[:10])
        now = date.fromisoformat(str(reference)[:10])
    except (TypeError, ValueError):
        return None
    return (then - now).days


def renewal_window(days: Optional[int]) -> Optional[str]:
    if days is None:
        return None
    for ceiling, label in _RENEWAL_WINDOWS:
        if days <= ceiling:
            return label
    return "more than 180 days"


# --------------------------------------------------------------------------
# Pre-flight scan
# --------------------------------------------------------------------------
_PATTERNS = [
    ("email address", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("URL", re.compile(r"https?://\S+")),
    ("IPv4 address", re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")),
    ("phone number", re.compile(r"\+?\d[\d\s().-]{8,}\d")),
    ("long digit run", re.compile(r"\d{7,}")),
    # A 15- or 18-character alphanumeric token containing at least one digit —
    # the shape of a Salesforce id. The digit requirement keeps English words out.
    ("Salesforce id", re.compile(r"\b(?=[0-9A-Za-z]*\d)[0-9A-Za-z]{15}(?:[0-9A-Za-z]{3})?\b")),
]

# Where identity-bearing literals live in the source payload. Harvested and then
# asserted absent from the outbound body, so a value that reaches the output
# through a path this module did not anticipate is still caught.
def harvest_literals(payload: Dict[str, Any]) -> List[str]:
    out: List[str] = []

    def add(value: Any) -> None:
        text = str(value or "").strip()
        if len(text) >= 4:
            out.append(text)

    customer = payload.get("customer") or {}
    add(customer.get("name"))
    # Individual words of the account name, so "Northwind" alone is caught.
    for token in re.split(r"[^A-Za-z0-9]+", str(customer.get("name") or "")):
        if len(token) >= 4:
            out.append(token)
    for person in customer.get("stakeholders") or []:
        if isinstance(person, dict):
            add(person.get("name"))

    meta = payload.get("_meta") or {}
    add(meta.get("accountId"))
    add(payload.get("preparedBy"))
    add(payload.get("preparedByEmail"))
    add((payload.get("commercial") or {}).get("renewalSponsor"))

    review = payload.get("sourceReview") or {}
    for name in review.get("contacts") or []:
        add(name)
    for row in review.get("ticketDetail") or []:
        if isinstance(row, dict):
            add(row.get("contact"))
            add(row.get("owner"))
    for env in (payload.get("usage") or {}).get("_environmentDetail") or []:
        if isinstance(env, dict):
            add(env.get("name"))
        else:
            add(env)

    seen: Dict[str, None] = {}
    for item in out:
        seen.setdefault(item, None)
    return list(seen)


def _walk_strings(node: Any, path: str = "") -> List[Tuple[str, str]]:
    found: List[Tuple[str, str]] = []
    if isinstance(node, dict):
        for key, value in node.items():
            found.extend(_walk_strings(value, f"{path}.{key}"))
    elif isinstance(node, list):
        for i, item in enumerate(node):
            found.extend(_walk_strings(item, f"{path}[{i}]"))
    elif isinstance(node, str):
        found.append((path, node))
    return found


def preflight(outbound: Dict[str, Any], literals: List[str]) -> None:
    """Raise ProjectionRefused if the outbound body carries identifying content."""
    hits: List[str] = []
    for path, text in _walk_strings(outbound):
        for label, pattern in _PATTERNS:
            match = pattern.search(text)
            if match:
                hits.append(f"{path}: {label} ({match.group(0)[:24]!r})")
        lowered = text.lower()
        for literal in literals:
            if literal.lower() in lowered:
                hits.append(f"{path}: source literal {literal[:32]!r}")
    if hits:
        raise ProjectionRefused(
            f"{len(hits)} pre-flight hit(s); the model was not called. " + "; ".join(hits[:8])
        )


# --------------------------------------------------------------------------
# Projection
# --------------------------------------------------------------------------
def is_synthetic(payload: Dict[str, Any]) -> bool:
    """True only for a fixture written by scripts/make-sla-fixtures.py.

    The SC-5980 standing rule allows no other model input until Vendor
    Onboarding clears a backend. Checked positively — an absent or malformed
    `_meta` is not synthetic.
    """
    meta = (payload or {}).get("_meta")
    if not isinstance(meta, dict):
        return False
    if meta.get("synthetic") is not True:
        return False
    return str(meta.get("generator") or "").endswith("make-sla-fixtures.py")


def _count_by(rows: List[Any], key: str, allowed: Tuple[str, ...]) -> Dict[str, int]:
    counts = {label: 0 for label in allowed}
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        value = str(row.get(key) or "").strip()
        if value in counts:
            counts[value] += 1
    return {k: v for k, v in counts.items() if v}


def _sla_counts(rows: List[Any]) -> Dict[str, Any]:
    """Plain counting over ticketDetail. Not a reimplementation of the SLA
    scoring rules — the authoritative percentage is passed through from
    `support.slaMetPct`, which mirantis.py computed."""
    breached = met = unscored = 0
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        if row.get("slaBound") is False:
            continue
        verdict = row.get("slaBreach")
        if verdict is True:
            breached += 1
        elif verdict is False:
            met += 1
        else:
            unscored += 1
    return {"firstResponseMet": met, "firstResponseBreached": breached, "notScored": unscored}


def _themes(raw: Any) -> List[Dict[str, Any]]:
    """Split "Cause Code: Upgrade / Migration (42)" into label and count.

    Cause codes are Salesforce picklist values, not free text, so the label is
    kept — but it still passes through the pre-flight scan with everything else.
    """
    out: List[Dict[str, Any]] = []
    for item in raw or []:
        text = str(item or "").strip()
        if not text:
            continue
        match = re.match(r"^(?:Cause Code:\s*)?(.+?)\s*\((\d+)\)$", text)
        if match:
            out.append({"label": match.group(1).strip()[:60], "count": int(match.group(2))})
        else:
            out.append({"label": text[:60], "count": None})
    return out[:12]


def project(
    payload: Dict[str, Any], secret: Optional[str] = None
) -> Tuple[Dict[str, Any], Dict[str, str]]:
    """De-identify a QBR payload for model input.

    Returns `(projected, rehydration)`. The projected body is what may be sent.
    The rehydration map — pseudonym to real value — stays in the sidecar and is
    applied to the model's response before a TAM sees it, so the TAM reads full
    fidelity while the model only ever saw a pseudonym.
    """
    if not isinstance(payload, dict):
        raise ProjectionError(f"expected a payload object, got {type(payload).__name__}")

    audit(payload)
    key = resolve_secret(secret)

    customer = payload.get("customer") or {}
    commercial = payload.get("commercial") or {}
    arr = commercial.get("arr") or {}
    usage = payload.get("usage") or {}
    support = payload.get("support") or {}
    health = payload.get("health") or {}
    review = payload.get("sourceReview") or {}
    tickets = review.get("ticketDetail") or []
    meta = payload.get("_meta") or {}

    real_name = str(customer.get("name") or "").strip()
    pseudonym = pseudonymize(real_name, key) or "ACCT_UNKNOWN"

    reference = meta.get("asOf") or payload.get("presentationDate")
    days = relative_days(commercial.get("renewalDate"), reference)

    projected: Dict[str, Any] = {
        "_projection": {
            "schemaVersion": PROJECTION_SCHEMA_VERSION,
            "sourceSchemaVersion": meta.get("schemaVersion"),
            "specDigest": spec_digest(),
            "syntheticSource": is_synthetic(payload),
        },
        "account": {
            "pseudonym": pseudonym,
            "segment": str(customer.get("tier") or "").strip() or None,
            "sector": coarsen_sector(customer.get("industry")),
            "quarter": str(payload.get("quarter") or "").strip() or None,
        },
        "commercial": {
            "arrBand": band_usd(arr.get("current")),
            "arrTrend": band_trend(arr.get("current"), arr.get("prior")),
            "pipelineBand": band_usd(commercial.get("pipelineUSD")),
            "renewalInDays": days,
            "renewalWindow": renewal_window(days),
        },
        "footprint": {
            "clustersApprox": round_count(usage.get("clusters")),
            "nodesApprox": round_count(usage.get("nodes")),
            "environmentsApprox": round_count(usage.get("environments")),
            "workloadsApprox": round_count(usage.get("workloads")),
            "uptimePct": usage.get("uptime"),
            "clustersDirection": _direction(usage.get("clustersDelta")),
            "nodesDirection": _direction(usage.get("nodesDelta")),
        },
        "support": {
            "casesTotal": support.get("ticketsTotal"),
            "openCases": support.get("_openCases"),
            "closedCases": support.get("_closedCases"),
            "bySeverityAtOpen": support.get("ticketsBySeverity") or {},
            "slaMetPct": support.get("slaMetPct"),
            "slaSampleSize": support.get("_slaSampleSize"),
            "p1Count": support.get("p1Count"),
            "p1MttrHours": support.get("p1MttrHours"),
            "p1MttrTargetHours": support.get("p1MttrTargetHours"),
            "csat": support.get("csat"),
            "firstResponse": _sla_counts(tickets),
        },
        "themes": _themes(review.get("recurringThemes")),
        "signals": {
            "riskCountsByLevel": _count_by(payload.get("risks"), "level", ("High", "Medium", "Low")),
            "winCountsByKind": _count_by(
                payload.get("wins"), "kind", ("momentum", "adoption", "commercial", "technical")
            ),
            "incidentCountsByRcaStatus": _count_by(
                payload.get("incidents"), "rcaStatus", ("OPEN", "CLOSED")
            ),
            "casesByStatus": _count_by(tickets, "status", ("Open", "Closed")),
        },
        "health": {
            "status": str(health.get("status") or "").strip() or None,
            "composite": health.get("composite"),
            "supportScore": health.get("support"),
            "adoptionScore": health.get("adoption"),
            "sentimentScore": health.get("sentiment"),
            "commercialScore": health.get("commercial"),
        },
        "nps": payload.get("nps") or {},
        "products": [str(p)[:80] for p in (payload.get("products") or []) if p],
        "productUtilization": [
            {
                "product": str(row.get("product") or "")[:80],
                "utilizationPct": row.get("utilizationPct"),
            }
            for row in (payload.get("productMix") or [])
            if isinstance(row, dict) and row.get("product")
        ],
        "dataGaps": _gaps(payload),
    }

    preflight(projected, harvest_literals(payload))

    rehydration = {pseudonym: real_name} if real_name else {}
    return projected, rehydration


def _direction(delta: Any) -> Optional[str]:
    try:
        value = float(delta)
    except (TypeError, ValueError):
        return None
    if value == 0:
        return "flat"
    return "growing" if value > 0 else "shrinking"


def _gaps(payload: Dict[str, Any]) -> List[str]:
    """Name the fields Salesforce did not fill.

    The deck's standing rule is that a blank stays blank, and the model must
    hedge rather than narrate over a gap. Stating the gaps explicitly is more
    reliable than hoping the model notices a zero.
    """
    gaps: List[str] = []
    support = payload.get("support") or {}
    commercial = payload.get("commercial") or {}
    arr = commercial.get("arr") or {}
    usage = payload.get("usage") or {}
    if not (payload.get("nps") or {}).get("score"):
        gaps.append("no NPS score recorded")
    if not support.get("csat"):
        gaps.append("no CSAT recorded")
    if not arr.get("current"):
        gaps.append("no ARR recorded")
    if not commercial.get("renewalDate"):
        gaps.append("no renewal date recorded")
    if not (payload.get("sourceReview") or {}).get("ticketDetail"):
        gaps.append("no case history in the window")
    if not payload.get("wins"):
        gaps.append("no wins captured by the TAM")
    if not payload.get("risks"):
        gaps.append("no risks captured by the TAM")

    # A zero in these fields is almost always an absence rather than a
    # measurement — Salesforce supplies no uptime or workload telemetry for most
    # accounts. Left unflagged, a model reads `uptimePct: 0` as a fact and writes
    # "uptime is at zero", which is worse on a customer deck than saying nothing.
    # These stay in the payload so the model knows the field exists, and are
    # named here so it hedges instead of narrating.
    if not usage.get("uptime"):
        gaps.append("no uptime figure recorded — do not characterise availability")
    if not usage.get("workloads"):
        gaps.append("no workload count recorded")
    mix = [row for row in (payload.get("productMix") or []) if isinstance(row, dict)]
    if mix and not any(row.get("utilizationPct") for row in mix):
        gaps.append("no product utilisation recorded — do not characterise adoption")
    if (payload.get("health") or {}).get("composite") is None:
        gaps.append("no composite health score recorded")
    return gaps


def rehydrate(value: Any, mapping: Dict[str, str]) -> Any:
    """Restore real values in a model response, recursively over strings."""
    if isinstance(value, str):
        for pseudonym, real in mapping.items():
            value = value.replace(pseudonym, real)
        return value
    if isinstance(value, list):
        return [rehydrate(item, mapping) for item in value]
    if isinstance(value, dict):
        return {k: rehydrate(v, mapping) for k, v in value.items()}
    return value
