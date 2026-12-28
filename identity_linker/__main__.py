"""CLI entry point: runs core cases (F1, F2, F4, F6) and writes JSON outputs."""

from __future__ import annotations

import json
from pathlib import Path

from .evaluate import evaluate_records
from .fixtures import get_all_fixtures, get_core_fixtures
from .linker import link_claim


def main() -> None:
    core_fixtures = get_core_fixtures()
    all_fixtures = get_all_fixtures()

    records = [link_claim(tree, claim) for tree, claim in core_fixtures]
    evaluation = evaluate_records(records, total_exercise_fixtures=len(all_fixtures))

    output_dir = Path("outputs")
    output_dir.mkdir(parents=True, exist_ok=True)

    decisions_path = output_dir / "decisions.json"
    eval_path = output_dir / "evaluation.json"

    decisions_path.write_text(
        json.dumps([r.to_dict() for r in records], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    eval_path.write_text(
        json.dumps(evaluation, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("=== Tourism City DNA Stage 1: Core Claim Linking Results ===")
    for rec in records:
        ident = rec.identity_decision
        offer = rec.offer_association
        print(
            f"[{rec.fixture_id} {rec.claim_id}] subject={rec.subject_verbatim!r} -> "
            f"identity={ident.status} ({ident.selected_label or 'null'}) | "
            f"method={ident.method} | offer={offer.status} "
            f"({offer.bookable_product_href or 'null'})"
        )
        if ident.competing_candidates:
            print(f"    competing: {', '.join(ident.competing_candidates)}")

    print("\n=== Evaluation Summary ===")
    print(f"Case coverage:   {evaluation['case_coverage']}")
    print(f"Invalid outputs: {evaluation['invalid_outputs']}")
    pub = evaluation["public_expectations"]
    print(
        f"Public brief:    unsafe={pub['unsafe_established_links']}, "
        f"correctly_established={pub['correctly_established_links']}, "
        f"supported_unresolved={pub['supported_cases_left_unresolved']}"
    )
    prov = evaluation["provisional_judgements"]
    print(
        f"Provisional:     unsafe={prov['unsafe_established_links']}, "
        f"correctly_established={prov['correctly_established_links']}, "
        f"supported_unresolved={prov['supported_cases_left_unresolved']}"
    )
    print(f"\nWrote {decisions_path} and {eval_path}.")


if __name__ == "__main__":
    main()
