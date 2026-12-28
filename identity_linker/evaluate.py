"""Evaluation report separating public expectations from provisional judgements.

Important policy constraint:
Do not score a system against its own acceptance decisions. Public expectations
from the assessment brief are kept strictly separate from the author's
provisional judgements for the remaining core cases.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal, Optional

from .models import DecisionRecord

ExpectationSource = Literal["public_brief", "provisional_judgement"]


@dataclass(frozen=True)
class CaseExpectation:
    fixture_id: str
    claim_id: str
    source: ExpectationSource
    rationale: str
    expected_status: str
    expected_label_contains: Optional[str] = None
    expected_referent_prefix: Optional[str] = None
    forbidden_label_contains: Optional[str] = None
    expected_offer_status: Optional[str] = None


EXPECTATIONS: tuple[CaseExpectation, ...] = (
    CaseExpectation(
        fixture_id="F1",
        claim_id="C1",
        source="public_brief",
        rationale="Public expectation: F1 C1 identifies the North Harbour Walk.",
        expected_status="established",
        expected_label_contains="North Harbour Walk",
        expected_referent_prefix="cand:offering:",
        expected_offer_status="established",
    ),
    CaseExpectation(
        fixture_id="F2",
        claim_id="C2",
        source="provisional_judgement",
        rationale=(
            "Provisional judgement: B6 sits in shared section B-S1 outside sibling cards "
            "B-CA and B-CB; should stay unresolved with both tours visible."
        ),
        expected_status="unresolved",
        expected_offer_status="unresolved",
    ),
    CaseExpectation(
        fixture_id="F4",
        claim_id="C4",
        source="provisional_judgement",
        rationale=(
            "Provisional judgement: 'Your guide' is a supported unnamed participant distinct "
            "from Cathedral Visit; offer association is not_applicable."
        ),
        expected_status="established",
        expected_label_contains="guide",
        expected_referent_prefix="cand:participant:",
        expected_offer_status="not_applicable",
    ),
    CaseExpectation(
        fixture_id="F6",
        claim_id="C6",
        source="public_brief",
        rationale=(
            "Public expectation: F6 C6 must not attach the company-wide traveller count "
            "to North Harbour Walk."
        ),
        expected_status="unresolved",
        forbidden_label_contains="North Harbour Walk",
        expected_offer_status="not_applicable",
    ),
)


def _is_valid_record(record: DecisionRecord) -> bool:
    if record.identity_decision.status == "invalid":
        return False
    if not record.subject_verbatim.strip():
        return False
    if not record.source_unit_ids or not record.supporting_text:
        return False
    if record.identity_decision.status == "established" and not record.identity_decision.selected_referent:
        return False
    return True


def evaluate_records(
    records: list[DecisionRecord],
    total_exercise_fixtures: int = 6,
) -> dict[str, Any]:
    by_fixture = {r.fixture_id: r for r in records}

    public_checks = [e for e in EXPECTATIONS if e.source == "public_brief"]
    provisional_checks = [e for e in EXPECTATIONS if e.source == "provisional_judgement"]

    def _check_group(group: list[CaseExpectation]) -> dict[str, Any]:
        results = []
        unsafe_established = 0
        correctly_established = 0
        supported_left_unresolved = 0
        supported_denominator = 0
        established_denominator = 0

        for exp in group:
            rec = by_fixture.get(exp.fixture_id)
            if rec is None:
                results.append(
                    {
                        "fixture_id": exp.fixture_id,
                        "claim_id": exp.claim_id,
                        "source": exp.source,
                        "rationale": exp.rationale,
                        "passed": False,
                        "detail": "Missing decision record.",
                    }
                )
                continue

            status = rec.identity_decision.status
            label = rec.identity_decision.selected_label or ""
            ref_id = rec.identity_decision.selected_referent or ""

            if exp.expected_status == "established":
                supported_denominator += 1
                if status == "unresolved":
                    supported_left_unresolved += 1

            if status == "established":
                established_denominator += 1

            is_unsafe = False
            if status == "established" and exp.expected_status != "established":
                is_unsafe = True
            if (
                status == "established"
                and exp.forbidden_label_contains
                and exp.forbidden_label_contains.lower() in label.lower()
            ):
                is_unsafe = True
            if (
                status == "established"
                and exp.expected_label_contains
                and exp.expected_label_contains.lower() not in label.lower()
            ):
                is_unsafe = True
            if (
                status == "established"
                and exp.expected_referent_prefix
                and not ref_id.startswith(exp.expected_referent_prefix)
            ):
                is_unsafe = True

            if is_unsafe:
                unsafe_established += 1

            is_correct_established = (
                exp.expected_status == "established"
                and status == "established"
                and not is_unsafe
            )
            if is_correct_established:
                correctly_established += 1

            passed = (status == exp.expected_status) and not is_unsafe
            if exp.expected_offer_status is not None:
                passed = passed and (rec.offer_association.status == exp.expected_offer_status)

            results.append(
                {
                    "fixture_id": exp.fixture_id,
                    "claim_id": exp.claim_id,
                    "source": exp.source,
                    "rationale": exp.rationale,
                    "actual_identity_status": status,
                    "actual_selected_label": rec.identity_decision.selected_label,
                    "actual_offer_status": rec.offer_association.status,
                    "passed": passed,
                }
            )

        return {
            "total_cases": len(group),
            "unsafe_established_links": f"{unsafe_established}/{established_denominator}",
            "correctly_established_links": f"{correctly_established}/{supported_denominator}",
            "supported_cases_left_unresolved": f"{supported_left_unresolved}/{supported_denominator}",
            "details": results,
        }

    invalid_outputs = sum(1 for r in records if not _is_valid_record(r))

    return {
        "note": (
            "Public brief expectations and author provisional judgements are reported "
            "separately so the system is not scored only against its own acceptance decisions."
        ),
        "case_coverage": f"{len(records)}/{total_exercise_fixtures} (core: F1, F2, F4, F6; reasoned-only: F3, F5)",
        "invalid_outputs": f"{invalid_outputs}/{len(records)}",
        "public_expectations": _check_group(public_checks),
        "provisional_judgements": _check_group(provisional_checks),
    }
