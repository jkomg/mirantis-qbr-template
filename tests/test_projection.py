#!/usr/bin/env python3
"""Test suite for the projection layer — plan items 3.9 through 3.14.

This is the evidence pack for the AI governance ask. Each test corresponds to a
numbered plan item and asserts a property a reviewer can check independently:
that named contacts do not survive projection, that an unrecognised Salesforce
field stops the pipeline rather than flowing through, that the pre-flight guard
actually fires, that pseudonyms are stable across quarters and distinct across
accounts, and that no exact ARR figure survives.

Stdlib only (`unittest`), so it runs without adding a dev dependency:

    python3 -m unittest discover -s tests -v

The payloads are built inline rather than read from `accounts/demo-*.json`, so
the suite is self-contained and does not depend on the fixture generator.
"""

from __future__ import annotations

import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sf-sync"))

import projection  # noqa: E402
from projection import ProjectionError, ProjectionRefused  # noqa: E402

SECRET = "test-secret-not-a-real-one"

# Every string here must be absent from a projected payload. Item 3.9.
PII = {
    "account": "Northwind Grid Systems",
    "account_id": "001VF00000qH4OeYAK",
    "stakeholder": "Alena Okafor",
    "sponsor": "Marcus Whitfield",
    "prepared_by": "Jason Kennedy",
    "prepared_email": "jkennedy@mirantis.com",
    "contact": "Priya Raman",
    "owner": "Tobias Lindqvist",
    "case_subject": "MKE 3.7.2 upgrade stalls during manager reconcile on prod-us-east-1",
    "environment": "prod-us-east-1",
    "win_body": "Renata Duarte signed off on the migration ahead of schedule.",
    "risk_body": "Devon Halloran has not confirmed the maintenance window.",
}


def pii_payload(quarter: str = "Q4 FY26", name: str | None = None) -> dict:
    """A schema-valid payload that is saturated with identifying content."""
    return {
        "_meta": {
            "schemaVersion": "qbr-2026.06",
            "synthetic": True,
            "generator": "scripts/make-sla-fixtures.py",
            "accountId": PII["account_id"],
            "asOf": "2026-06-30",
            "warnings": [f"Case: no rows returned for {PII['account']}"],
            "counts": {"cases": 3},
        },
        "customer": {
            "name": name or PII["account"],
            "tier": "Enterprise",
            "industry": "Energy & Utilities",
            "stakeholders": [
                {"name": PII["stakeholder"], "title": "Director of Platform Engineering"},
            ],
        },
        "quarter": quarter,
        "preparedBy": PII["prepared_by"],
        "preparedByEmail": PII["prepared_email"],
        "presentationDate": "2026-06-30",
        "nextQbr": {"label": "Q1 FY27", "date": "2026-09-30"},
        "commercial": {
            "arr": {"current": 2_480_000, "prior": 2_100_000, "yoyPct": 18.1},
            "contractValue": 7_440_000,
            "pipelineUSD": 640_000,
            "renewalDate": "2027-03-31",
            "renewalSponsor": PII["sponsor"],
            "expansions": [{"name": "Northwind MOSK expansion", "valueUSD": 400_000,
                            "quarter": "Q1 FY27", "stage": "Propose"}],
            "_recentClosed": [],
        },
        "usage": {
            "clusters": 9, "clustersDelta": 2, "nodes": 612, "nodesDelta": 48,
            "workloads": 1840, "workloadsDelta": 0, "environments": 9, "uptime": 99.95,
            "_environmentDetail": [{"name": PII["environment"], "nodes": 210}],
            "_nodeBreakdown": {"compute": 612, "controllers": 27},
        },
        "support": {
            "ticketsTotal": 384, "p1Count": 23, "p1Delta": -4, "slaMetPct": 78,
            "slaDeltaPp": 3, "p1MttrHours": 6.4, "p1MttrTargetHours": 3.0, "csat": 0,
            "ticketsBySeverity": {"p1": 23, "p2": 69, "p3": 169, "p4": 123},
            "timeSpent": [{"pct": 31, "label": "Upgrade / Migration — 119 cases"}],
            "_openCases": 34, "_closedCases": 350, "_slaSampleSize": 88,
            "_recentCases": [{"id": "03100042", "subject": PII["case_subject"],
                              "priority": "Sev 1", "status": "Closed", "created": "2026-05-02"}],
            "_entitlements": [],
        },
        "health": {
            "composite": 72, "compositeDelta": -3, "status": "Watch",
            "adoption": 80, "adoptionDelta": 2, "support": 78, "supportDelta": 3,
            "sentiment": None, "sentimentDelta": None, "commercial": 65,
            "commercialDelta": 0, "history": [],
        },
        "nps": {"score": 0, "industry": 30, "delta": 0},
        "products": ["Mirantis Kubernetes Engine", "Mirantis Secure Registry"],
        "productMix": [
            {"product": "Mirantis Kubernetes Engine", "entitlement": "612 nodes across envs",
             "inUse": "612", "utilizationPct": 88, "trend": "growing steadily"},
        ],
        "sourceReview": {
            "period": "past 24 months",
            "generated": "2026-06-30T12:00:00+00:00",
            "ticketCounts": {"total": 384, "open": 34, "closed": 350},
            "executiveSummary": f"{PII['account']} closed 350 of 384 cases.",
            "overview": f"Case history for {PII['account']}.",
            "ticketSummary": {"total": 384, "p1": 23, "p2": 69, "p3": 169, "p4": 123},
            "recurringThemes": [
                "Cause Code: Upgrade / Migration (119)",
                "Cause Code: Cluster Stability (74)",
            ],
            "notableIncidents": [{"caseNumber": "03100042", "text": PII["case_subject"]}],
            "healthTrajectory": "Improving",
            "recommendations": ["Keep the quarterly upgrade cadence."],
            "contacts": [PII["contact"], PII["stakeholder"]],
            "ticketDetail": [
                {
                    "caseNumber": "03100042", "contact": PII["contact"],
                    "openedAs": "Sev 1", "severity": "Sev 1", "status": "Closed",
                    "created": "2026-05-02", "duration": "2d 6h",
                    "subject": PII["case_subject"],
                    "issue": "Upgrade orchestration halted partway through the manager pool.",
                    "resolution": "Drained and re-ran the upgrade on the stuck node.",
                    "owner": PII["owner"], "slaBound": True, "slaBreach": True,
                    "slaTargetMins": 30, "slaActualMins": 96, "slaMilestone": "First Response",
                },
                {
                    "caseNumber": "03100043", "contact": None,
                    "openedAs": "Sev 2", "severity": "Sev 2", "status": "Open",
                    "created": "2026-06-19", "duration": "Open",
                    "subject": "Certificate rotation follow-up", "issue": "Awaiting a window.",
                    "resolution": "", "owner": None, "slaBound": True, "slaBreach": False,
                    "slaTargetMins": 120, "slaActualMins": 47, "slaMilestone": "First Response",
                },
            ],
        },
        "incidents": [
            {"id": "03100042", "date": "2026-05-02", "severity": "P1",
             "summary": PII["case_subject"], "duration": "2d 6h", "rcaStatus": "CLOSED",
             "action": "Drained and re-ran the upgrade."},
        ],
        "incidentsPattern": "Upgrade-adjacent",
        "wins": [{"kind": "momentum", "headline": "Migration landed early", "body": PII["win_body"]}],
        "risks": [{"level": "High", "title": "Maintenance window unconfirmed",
                   "body": PII["risk_body"], "action": "Escalate to the sponsor."}],
        "mirantisRoadmap": [], "customerRoadmap": [],
        "training": {"delivered": [], "planned": [], "deliveredNote": "", "plannedNote": ""},
        "execSummaryTakeaways": [{"kind": "SUPPORT", "label": "01 · SUPPORT",
                                  "headline": "384 cases", "body": "Open cases: 34."}],
        "asks": {"fromUs": [], "fromYou": []},
        "nextActions": [{"commitment": "Confirm the window", "owner": PII["owner"],
                         "dueDate": "2026-07-15", "status": "Open", "kind": "decide"}],
        "previousActions": [],
        "sections": {"execSummary": True, "appendix": False},
    }


class TestPIIExclusion(unittest.TestCase):
    """Item 3.9 — every known PII string is absent from the outbound payload."""

    def test_no_pii_string_survives_projection(self):
        projected, _ = projection.project(pii_payload(), secret=SECRET)
        blob = json.dumps(projected, ensure_ascii=False).lower()
        for label, value in PII.items():
            with self.subTest(field=label):
                self.assertNotIn(value.lower(), blob, f"{label} survived projection")

    def test_no_free_text_survives(self):
        """Salesforce-authored and TAM-authored prose are both dropped."""
        projected, _ = projection.project(pii_payload(), secret=SECRET)
        blob = json.dumps(projected, ensure_ascii=False)
        for fragment in ("upgrade stalls", "Awaiting a window", "signed off",
                         "Escalate to the sponsor", "Improving", "manager pool"):
            with self.subTest(fragment=fragment):
                self.assertNotIn(fragment, blob)

    def test_enum_facets_survive_so_the_model_has_signal(self):
        """Dropping prose must not leave the model with nothing to synthesise from."""
        projected, _ = projection.project(pii_payload(), secret=SECRET)
        self.assertEqual(projected["signals"]["riskCountsByLevel"], {"High": 1})
        self.assertEqual(projected["signals"]["winCountsByKind"], {"momentum": 1})
        self.assertEqual(projected["support"]["firstResponse"],
                         {"firstResponseMet": 1, "firstResponseBreached": 1, "notScored": 0})
        self.assertIn({"label": "Upgrade / Migration", "count": 119}, projected["themes"])
        self.assertEqual(projected["footprint"]["nodesDirection"], "growing")


class TestFailsClosed(unittest.TestCase):
    """Item 3.10 — an unknown schema field raises instead of passing through."""

    def test_unknown_top_level_field_raises(self):
        payload = pii_payload()
        payload["Customer_Health_Note__c"] = "Priya is unhappy about the upgrade"
        with self.assertRaises(ProjectionError) as ctx:
            projection.project(payload, secret=SECRET)
        self.assertIn("Customer_Health_Note__c", str(ctx.exception))

    def test_unknown_nested_field_raises(self):
        payload = pii_payload()
        payload["commercial"]["primaryContactEmail__c"] = "cfo@northwind.example"
        with self.assertRaises(ProjectionError) as ctx:
            projection.project(payload, secret=SECRET)
        self.assertIn("primaryContactEmail__c", str(ctx.exception))

    def test_unknown_field_inside_a_list_row_raises(self):
        payload = pii_payload()
        payload["sourceReview"]["ticketDetail"][0]["SuppliedEmail"] = "ops@northwind.example"
        with self.assertRaises(ProjectionError) as ctx:
            projection.project(payload, secret=SECRET)
        self.assertIn("SuppliedEmail", str(ctx.exception))

    def test_error_lists_every_offending_field_not_just_the_first(self):
        payload = pii_payload()
        payload["alpha__c"] = 1
        payload["beta__c"] = 2
        with self.assertRaises(ProjectionError) as ctx:
            projection.project(payload, secret=SECRET)
        message = str(ctx.exception)
        self.assertIn("alpha__c", message)
        self.assertIn("beta__c", message)

    def test_addition_inside_a_dropped_subtree_does_not_raise(self):
        """Documents the boundary of the fail-closed rule.

        DROP subtrees are never descended and never emitted, so a new field
        inside one cannot leak and does not need to stop the pipeline. The rule
        applies to everything that could reach a model.
        """
        payload = pii_payload()
        payload["training"]["newSalesforceField__c"] = "anything at all"
        projected, _ = projection.project(payload, secret=SECRET)
        self.assertNotIn("newSalesforceField__c", json.dumps(projected))


class TestPreflightGuard(unittest.TestCase):
    """Item 3.11 — the pre-flight scan blocks a deliberately poisoned payload."""

    def test_poisoned_theme_label_is_refused(self):
        payload = pii_payload()
        payload["sourceReview"]["recurringThemes"].append(
            "Cause Code: escalate to cfo@northwind.example (3)"
        )
        with self.assertRaises(ProjectionRefused) as ctx:
            projection.project(payload, secret=SECRET)
        self.assertIn("email address", str(ctx.exception))

    def test_poisoned_product_name_carrying_an_ip_is_refused(self):
        payload = pii_payload()
        payload["products"].append("Mirantis Kubernetes Engine on 10.42.19.7")
        with self.assertRaises(ProjectionRefused):
            projection.project(payload, secret=SECRET)

    def test_account_name_leaking_through_a_kept_field_is_refused(self):
        """The literal harvest catches a value that reached the output by a path
        the builder did not anticipate — here, the account name inside a theme."""
        payload = pii_payload()
        payload["sourceReview"]["recurringThemes"].append("Cause Code: Northwind rollout (5)")
        with self.assertRaises(ProjectionRefused) as ctx:
            projection.project(payload, secret=SECRET)
        self.assertIn("source literal", str(ctx.exception))

    def test_preflight_runs_on_the_outbound_body_not_the_input(self):
        """A clean payload must pass — the guard cannot be so broad it blocks
        every call, which would make it useless rather than safe."""
        projected, _ = projection.project(pii_payload(), secret=SECRET)
        self.assertEqual(projected["account"]["sector"], "Energy & utilities")


class TestPseudonymStability(unittest.TestCase):
    """Items 3.12 and 3.13 — stable across quarters, distinct across accounts."""

    def test_same_account_two_quarters_same_pseudonym(self):
        q4, _ = projection.project(pii_payload(quarter="Q4 FY26"), secret=SECRET)
        q1, _ = projection.project(pii_payload(quarter="Q1 FY27"), secret=SECRET)
        self.assertEqual(q4["account"]["pseudonym"], q1["account"]["pseudonym"])
        self.assertNotEqual(q4["account"]["quarter"], q1["account"]["quarter"])

    def test_spelling_variance_normalises_to_one_pseudonym(self):
        a = projection.pseudonymize("Northwind Grid Systems", SECRET.encode())
        b = projection.pseudonymize("  northwind  grid systems ", SECRET.encode())
        self.assertEqual(a, b)

    def test_different_accounts_do_not_collide(self):
        names = [
            "Northwind Grid Systems", "Cascadia Health Network", "Talos Robotics",
            "Juniper Fields Co-op", "Sparse Systems Ltd", "Meridian Financial Solutions",
            "Acme Manufacturing", "Vertex Dynamics",
        ]
        pseudonyms = [projection.pseudonymize(n, SECRET.encode()) for n in names]
        self.assertEqual(len(set(pseudonyms)), len(names), f"collision in {pseudonyms}")

    def test_a_different_secret_yields_a_different_pseudonym(self):
        a = projection.pseudonymize("Northwind Grid Systems", b"secret-one")
        b = projection.pseudonymize("Northwind Grid Systems", b"secret-two")
        self.assertNotEqual(a, b)

    def test_missing_secret_raises_rather_than_inventing_one(self):
        for var in ("PROJECTION_HMAC_SECRET", "PROJECTION_SECRET_FILE"):
            os.environ.pop(var, None)
        with self.assertRaises(ProjectionError):
            projection.project(pii_payload())

    def test_pseudonym_shape(self):
        value = projection.pseudonymize("Northwind Grid Systems", SECRET.encode())
        self.assertRegex(value, r"^ACCT_[0-9A-F]{4}$")


class TestBanding(unittest.TestCase):
    """Item 3.14 — no exact ARR figure survives projection."""

    def test_exact_arr_is_absent_and_banded(self):
        projected, _ = projection.project(pii_payload(), secret=SECRET)
        blob = json.dumps(projected)
        for exact in ("2480000", "2,480,000", "2.48", "2100000", "7440000", "640000"):
            with self.subTest(figure=exact):
                self.assertNotIn(exact, blob)
        self.assertEqual(projected["commercial"]["arrBand"], "$1M–2.5M")

    def test_yoy_percentage_is_not_emitted(self):
        """An exact yoy percentage plus a band narrows ARR to a point estimate."""
        projected, _ = projection.project(pii_payload(), secret=SECRET)
        self.assertNotIn("18.1", json.dumps(projected))
        self.assertEqual(projected["commercial"]["arrTrend"], "up 10–25%")

    def test_node_counts_are_rounded(self):
        projected, _ = projection.project(pii_payload(), secret=SECRET)
        self.assertNotIn("612", json.dumps(projected))
        self.assertEqual(projected["footprint"]["nodesApprox"], 600)

    def test_renewal_date_becomes_relative_days(self):
        projected, _ = projection.project(pii_payload(), secret=SECRET)
        self.assertNotIn("2027-03-31", json.dumps(projected))
        self.assertEqual(projected["commercial"]["renewalInDays"], 274)
        self.assertEqual(projected["commercial"]["renewalWindow"], "more than 180 days")

    def test_narrow_vertical_is_dropped_not_passed_through(self):
        payload = pii_payload()
        payload["customer"]["industry"] = "Artisanal Cheese Distribution"
        projected, _ = projection.project(payload, secret=SECRET)
        self.assertIsNone(projected["account"]["sector"])

    def test_bands_do_not_leak_across_boundaries(self):
        self.assertEqual(projection.band_usd(99_999), "<$100K")
        self.assertEqual(projection.band_usd(100_000), "$100K–250K")
        self.assertEqual(projection.band_usd(0), "none recorded")
        self.assertEqual(projection.band_usd(50_000_000), ">$10M")
        self.assertIsNone(projection.band_usd(None))


class TestProvenanceAndRehydration(unittest.TestCase):
    """Items 3.7, 3.8 and the SC-5980 standing rule."""

    def test_schema_version_and_digest_are_stamped(self):
        projected, _ = projection.project(pii_payload(), secret=SECRET)
        stamp = projected["_projection"]
        self.assertEqual(stamp["schemaVersion"], projection.PROJECTION_SCHEMA_VERSION)
        self.assertEqual(stamp["sourceSchemaVersion"], "qbr-2026.06")
        self.assertRegex(stamp["specDigest"], r"^[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}$")
        self.assertTrue(stamp["syntheticSource"])

    def test_rehydration_restores_the_real_account_name(self):
        projected, mapping = projection.project(pii_payload(), secret=SECRET)
        pseudonym = projected["account"]["pseudonym"]
        model_output = {
            "commentary": f"{pseudonym} is trending up.",
            "strengths": [f"{pseudonym} closed 350 cases."],
        }
        restored = projection.rehydrate(model_output, mapping)
        self.assertEqual(restored["commentary"], f"{PII['account']} is trending up.")
        self.assertIn(PII["account"], restored["strengths"][0])
        self.assertNotIn(pseudonym, json.dumps(restored))

    def test_synthetic_detection_is_positive_only(self):
        self.assertTrue(projection.is_synthetic(pii_payload()))
        for meta in ({}, None, {"synthetic": "yes"}, {"synthetic": True},
                     {"synthetic": True, "generator": "sf-sync/sync.py"}):
            payload = pii_payload()
            payload["_meta"] = meta
            with self.subTest(meta=meta):
                self.assertFalse(projection.is_synthetic(payload))

    def test_data_gaps_are_named_so_the_model_hedges(self):
        projected, _ = projection.project(pii_payload(), secret=SECRET)
        self.assertIn("no NPS score recorded", projected["dataGaps"])
        self.assertIn("no CSAT recorded", projected["dataGaps"])

    def test_populated_fields_do_not_produce_false_gaps(self):
        """A control that cries wolf on real data teaches the model to ignore it."""
        projected, _ = projection.project(pii_payload(), secret=SECRET)
        blob = " ".join(projected["dataGaps"])
        for absent in ("uptime", "workload", "utilisation", "composite health"):
            with self.subTest(field=absent):
                self.assertNotIn(absent, blob)

    def test_zero_is_reported_as_absence_not_measurement(self):
        """Salesforce supplies no uptime or utilisation for most accounts, so a
        zero there is an absence wearing a number's clothes. Unflagged, a model
        writes "uptime is at zero" — worse on a customer deck than silence."""
        payload = pii_payload()
        payload["usage"]["uptime"] = 0
        payload["usage"]["workloads"] = 0
        payload["productMix"][0]["utilizationPct"] = 0
        payload["health"]["composite"] = None
        projected, _ = projection.project(payload, secret=SECRET)
        gaps = " ".join(projected["dataGaps"])
        self.assertIn("no uptime figure recorded", gaps)
        self.assertIn("no workload count recorded", gaps)
        self.assertIn("no product utilisation recorded", gaps)
        self.assertIn("no composite health score recorded", gaps)
        # The zeroes still travel — the model must know the fields exist.
        self.assertEqual(projected["footprint"]["uptimePct"], 0)
        self.assertEqual(projected["productUtilization"][0]["utilizationPct"], 0)

    def test_sparse_payload_projects_without_raising(self):
        """The defensive-path fixture: missing keys everywhere, must not crash."""
        sparse = {
            "_meta": {"schemaVersion": "qbr-2026.06", "synthetic": True,
                      "generator": "scripts/make-sla-fixtures.py", "asOf": "2026-06-30"},
            "customer": {"name": "Sparse Systems Ltd", "stakeholders": []},
            "quarter": "Q4 FY26",
            "presentationDate": "2026-06-30",
            "sourceReview": {"period": None, "ticketCounts": None, "executiveSummary": None,
                             "overview": None, "recurringThemes": None, "notableIncidents": [],
                             "healthTrajectory": None, "recommendations": None,
                             "contacts": [], "ticketDetail": []},
            "products": [], "productMix": [], "sections": {},
        }
        projected, mapping = projection.project(sparse, secret=SECRET)
        self.assertRegex(projected["account"]["pseudonym"], r"^ACCT_[0-9A-F]{4}$")
        self.assertIsNone(projected["commercial"]["arrBand"])
        self.assertIn("no case history in the window", projected["dataGaps"])
        self.assertEqual(list(mapping.values()), ["Sparse Systems Ltd"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
